"""Medición en un X11 privado de 1280x800 sin gestor de ventanas."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image
import psutil
from Xlib import X, display
from Xlib.ext import xtest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "parity"))
from compare import difference
from fixture import prepare

NAMES = ["egui", "widgets", "quick", "gpui", "fast", "slint"]
CLOCK = time.perf_counter


def image(root, x, y, w, h):
    raw = root.get_image(x, y, w, h, X.ZPixmap, 0xFFFFFFFF)
    return Image.frombytes("RGB", (w, h), raw.data, "raw", "BGRX")


def wait(child, predicate, start):
    while CLOCK() - start < 15:
        if child.poll() is not None:
            raise RuntimeError((child.args, child.returncode))
        if predicate():
            return round(1000 * (CLOCK() - start), 3)
        time.sleep(0.001)
    raise TimeoutError(child.args)


def measure(server, binary, path, pairs, capture, wayland):
    root = server.screen().root

    def color(x, y):
        return image(root, x, y, 1, 1).getpixel((0, 0))

    def editor():
        return image(root, 423, 90, 160, 19).tobytes()

    def press(key, predicate):
        code = server.keysym_to_keycode(ord(key))
        start = CLOCK()
        xtest.fake_input(server, X.KeyPress, code)
        xtest.fake_input(server, X.KeyRelease, code)
        server.flush()
        return wait(child, predicate, start)

    def rss():
        return round(process.memory_info().rss / 2**20, 2)

    env = dict(os.environ, VRS_FILE=str(path))
    if wayland:
        env.pop("DISPLAY", None)
        time.sleep(0.2)
        if color(948, 10) == (0, 120, 212):
            raise RuntimeError("El compositor conserva el fotograma anterior")
    start = CLOCK()
    child = subprocess.Popen([binary], env=env)
    try:
        process = psutil.Process(child.pid)
        blue = (0, 120, 212)
        startup = wait(
            child,
            lambda: color(948, 10) == blue and color(600, 512) == (31, 31, 31),
            start,
        )
        window = next(
            w
            for w in root.query_tree().children
            if w.get_attributes().map_state == X.IsViewable
            and w.get_geometry().width == 1280
        )
        window.set_input_focus(X.RevertToParent, X.CurrentTime)
        server.sync()
        time.sleep(0.35)
        idle = rss()
        initial = editor()
        if len(set(initial)) < 2:
            raise ValueError("Falta texto")
        if capture:
            image(root, 0, 0, 1280, 800).save(capture)
        for key, x, y, before, after in [
            ("b", 70, 124, (55, 55, 61), (31, 31, 31)),
            ("j", 800, 720, (31, 31, 31), (24, 24, 24)),
        ]:
            press(key, lambda: color(x, y) == after)
            press(key, lambda: color(x, y) == before)
        insert, undo = [], []
        for i in range(pairs + 1):
            a = press("x", lambda: color(370, 36) == blue and editor() != initial)
            b = press("z", lambda: color(370, 36) != blue and editor() == initial)
            if i:
                insert.append(a)
                undo.append(b)
        return dict(
            start_ms=startup,
            idle_mib=idle,
            end_mib=rss(),
            insert_ms=insert,
            undo_ms=undo,
        )
    finally:
        if child.poll() is None:
            child.terminate()
        try:
            child.wait(timeout=3)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
        server.sync()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("bin", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--apps", nargs="+", choices=NAMES, default=NAMES)
    parser.add_argument("--rounds", type=int, default=6)
    parser.add_argument("--pairs", type=int, default=10)
    args = parser.parse_args()
    server = display.Display()
    screen = server.screen()
    if (screen.width_in_pixels, screen.height_in_pixels, screen.root_depth) != (
        1280,
        800,
        24,
    ):
        parser.error("Usar Xvfb 1280x800x24")
    args.output.mkdir()
    ref = Image.open(ROOT / "parity/linux/ref1/P01/A.png").convert("RGB")
    with tempfile.TemporaryDirectory() as tmp:
        small = prepare(Path(tmp) / "fixture") / "a.txt"
        large = Path(tmp) / "large.txt"
        with large.open("wb") as out:
            block = small.read_bytes() + b"\r\n"
            for _ in range(10485760 // len(block)):
                out.write(block)
        with (args.output / "samples.jsonl").open("w") as log:
            for path in [small, large]:
                for i in range(-1, args.rounds):
                    k = i % len(args.apps)
                    for name in args.apps[k:] + args.apps[:k]:
                        print(path.name, i, name, flush=True)
                        capture = (
                            args.output / f"{name}.png"
                            if i == 0 and path == small
                            else None
                        )
                        row = measure(
                            server,
                            args.bin / f"lab-{name}",
                            path,
                            args.pairs,
                            capture,
                            args.wayland,
                        )
                        if capture:
                            row["difference_pct"] = difference(ref, Image.open(capture))
                        if i >= 0:
                            row.update(app=name, run=i, size=path.stat().st_size)
                            print(json.dumps(row), file=log, flush=True)


if __name__ == "__main__":
    main()
