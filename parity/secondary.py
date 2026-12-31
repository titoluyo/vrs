"""P01. Alternar la barra secundaria conservando la selección del editor."""

import json
from time import monotonic, sleep

from PIL import Image

from fixture import files
from x11 import X11, xd

STEPS = ("start", "hide", "show", "palette-hide", "palette-show")


def validate(states):
    for step, state in zip(STEPS, states, strict=True):
        visible = not step.endswith("hide")
        expected = [24] * 3 if visible else [31] * 3
        if (state["step"] != step or not state["focus"] or not state["title"].startswith("a.txt ")
                or state["clipboard"] != "001" or state["visible"] != visible
                or state["color"] != expected):
            raise ValueError(f"Estado inesperado al alternar la barra secundaria en {step}: {state}")


def exercise(code, window, pid, out):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    xd("mousemove", 94, 129, "click", "--repeat", 2, "--delay", 85, 1)
    sleep(1)
    xd("key", "--delay", 90, "ctrl+Home", "shift+Right", "shift+Right", "shift+Right")
    states = []
    for step in STEPS:
        if step.startswith("palette"):
            screen.seed(b"Toggle Secondary Side Bar Visibility")
            sleep(0.2)
            xd("key", "F1")
            sleep(0.6)
            xd("key", "ctrl+v")
            sleep(1.5)
            screen.capture(out / f"filter-{step}.png")
            xd("key", "Return")
        elif step != "start":
            xd("key", "--delay", 100, "ctrl+alt+b")
        sleep(1.5)
        image = out / f"{step}.png"
        screen.capture(image)
        with Image.open(image) as pixels:
            color = pixels.convert("RGB").getpixel((1010, 228))
        if color not in ((24, 24, 24), (31, 31, 31)):
            raise ValueError(f"Color desconocido en {step}: {color}")
        screen.seed(b"BASE")
        sleep(0.2)
        xd("key", "ctrl+c")
        deadline = monotonic() + 3
        sleep(0.45)
        copied = screen.clipboard()
        while copied == "BASE" and monotonic() < deadline:
            sleep(0.1)
            copied = screen.clipboard()
        states.append(dict(step=step, title=screen.title(), focus=screen.focused(),
                           color=color, visible=color == (24, 24, 24), clipboard=copied))
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
