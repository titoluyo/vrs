"""P02 y P04. Pestañas con el mismo nombre en carpetas diferentes."""

import json
from time import sleep

from fixture import files
from x11 import X11, xd

SAMPLES = {
    "one/readme.txt": "primero",
    "two/readme.txt": "segundo",
    "three/one/readme.txt": "tercero",
}
STEPS = ("one", "two", "three", "back", "single")


def setup(root):
    for relative, text in SAMPLES.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def validate(states):
    order = [*SAMPLES.values(), "segundo", "primero"]
    for step, value, state in zip(STEPS, order, states, strict=True):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith("readme.txt ")
                or state["clipboard"] != value):
            raise ValueError(f"Se esperaba {value} en {step}. Se obtuvo {state}")


def exercise(code, window, pid, out):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    states = []
    for step, path in zip(STEPS, [*SAMPLES, None, None], strict=True):
        if path:
            screen.seed(path.encode())
            sleep(0.2)
            xd("key", "ctrl+p")
            sleep(0.6)
            xd("key", "ctrl+v")
            sleep(2.5 if code else 0.95)
            xd("key", "Return")
        else:
            xd("key", "ctrl+w")
        sleep(0.8)
        screen.capture(out / f"{step}.png")
        screen.seed(b"BASE")
        sleep(0.2)
        xd("key", "--delay", 100, "ctrl+Home", "shift+End", "ctrl+c")
        sleep(0.4)
        states.append(dict(step=step, title=screen.title(), focus=screen.focused(),
                           clipboard=screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
