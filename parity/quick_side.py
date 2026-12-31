"""P04 y P05. Apertura en un grupo a la derecha con teclado y ratón."""

import json
from time import monotonic, sleep

from fixture import files
from x11 import X11, xd

SAMPLES = {"alpha.txt": "origen", "bravo.txt": "teclado", "charlie.txt": "boton"}
EXPECTED = {
    "initial": "alpha.txt",
    "shortcut": "bravo.txt",
    "left": "alpha.txt",
    "button": "charlie.txt",
    "close": "bravo.txt",
    "back": "alpha.txt",
    "right": "bravo.txt",
}


def setup(root):
    for name, text in SAMPLES.items():
        (root / name).write_text(text, "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def validate(states):
    for (step, name), state in zip(EXPECTED.items(), states, strict=True):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith(name + " ")
                or state["clipboard"] != SAMPLES[name]):
            raise ValueError(f"Se esperaba {name} en {step}. Se obtuvo {state}")


def exercise(code, window, pid, out):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    result = []

    def record(step):
        deadline = monotonic() + 3
        while not screen.title().startswith(EXPECTED[step] + " ") and monotonic() < deadline:
            sleep(0.1)
        sleep(0.4)
        screen.capture(out / f"{step}.png")
        xd("key", "--delay", 100, "ctrl+Home", "shift+End", "ctrl+c")
        sleep(0.4)
        result.append(dict(step=step, title=screen.title(), focus=screen.focused(),
                           clipboard=screen.clipboard()))

    def choose(step, key):
        screen.seed(EXPECTED[step].encode())
        sleep(0.2)
        xd("key", "ctrl+p")
        sleep(0.6)
        xd("key", "ctrl+v")
        sleep(2.5 if code else 0.95)
        screen.capture(out / f"filter-{step}.png")
        if key:
            xd("key", key)
        else:
            xd("mousemove", "921", "58")
            sleep(0.2)
            xd("click", "1")
            xd("mousemove", "1100", "600")
        record(step)

    choose("initial", "Return")
    choose("shortcut", "ctrl+Return")
    xd("key", "ctrl+1")
    record("left")
    choose("button", None)
    for step, key in [("close", "ctrl+w"), ("back", "ctrl+1"), ("right", "ctrl+2")]:
        xd("key", key)
        record(step)
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
    print([r["clipboard"] for r in result])
