"""Confirmar el guardado Unicode y la salida normal con Ctrl+Q en Linux."""

import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep

from fixture import digest, verify
from sway_session import nested
from transition import configure, launch, wait, window
from two_windows import focus, keys
from x11 import X11


def trial(app, binary, wayland, container):
    with TemporaryDirectory() as tmp:
        base = Path(tmp) / "test"
        path, command, env = configure(base, app, binary, "base", container)
        if wayland and app == "code":
            command.append("--ozone-platform=wayland")
        expected = b"x" + path.read_bytes()
        with nested(base, Path(tmp), env) if wayland else nullcontext() as screen:
            with launch(command + [path], env) as (proc, _tree):
                if screen:
                    wait(proc, lambda: "a.txt" in screen.title(), "ventana", 0.05)
                else:
                    screen = X11(wait(proc, window, "ventana", 0.05))
                    focus(screen.window)

                sleep(3 if app == "code" else 0.5)
                if not screen.focused():
                    raise RuntimeError("La ventana de prueba perdió el foco")
                keys("ctrl+Home", "x", "ctrl+s")
                wait(proc, lambda: path.exists() and path.read_bytes() == expected, "guardado")
                if not screen.focused():
                    raise RuntimeError("El editor perdió el foco tras guardar")
                keys("ctrl+q")
                code = proc.wait(timeout=15)
                if code != 0 or path.read_bytes() != expected:
                    raise RuntimeError(f"Salida {code} o archivo alterado al cerrar")
                return dict(exit_code=code, document=digest(path))


def run(args):
    binary = args.binary.resolve(strict=True)
    if args.app == "code":
        builtins = verify(binary.parent / "resources/app")
        if builtins != json.loads(Path(__file__).with_name("builtin-linux.json").read_bytes()):
            raise ValueError("Extensiones de referencia distintas")
    trials = [trial(args.app, binary, args.wayland, args.container) for _ in range(3)]
    result = dict(app=args.app, binary=digest(binary), wayland=args.wayland, trials=trials)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=["code", "qt"])
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--container", action="store_true", help="Solo en un contenedor aislado")
    args = parser.parse_args()
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        run(args)
    else:
        subprocess.run(
            ["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96", sys.executable, *sys.argv],
            env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
            check=True,
        )
