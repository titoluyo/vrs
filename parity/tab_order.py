"""P02 y P03. Apertura y sustitución desde una pestaña intermedia."""

import json
from time import sleep

from fixture import files
from x11 import X11, xd

# Los dos archivos iniciales y cuatro adicionales en la raíz, después de src.
FILES = "abdefg"
COPIED = {"third", "recent", "pin", "fourth", "fifth"}
STEPS = {
    "first": "a", "second": "b", "last": "d", "return": "a",
    "insert": "e", "right": "b", "replace-right": "f", "left": "a",
    "replace-left": "g", "third": "b", "recent": "g", "pin": "g",
    "middle": "b", "new": "e", "fourth": "e", "fifth": "d",
}


def setup(root):
    for name in FILES:
        (root / f"{name}.txt").write_text(name, "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def validate(states):
    for (step, name), state in zip(STEPS.items(), states, strict=True):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith(f"{name}.txt ")
                or (step in COPIED and state.get("clipboard") != name)):
            raise ValueError(f"Se esperaba {name}.txt en {step}. Se obtuvo {state}")


def exercise(code, window, pid, out, *, egui):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    states = []

    def record(step):
        sleep(0.8)
        screen.capture(out / f"{step}.png")
        state = dict(step=step, title=screen.title(), focus=screen.focused())
        if step in COPIED:
            screen.seed(b"BASE")
            sleep(0.2)
            xd("key", "--delay", 100, "ctrl+Home", "shift+End", "ctrl+c")
            sleep(0.4)
            state["clipboard"] = screen.clipboard()
        states.append(state)

    def open_file(step, double=False):
        index = FILES.index(STEPS[step])
        y = 126 + 21 * index if egui else 129 + 22 * index
        xd("mousemove", 94, y, "click", "--repeat", 2 if double else 1, "--delay", 85, 1)
        record(step)

    def tab(step, index, double=False):
        x = 384 + 96 * index if egui else 392 + 86 * index
        xd("mousemove", x, 53, "click", "--repeat", 2 if double else 1, "--delay", 85, 1)
        record(step)

    for step in ("first", "second", "last"):
        open_file(step, True)
    for step in ("return", "insert", "right", "replace-right", "left", "replace-left"):
        open_file(step)
    tab("third", 2)
    xd("key", "--delay", 110, "ctrl+Tab")
    record("recent")
    tab("pin", 1, True)
    open_file("middle")
    open_file("new", True)
    tab("fourth", 3)
    tab("fifth", 4)
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
