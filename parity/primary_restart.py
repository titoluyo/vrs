"""P01. Cerrar el editor y medir la barra en otro proyecto del mismo perfil."""

import argparse
from copy import copy
import json
import os
from pathlib import Path
from time import monotonic, sleep

from PIL import Image

from fixture import files, verify
from primary import STEPS
from x11 import X11, xd


def observe(screen, output, side):
    expected = [list((value,) * 3) for value in STEPS[side]]
    deadline = monotonic() + 10
    while True:
        screen.capture(output)
        with Image.open(output) as image:
            rgb = image.convert("RGB")
            colors = [list(rgb.getpixel((x, 406))) for x in (320, 960, 190)]
        if colors == expected and screen.focused():
            return colors
        if monotonic() >= deadline:
            raise ValueError(f"Se esperaba {side} en {output} y se obtuvo {colors}")
        sleep(0.3)


def measure(code, window, pid, out):
    del pid
    screen = X11(window) if isinstance(window, str) else window
    if code:
        sleep(2)
    side = "right" if out.name == "second" else "left"
    states = {side: observe(screen, out / "initial.png", side)}
    if out.name != "third":
        screen.seed(b"Toggle Primary Side Bar Position")
        sleep(0.3)
        xd("key", "F1")
        sleep(0.6)
        xd("key", "ctrl+v")
        sleep(1)
        xd("key", "Return")
        side = "left" if side == "right" else "right"
        states[side] = observe(screen, out / "changed.png", side)
        sleep(1)
    (out / "positions.json").write_text(json.dumps(states), "utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("code", "qt"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--container", action="store_true")
    parser.add_argument("--wayland", action="store_true")
    args = parser.parse_args()
    if args.wayland:
        from sway_flow import capture
    else:
        from x11 import capture
    if os.getenv("VRS_PRIVATE_XVFB") != "1" or not os.getenv("XAUTHORITY"):
        parser.error("Se requiere un servidor Xvfb privado")
    if args.app == "code" and verify(args.binary.resolve().parent / "resources/app") != json.loads(
        Path(__file__).with_name("builtin-linux.json").read_text("utf8")
    ):
        parser.error("Referencia de Linux distinta")
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    for project in ("first", "second", "third"):
        run = copy(args)
        run.output = root / project
        capture(run, measure=measure, reuse=None if project == "first" else root / "first", close=True)
        if files(run.output / "project") != json.loads((run.output / "initial.json").read_bytes()):
            raise ValueError("Se modificaron los archivos de prueba")


if __name__ == "__main__":
    main()
