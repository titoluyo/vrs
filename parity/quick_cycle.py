"""P04. Recorrer los recientes con Control pulsado y confirmar al soltar."""

import json
from time import sleep

from PIL import Image

from fixture import files
from x11 import X11, xd


# Consulta, pulsaciones adicionales de P, cancelar, texto de la pestaña final.
CASES = [
    ("zz-oak", 0, False, "oak"),
    ("zz-pine", 0, False, "pine"),
    ("zz-ash", 0, False, "ash"),
    ("", 0, False, "ash"),
    ("", 1, False, "pine"),
    ("", 2, False, "oak"),
    ("", 2, True, "oak"),
    ("zz-", 1, False, "oak"),
    ("", 3, False, "oak"),
]


def setup(root):
    for index in range(135):
        (root / f"filler-{index:03d}.rs").write_text(f"filler{index}", "utf8")
    for name in ["oak", "pine", "ash"]:
        (root / f"zz-{name}.txt").write_text(name, "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def selected(image):
    # Solo el perfil oscuro de Linux a 1280 × 800.
    with Image.open(image) as picture:
        if picture.size != (1280, 800):
            raise ValueError(picture.size)
        return [row for row in range(3)
                if picture.getpixel((611, 58 + row * 22))[:3] == (4, 57, 94)]


def observe(out, index, title, focus, clipboard):
    query, count, cancel, _ = CASES[index]
    image = out / (f"held{index}.png" if count else f"query{index}.png")
    return dict(query=query, count=count, cancel=cancel, title=title, focus=focus,
                clipboard=clipboard, selected=selected(image))


def validate(states):
    for case, state in zip(CASES, states, strict=True):
        query, count, cancel, text = case
        if (state["query"] != query or state["count"] != count or state["cancel"] != cancel
                or state["selected"] != [count % 3] or not state["focus"]
                or not state["title"].startswith(f"zz-{text}.txt ")
                or state["clipboard"] != text):
            raise ValueError(f"Se esperaba {case}. Se obtuvo {state}")


def exercise(code, window, pid, out):
    del pid
    screen = X11(window) if isinstance(window, str) else window
    states = []
    for index, (query, count, cancel, _) in enumerate(CASES):
        xd("key", "ctrl+p")
        sleep(0.5)
        if query:
            screen.seed(query.encode())
            sleep(0.2)
            xd("key", "ctrl+v")
        sleep(2 if code else 0.7)
        screen.capture(out / f"query{index}.png")
        if count:
            xd("keydown", "ctrl")
            try:
                for _ in range(count):
                    xd("key", "p")
                    sleep(0.35)
                screen.capture(out / f"held{index}.png")
                if cancel:
                    xd("key", "Escape")
            finally:
                xd("keyup", "ctrl")
        else:
            xd("key", "Return")
        sleep(0.9)
        xd("key", "Escape")
        sleep(0.2)
        xd("key", "--delay", 85, "ctrl+Home", "shift+End", "ctrl+c")
        sleep(0.3)
        states.append(observe(out, index, screen.title(), screen.focused(), screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
