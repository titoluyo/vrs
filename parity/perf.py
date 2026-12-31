"""Sonda de latencia del editor en Xvfb. No mide la presentación física."""

import argparse
import json
from pathlib import Path
import os
import subprocess as sp
import sys
import threading
from time import monotonic, sleep
import psutil
from PIL import ImageGrab
from x11 import capture, xd
from fixture import verify


def generate(root):
    pattern = "café e\u0301 東京 🌍 ".encode()
    n, pad = divmod(args.width - 2, len(pattern))
    line = pattern * n + b"x" * pad + b"\r\n"
    lines, tail = divmod(args.kib * 1024, args.width)
    (root / "a.txt").write_bytes(line * lines + b"x" * tail)


def measure(code, window, pid, out):
    process = psutil.Process(pid)
    path = out / "project/a.txt"
    expected = b"z" + path.read_bytes()
    peak = 0
    done = threading.Event()

    def monitor():
        nonlocal peak
        while not done.is_set():
            rss = 0
            for p in [process, *process.children(recursive=True)]:
                try:
                    rss += p.memory_info().rss
                except psutil.NoSuchProcess:
                    continue
            peak = max(peak, rss // 1024)
            done.wait(0.05)

    def frame():
        box = (380, 90, 640, 106) if code else (425, 103, 670, 119)
        return ImageGrab.grab(bbox=box, xdisplay=os.environ["DISPLAY"]).tobytes()

    def wait_for(predicate):
        deadline = monotonic() + 20
        while not predicate():
            if monotonic() > deadline:
                raise TimeoutError(xd("getwindowname", window))
            sleep(0.005)

    thread = threading.Thread(target=monitor)
    thread.start()
    try:
        start = monotonic()
        xd(
            "mousemove",
            94,
            129,
            "click",
            "--repeat",
            2,
            "--delay",
            85,
            1,
        )
        wait_for(lambda: "a.txt" in xd("getwindowname", window))
        xd("key", "ctrl+Home", "z")
        wait_for(lambda: xd("getwindowname", window).startswith(("●", "*")))
        edit = monotonic() - start
        sleep(0.6)
        samples = []
        for i in range(20):
            old = frame()
            start = monotonic()
            xd("key", "--delay", 1, "x" if i % 2 == 0 else "BackSpace")
            wait_for(lambda: frame() != old)
            samples.append(round((monotonic() - start) * 1000, 1))
            sleep(0.1)
        xd("key", "ctrl+s")
        wait_for(
            lambda: path.exists()
            and path.stat().st_size == len(expected)
            and path.read_bytes() == expected
        )
    finally:
        done.set()
        thread.join()
    result = dict(
        app=args.app,
        kib=args.kib,
        width=args.width,
        edit_ms=round(1000 * edit, 1),
        rss_kib=peak,
        p95_ms=sorted(samples)[18],
        samples_ms=samples,
    )
    (out / "perf.json").write_text(json.dumps(result))
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("app", choices=["vrs", "code"])
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--container", action="store_true")
    parser.add_argument("--size", nargs=2, type=int)
    parser.add_argument("--only", nargs=2, type=int, metavar=("KIB", "WIDTH"))
    args = parser.parse_args()
    if args.size:
        if not os.environ.get("VRS_PRIVATE_XVFB") or not os.environ.get("XAUTHORITY"):
            parser.error("Pantalla privada requerida")
        args.kib, args.width = args.size
        capture(args, generate, measure)
    else:
        if args.app == "code":
            verify(args.binary.parent / "resources/app")
        args.output.mkdir(parents=True)
        for width in (128, 65536):
            for size in (100, 1024, 10240):
                if args.only and args.only != [size, width]:
                    continue
                sp.run(
                    [
                        "xvfb-run",
                        "-a",
                        "-s",
                        "-screen 0 1440x960x24 -dpi 96",
                        sys.executable,
                        __file__,
                        args.app,
                        args.binary,
                        args.output / f"{width}-{size}",
                        "--size",
                        str(size),
                        str(width),
                    ]
                    + (["--container"] if args.container else []),
                    env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
                    check=True,
                )
