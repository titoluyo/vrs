"""P06. Espacios y tabuladores dentro y fuera de la selección."""

import json
from time import sleep

from PIL import Image

from fixture import files
from record_shortcut import open_alpha
from x11 import xd

TEXT = "a b  c   d\r\n\tuno\tfin  \r\nabc\tx\tZ\r\ncafé e\u0301   🌍\r\n"


def setup(root):
    (root / "alpha.txt").write_bytes(TEXT.encode())
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def exercise(code, window, pid, out):
    del pid
    screen = open_alpha(code, window)
    xd("key", "--delay", 200, "Escape", "ctrl+b")
    sleep(1.5 if code else 0.5)
    states = []

    def record(name, *keys):
        xd("key", "--delay", 90, *keys)
        screen.seed(b"BASE")
        sleep(0.6)
        screen.capture(out / f"{name}.png")
        xd("key", "ctrl+c")
        sleep(0.5)
        states.append(dict(name=name, focus=screen.focused(), clipboard=screen.clipboard()))

    record("start", "ctrl+Home")
    record("partial", "Right", *["shift+Right"] * 4)
    record("all", "ctrl+a")
    record("clear", "ctrl+Home")
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")


def validate(states):
    first = TEXT.splitlines(keepends=True)[0]
    for state, (name, text) in zip(states, [("start", first), ("partial", " b  "),
                                           ("all", TEXT), ("clear", first)], strict=True):
        if state != dict(name=name, focus=True, clipboard=text):
            raise ValueError(f"Selección inesperada en {name} · {state}")


# Perfil Linux a 96 ppp. Excluir la primera tabulación, que puede quedar
# debajo de la bombilla de acciones rápidas de VS Code.
DOTS = [(x, 99) for x in (135, 152, 160, 177, 186, 194)]
DOTS += [(220, 118), (228, 118), (177, 156), (186, 156), (194, 156)]
ARROWS = [(185, 118), (152, 137), (169, 137)]
EXPECTED = {"start": (0, 0), "partial": (3, 0), "all": (11, 3), "clear": (0, 0)}


def marks(path):
    with Image.open(path) as image:
        screen = image.convert("RGB")

    def visible(x, y, radius, minimum):
        # Tinta sobre azul, más clara que el fondo y más oscura que el texto.
        cell = screen.crop((x - radius, y - 3, x + radius + 1, y + 4))
        return sum(n for n, (r, g, b) in cell.getcolors() if 46 <= r < 100 and r < g < b) >= minimum

    return ([visible(x, y, 2, 5) for x, y in DOTS],
            [visible(x, y, 3, 10) for x, y in ARROWS])


def continuous(path):
    # Dos píxeles al pie de cada fila que Qt puede dejar sin fondo.
    with Image.open(path) as image:
        screen = image.convert("RGB")
        return all(screen.getpixel((145, y)) == (38, 79, 120) for y in (108, 109, 127, 128, 146, 147))


def validate_marks(out):
    if not continuous(out / "all.png"):
        raise ValueError("Fondo interrumpido entre filas seleccionadas")
    for name, (dots, arrows) in EXPECTED.items():
        expected = ([i < dots for i in range(len(DOTS))], [i < arrows for i in range(len(ARROWS))])
        if marks(out / f"{name}.png") != expected:
            raise ValueError(f"Marcas de selección incorrectas en {name}")
