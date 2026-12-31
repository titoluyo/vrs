"""P06. Selección con el ratón en texto plano, sin editar archivos personales."""

import json
from pathlib import Path
from time import sleep

from PIL import Image

from fixture import files
from record_shortcut import open_alpha
from x11 import xd

TEXT = "uno  café.foo_bar  ++  e\u0301lan\r\ndos  👩🏽‍💻  東京 fin\r\ntres\r\n"
# Perfil de 1280 × 800 con la barra lateral oculta.
CASES = [
    ("start", 135, 98, 2),
    ("space", 157, 98, 2),
    ("accent", 179, 98, 2),
    ("dot", 203, 98, 2),
    ("identifier", 233, 98, 2),
    ("sign", 292, 98, 2),
    ("combining", 326, 98, 2),
    ("emoji", 173, 117, 2),
    ("after", 326, 136, 2),
    ("line", 182, 98, 3),
    ("forward", 179, 98, 2),
    ("backward", 233, 98, 2),
]


def setup(root):
    (root / "alpha.txt").write_bytes((TEXT + "fin\r\n" * 150).encode())
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def validate(states):
    for (name, *_), state, expected in zip(CASES, states, reference(), strict=True):
        if state["name"] != name or not state["focus"] or state != expected:
            raise ValueError(f"Selección inesperada en {name}: {state}")


def reference():
    path = Path(__file__).parent / "phase76g/mouse-words/reference.json"
    return json.loads(path.read_bytes())


def line_pixels(path):
    # Copiar sin selección también devuelve la línea. Comprobar el fondo
    # de la selección en la primera fila antes de pulsar Ctrl+C.
    with Image.open(path) as image:
        region = image.crop((120, 89, 370, 109)).convert("RGB")
        return sum(region.getpixel((x, y)) == (38, 79, 120)
                   for x in range(region.width) for y in range(region.height))


def exercise(code, window, pid, out):
    del pid
    screen = open_alpha(code, window)
    xd("key", "--delay", 200, "Escape", "ctrl+b")
    sleep(0.5)
    states = []
    for name, x, y, clicks in CASES:
        screen.seed(b"BASE")
        sleep(0.2)
        if name in ("forward", "backward"):
            xd("mousemove", x, y, "click", 1, "mousedown", 1)
            sleep(0.15)
            try:
                xd("mousemove", 233 if name == "forward" else 135, y)
                sleep(0.2)
            finally:
                xd("mouseup", 1)
        else:
            xd("mousemove", x, y, "click", "--repeat", clicks, "--delay", 90, 1)
        sleep(0.2)
        screen.capture(out / f"{name}.png")
        xd("key", "ctrl+c")
        sleep(0.5)
        states.append(dict(name=name, focus=screen.focused(), clipboard=screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")
    if not line_pixels(out / "line.png"):
        raise ValueError("El triple clic no resaltó la línea")
