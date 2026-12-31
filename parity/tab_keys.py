"""P03 y P05. Recorrer pestañas en orden visible, en un grupo y en toda la ventana."""

import json
from time import sleep

from fixture import files
from x11 import X11, xd

# Grupo izquierdo A B D, con B activo y A como último archivo visitado.
# Al dividir A y abrir E, el grupo derecho queda en A E.
STEPS = [
    ("next", "d", "ctrl+Next"),
    ("recent", "b", "ctrl+Tab"),
    ("previous", "a", "ctrl+Prior"),
    ("wrap", "d", "ctrl+Prior"),
    ("first", "a", "ctrl+Next"),
    ("split", "a", "ctrl+backslash"),
    ("side", "e", None),
    ("local-first", "a", "ctrl+k ctrl+Next"),
    ("local-last", "e", "ctrl+k ctrl+Prior"),
    ("to-first", "a", "ctrl+Next"),
    ("middle", "b", "ctrl+Next"),
    ("last", "d", "ctrl+Next"),
    ("to-second", "a", "ctrl+Next"),
    ("second-last", "e", "ctrl+Next"),
    ("previous-local", "a", "ctrl+Prior"),
    ("to-left", "d", "ctrl+Prior"),
    ("left-recent", "b", "ctrl+Tab"),
]


def validate(states):
    for (label, expected, _), state in zip(STEPS, states, strict=True):
        if (state["step"] != label or not state["focus"]
                or not state["title"].startswith(f"{expected}.txt ")
                or state.get("clipboard") != expected):
            raise ValueError(f"Se esperaba {expected}.txt en {label}. Se obtuvo {state}")


def exercise(code, window, pid, out, *, egui):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    states = []

    def open_row(row):
        y = 126 + 21 * row if egui else 129 + 22 * row
        xd("mousemove", 94, y, "click", "--repeat", 2, "--delay", 140, 1)
        sleep(0.75)

    for row in range(3):
        open_row(row)
    for x in ((384, 480) if egui else (392, 478)):
        xd("mousemove", x, 53, "click", 1)
        sleep(0.6)
    xd("mousemove", 1220, 780)
    for step, _, shortcut in STEPS:
        if shortcut:
            xd("key", "--delay", 100, *shortcut.split())
        else:
            open_row(3)
        sleep(0.65)
        screen.capture(out / f"{step}.png")
        screen.seed(b"BASE")
        sleep(0.15)
        xd("key", "--delay", 60, "ctrl+Home", "shift+End", "ctrl+c")
        sleep(0.4)
        states.append(dict(step=step, title=screen.title(), focus=screen.focused(),
                           clipboard=screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
