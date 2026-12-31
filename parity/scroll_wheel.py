"""7.6G. Medición de la rueda de Qt en Xvfb o en un Sway privado anidado."""

import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from extraction import CASES
from fixture import digest
from sway_session import CONFIG, nested
from transition import configure, document, elapsed, launch, window
from varied import varied
from x11 import run, wait, xd

# Filas completas a partir de la segunda. La primera puede contener el cursor.
DIRECTIONS = (5,) * 10 + (4,) * 10
OFFSETS = tuple(range(3, 31, 3)) + tuple(range(27, -1, -3))


def documents():
    for width, kib in CASES:
        if kib * 1024 // width > 65:
            yield f"{width}-{kib}", document(width, kib)
    yield "varied", varied()


def order(n):
    return ("before", "after") if n % 2 else ("after", "before")


def exercise(server, cmd, env, path, screen):
    from Xlib import X
    from Xlib.ext import xtest

    def pixels(offset=0):
        return server.screen().root.get_image(
            120, 111 + 19 * offset, 120, 14, X.ZPixmap, 0xFFFFFFFF
        ).data

    with launch(cmd + [path], env) as (proc, tree):
        if screen:
            wait(proc, lambda: "a.txt" in screen.title(), "cliente Wayland", 0.02)
            if not screen.focused():
                raise RuntimeError("El cliente de Sway no tiene el foco")
        else:
            w = wait(proc, window, "cliente X11", 0.02)
            xd("windowsize", w, 1280, 800, "windowmove", w, 0, 0, "windowfocus", w)
            if xd("getwindowfocus") != w:
                raise RuntimeError("El cliente X11 no tiene el foco")
        xd("mousemove", 640, 390)
        sleep(1)
        frames = [pixels(i) for i in range(31)]
        if len(set(frames)) != len(frames):
            raise ValueError("Las filas iniciales no son distinguibles")
        samples = []
        for button, target in zip(DIRECTIONS, OFFSETS, strict=True):
            start = monotonic()
            for event in (X.ButtonPress, X.ButtonRelease):
                xtest.fake_input(server, event, button)
            server.flush()
            wait(proc, lambda: pixels() == frames[target], f"fila {target + 2}")
            samples.append(elapsed(start))
            sleep(0.06)
            if pixels() != frames[target]:
                raise ValueError(f"Desplazamiento inestable en la fila {target + 2}")
        tree.stop()
        xd("key", "ctrl+shift+w")
        if proc.wait(timeout=10) != 0:
            raise RuntimeError("Cierre anormal")
        return dict(
            samples_ms=samples,
            rss_kib=tree.peak,
            frames=sha256(b"".join(frames)).hexdigest(),
        )


def series(before, after, wayland, stages=False):
    from Xlib import display

    builds = dict(before=before.resolve(), after=after.resolve())
    inputs = dict(documents())
    result = dict(
        binaries={name: digest(path) for name, path in builds.items()},
        documents={name: sha256(data).hexdigest() for name, data in inputs.items()},
        probe=digest(Path(__file__)),
        monitor=digest(Path(__file__).with_name("transition.py")),
        display="xcb",
        rows=[],
    )
    if stages:
        result["instrumented"] = True
        result["source"] = digest(Path(__file__).resolve().parents[1] / "qt/scroll_bench.cpp")
    if wayland:
        result.update(display="wayland", compositor=run("sway", "-v"), config=CONFIG)
    server = display.Display()
    try:
        for n in range(1, 5):
            for case, data in inputs.items():
                for label in order(n):
                    print(n, case, label, flush=True)
                    with TemporaryDirectory() as tmp:
                        base = Path(tmp) / "out"
                        path, cmd, env = configure(base, "qt", builds[label], "base", False)
                        if stages:
                            trace = base / "trace.json"
                            env["VRS_WHEEL_TRACE"] = str(trace)
                        path.write_bytes(data)
                        session = nested(base, Path(tmp), env) if wayland else nullcontext()
                        with session as screen:
                            row = exercise(server, cmd, env, path, screen)
                        if stages:
                            row["stages"] = json.loads(trace.read_bytes())
                        if path.read_bytes() != data:
                            raise ValueError("Cambió el archivo al desplazar")
                        result["rows"].append(dict(round=n, case=case, build=label, **row))
    finally:
        server.close()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--stages", action="store_true", help="Usar dos sondas scroll-bench")
    args = parser.parse_args()
    if os.environ.get("VRS_PRIVATE_XVFB") != "1" or not os.environ.get("XAUTHORITY"):
        parser.error("Se requiere una pantalla Xvfb privada")
    if args.output.exists():
        parser.error("La salida debe ser nueva")
    data = series(args.before, args.after, args.wayland, args.stages)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
