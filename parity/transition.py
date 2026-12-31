"""Comparación 7.6G en un Xvfb privado. Usa únicamente datos sintéticos."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
import threading
from time import monotonic, sleep

from PIL import Image, ImageChops
from extraction import CASES
from fixture import LOCK, digest, files, prepare, verify
from x11 import run as command, wait, xd
from sway_session import CONFIG, nested

APPS = ("egui", "code", "qt")
AURORA = Path(__file__).resolve().parents[1] / "examples/aurora"


def schedule():
    for n in range(3):
        for width, kib in CASES:
            for theme in ("base", "aurora"):
                for app in APPS[n:] + APPS[:n]:
                    yield n + 1, width, kib, theme, app


def document(width, kib):
    pattern = "café e\u0301 東京 🌍 ".encode()
    repeats, padding = divmod(width - 9, len(pattern))
    suffix = pattern * repeats + b"." * padding + b"\r\n"
    count, tail = divmod(kib * 1024, width)
    return b"".join(f"{i:06} ".encode() + suffix for i in range(count)) + b"." * tail


def configure(base, app, binary, theme, container, *, reuse=None):
    root = prepare(base)
    profile = reuse if reuse is not None else base
    home = profile / "home"
    if reuse is None:
        home.mkdir()
    env = dict(
        os.environ,
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_CACHE_HOME=str(home / ".cache"),
        LANG="C.UTF-8",
        QT_QPA_PLATFORM="xcb",
        LIBGL_ALWAYS_SOFTWARE="true",
        LP_NUM_THREADS="2",
    )
    cmd = [binary]
    if app == "code":
        cmd += [
            "--disable-gpu",
            "--disable-workspace-trust",
            "--locale=en",
            "--skip-welcome",
            "--skip-release-notes",
            "--user-data-dir=" + str(profile / "profile"),
            "--extensions-dir=" + str(profile / "addons"),
        ]
        if container:
            cmd.append("--no-sandbox")
        if theme == "aurora" and reuse is None:
            shutil.copytree(AURORA, base / "addons/vrs.aurora-1.0.0")
            (base / "profile/User/settings.json").write_text(
                json.dumps({**LOCK["settings"], "workbench.colorTheme": "Aurora"}),
                "utf8",
            )
    elif theme == "aurora":
        cmd += ["--extension", AURORA]
    return root / "a.txt", cmd, env


class Tree:
    def __init__(self, pid, executor):
        import psutil

        self.ps = psutil
        self.parent = psutil.Process(pid)
        self.peak = 0
        self.done = threading.Event()
        self.measurement = executor.submit(self.monitor)

    def stop(self):
        # Completar la lectura pendiente antes de cerrar el editor y devolver el pico.
        self.done.set()
        self.measurement.result()

    def read(self, metric):
        data = {}
        try:
            children = self.parent.children(recursive=True)
        except self.ps.NoSuchProcess:
            return data
        for p in [self.parent, *children]:
            try:
                data[p.pid] = metric(p)
            except self.ps.NoSuchProcess:
                continue
        return data

    def monitor(self):
        while not self.done.is_set():
            rss = sum(self.read(lambda p: p.memory_info().rss).values())
            self.peak = max(self.peak, rss // 1024)
            self.done.wait(0.05)

    def idle(self):
        def cpu(p):
            times = p.cpu_times()
            return times.user + times.system

        start = monotonic()
        before = self.read(cpu)
        sleep(1)
        after = self.read(cpu)
        used = sum(value - before.get(pid, 0) for pid, value in after.items())
        return round(100 * used / (monotonic() - start), 2)


@contextmanager
def launch(cmd, env):
    proc = sp.Popen(
        cmd, env=env, stdout=sp.DEVNULL, stderr=sp.DEVNULL, start_new_session=True
    )
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            tree = Tree(proc.pid, executor)
            try:
                yield proc, tree
            finally:
                tree.stop()
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=2)
            except sp.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)


def window():
    try:
        return xd("search", "--onlyvisible", "--name", r"a\.txt").splitlines()[-1]
    except sp.CalledProcessError:
        return None


def elapsed(start):
    return round(1000 * (monotonic() - start), 2)


def changed(before, after):
    # Ignorar diferencias pequeñas de antialiasing durante el arranque.
    delta = ImageChops.difference(before, after)
    return sum(delta.histogram()[32:]) >= 100


def measure(server, cmd, env, path, data, theme, scroll, screen=None):
    from Xlib import X, XK
    from Xlib.ext import xtest

    root = server.screen().root

    def frame():
        return root.get_image(520, 94, 300, 12, X.ZPixmap, 0xFFFFFFFF).data

    def ready():
        pixels = frame()
        colors = set(zip(pixels[0::4], pixels[1::4], pixels[2::4]))
        if len(colors) < 12:
            return False
        area = root.get_image(520, 114, 300, 20, X.ZPixmap, 0xFFFFFFFF).data
        return (area.count(b"\x2c\x15\x10") > 500) == (theme == "aurora")

    def text():
        return Image.frombytes("RGB", (300, 12), frame(), "raw", "BGRX").convert("L")

    def response(name):
        previous = text()
        events = (X.KeyPress, X.KeyRelease)
        key = server.keysym_to_keycode(XK.string_to_keysym(name))
        start = monotonic()
        for event in events:
            xtest.fake_input(server, event, key)
        server.flush()
        wait(proc, lambda: changed(previous, text()), name)
        return elapsed(start)

    path.write_bytes(data)
    expected = b"z" + data
    start = monotonic()
    with launch(cmd + [path], env) as (proc, tree):
        if screen:
            wait(proc, lambda: "a.txt" in screen.title(), "ventana Wayland", 0.01)
            if not screen.focused():
                raise ValueError("Sin foco en el cliente Wayland")
            title = screen.title
        else:
            w = wait(proc, window, "ventana", 0.01)
            xd(
                "windowsize",
                w,
                1280,
                800,
                "windowmove",
                w,
                0,
                0,
                "windowfocus",
                w,
                "mousemove",
                650,
                310,
            )

            def title():
                return xd("getwindowname", w)

        wait(proc, ready, "texto y tema")
        xd("key", "ctrl+Home", "z")
        wait(
            proc,
            lambda: title().startswith(("●", "*")),
            "primera edición",
        )
        edit = elapsed(start)
        sleep(0.8)
        samples = []
        for name in ("x", "BackSpace") * 10:
            samples.append(response(name))
            sleep(0.06)
        page = response("Page_Down") if scroll else None
        sleep(0.4)
        idle = tree.idle()
        xd("key", "ctrl+s")
        wait(
            proc,
            lambda: path.exists()
            and path.stat().st_size == len(expected)
            and path.read_bytes() == expected,
            "guardado exacto",
            0.02,
        )
        tree.stop()
        peak = tree.peak
        if "--disable-gpu" in cmd:
            xd("key", "ctrl+q")
            proc.wait(timeout=12)
        return dict(
            edit_ms=edit, samples_ms=samples, page_ms=page, cpu_pct=idle, rss_kib=peak
        )


def run(args):
    from Xlib import display

    server = display.Display()
    try:
        for n, width, kib, theme, app in schedule():
            if args.pilot and [width, kib] != args.pilot:
                continue
            if args.pilot and (n > 1 or theme == "base"):
                continue
            key = f"{n}-{width}-{kib}-{theme}-{app}"
            out = args.output / (key + ".json")
            if out.exists():
                continue
            print(key, flush=True)
            pair = []
            with TemporaryDirectory() as tmp:
                path, cmd, env = configure(
                    Path(tmp) / "out",
                    app,
                    getattr(args, app).resolve(),
                    theme,
                    args.container,
                )
                data = document(width, kib)
                if args.wayland and app == "code":
                    cmd.append("--ozone-platform=wayland")
                session = (
                    nested(path.parent.parent, Path(tmp), env)
                    if args.wayland
                    else nullcontext()
                )
                with session as screen:
                    for profile in ("new", "reuse"):
                        row = measure(
                            server,
                            cmd,
                            env,
                            path,
                            data,
                            theme,
                            len(data) // width > 40,
                            screen,
                        )
                        pair.append(
                            dict(
                                round=n,
                                width=width,
                                kib=kib,
                                theme=theme,
                                app=app,
                                profile=profile,
                                **row,
                            )
                        )
                        print(profile, row, flush=True)
            with out.open("x") as file:
                json.dump(pair, file)
    finally:
        server.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in APPS:
        parser.add_argument(item, type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--wayland", action="store_true", help="Sway en Xvfb con XWayland desactivado"
    )
    parser.add_argument("--pilot", nargs=2, type=int, metavar=("WIDTH", "KIB"))
    parser.add_argument(
        "--container", action="store_true", help="Solo dentro de un contenedor aislado"
    )
    args = parser.parse_args()
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        run(args)
    else:
        if verify(args.code.parent / "resources/app") != json.loads(
            Path(__file__).with_name("builtin-linux.json").read_text("utf8")
        ):
            raise ValueError("Extensiones de referencia distintas")
        args.output.mkdir(parents=True, exist_ok=True)
        metadata = dict(
            binaries={app: digest(getattr(args, app)) for app in APPS},
            aurora=files(AURORA),
            pilot=args.pilot,
            container=args.container,
            reference=LOCK,
            probe=digest(Path(__file__)),
            x11=digest(Path(__file__).with_name("x11.py")),
        )
        if args.wayland:
            metadata.update(
                compositor=command("sway", "-v"),
                config=CONFIG,
                sway=digest(Path(__file__).with_name("sway_session.py")),
            )
        manifest = args.output / "metadata.json"
        if manifest.exists():
            if json.loads(manifest.read_text("utf8")) != metadata:
                raise ValueError("No mezclar sondas, ejecutables ni configuraciones")
        else:
            with manifest.open("x", encoding="utf8") as stream:
                json.dump(metadata, stream, indent=2)
                stream.write("\n")
        sp.run(
            [
                "xvfb-run",
                "-a",
                "-s",
                "-screen 0 1440x960x24 -dpi 96",
                sys.executable,
                *sys.argv,
            ],
            env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
            check=True,
        )
