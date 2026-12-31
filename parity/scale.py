"""Comprueba la geometría de Qt con escala forzada en una pantalla privada."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from fixture import digest

SCALES = (1, 1.25, 1.5, 2)


@contextmanager
def compositor(binary, runtime, width, height):
    if not binary:
        yield
        return
    args = [
        binary,
        "--backend=x11",
        "--renderer=pixman",
        "--shell=kiosk-shell.so",
        "--socket=vrs-scale",
        "--no-config",
        f"--width={width}",
        f"--height={height}",
        "--idle-time=0",
    ]
    with sp.Popen(
        args,
        env=dict(os.environ, HOME=str(runtime), XDG_RUNTIME_DIR=str(runtime)),
        stdout=sp.DEVNULL,
        stderr=sp.DEVNULL,
    ) as server:
        try:
            deadline = monotonic() + 8
            while not (runtime / "vrs-scale").is_socket():
                if server.poll() is not None or monotonic() >= deadline:
                    raise RuntimeError("Weston no creó el socket privado")
                sleep(0.05)
            yield
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=4)
                except sp.TimeoutExpired:
                    server.kill()


def measure(binary, weston, scale):
    platform = "wayland" if weston else "xcb"
    with TemporaryDirectory() as tmp, compositor(
        weston, Path(tmp), int(scale * 1280), int(scale * 800)
    ):
        env = dict(
            os.environ,
            HOME=tmp,
            XDG_RUNTIME_DIR=tmp,
            XDG_CONFIG_HOME=tmp + "/config",
            XDG_CACHE_HOME=tmp + "/cache",
            QT_QPA_PLATFORM=platform,
            QT_SCALE_FACTOR=str(scale),
        )
        for variable in (
            "QT_SCREEN_SCALE_FACTORS",
            "QT_AUTO_SCREEN_SCALE_FACTOR",
            "QT_FONT_DPI",
            "WAYLAND_DISPLAY",
        ):
            env.pop(variable, None)
        if weston:
            for key in ("DISPLAY", "XAUTHORITY"):
                env.pop(key, None)
            env.update(
                WAYLAND_DISPLAY="vrs-scale",
                WAYLAND_DEBUG="client",
                XDG_SESSION_TYPE="wayland",
            )
        result = sp.run([binary], env=env, text=True, capture_output=True, timeout=30)
        if not result.stdout.strip():
            raise RuntimeError(result.stderr[-1400:])
        item = json.loads(result.stdout)
        if item["scale"] != scale or item["platform"] != platform:
            raise ValueError(item)
        if weston and "wl_display" not in result.stderr:
            raise RuntimeError("No se registró el cliente Wayland")
        item["exit"] = result.returncode
        return item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--weston", type=Path)
    parser.add_argument("--private", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.private:
        if (
            not os.environ.get("XAUTHORITY")
            or os.environ.get("VRS_PRIVATE_XVFB") != "1"
        ):
            parser.error("Se necesita el Xvfb privado de la prueba")
        rows = [
            measure(args.binary.resolve(strict=True), args.weston, scale)
            for scale in SCALES
        ]
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(dict(binary=digest(args.binary), samples=rows), stream, indent=2)
            stream.write("\n")
        return int(any(row["exit"] for row in rows))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as private:
        auth = Path(private) / "Xauthority"
        auth.touch(mode=0o600)
        return sp.run(
            [
                "xvfb-run",
                "-a",
                "-f",
                auth,
                "-s",
                "-screen 0 2560x1600x24 -dpi 96",
                sys.executable,
                *sys.argv,
                "--private",
            ],
            env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
            timeout=180,
        ).returncode


if __name__ == "__main__":
    sys.exit(main())
