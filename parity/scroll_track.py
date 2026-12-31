"""P05. Contrastar los saltos con la barra vertical sobre el documento de 200 filas."""

import json
from time import sleep

from fixture import files
from x11 import X11, xd


# Inicio y fin del gesto, altura de lectura y texto copiado en VS Code.
# En el interior, leer lejos de los bordes evita desplazar la vista al
# seleccionar una fila parcialmente visible antes del siguiente arrastre.
STEPS = [
    ("middle", 429, 429, 240, "108 texto"),
    ("thumb", 429, 298, 240, "063 texto"),
    ("hold", 565, 625, 240, "176 texto"),
    ("bottom", 757, 757, 104, "200 texto"),
    ("top", 97, 97, 104, "001 café e\u0301 🌍"),
]


def validate(states):
    previous = "001"
    for state, (step, _, _, _, line) in zip(states, STEPS, strict=True):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith("a.txt ")
                or state["selection"] != previous or state["line"] != line):
            raise ValueError(f"Se esperaba {line} en {step}. Se obtuvo {state}")
        previous = line


def validate_split(states):
    right, left, again = states
    # Comprobar primero que el grupo original alcanzó la línea de control.
    for step, state in (("left", left), ("right", right), ("return", again)):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith("a.txt ") or state["line"] != STEPS[0][-1]):
            raise ValueError(f"Se esperaba la misma fila en {step}. Se obtuvo {state}")


def split_views(screen, out, sample):
    xd("mousemove", 938, 50, "click", 1)
    sleep(0.8)
    screen.capture(out / "split.png")
    states = []
    for step, x in (("right", 785), ("left", 470), ("return", 785)):
        screen.seed(b"pendiente")
        sleep(0.2)
        xd("mousemove", x, sample, "click", 1)
        xd("key", "--delay", 100, "Home", "shift+End", "ctrl+c")
        sleep(0.4)
        states.append(dict(step=step, focus=screen.focused(), title=screen.title(),
                           line=screen.clipboard()))
    return states


def exercise(code, window, pid, out, *, split=False):
    del pid
    screen = X11(window) if isinstance(window, str) else window
    if code:
        sleep(3)
    xd("mousemove", 94, 129, "click", 1)
    sleep(1)
    xd("mousemove", 435, 100, "click", 1)
    xd("key", "--delay", 100, "ctrl+Home", *["shift+Right"] * 3)
    states = []
    for step, start, end, sample, _ in STEPS:
        xd("mousemove", 971, start, "sleep", 0.3, "mousedown", 1, "sleep", 0.15)
        if start != end:
            xd("mousemove", 971, (start + end) // 2, "sleep", 0.15, "mousemove", 971, end)
        xd("mouseup", 1)
        sleep(0.65)
        screen.capture(out / f"{step}.png")
        if split:
            states = split_views(screen, out, sample)
            break
        state = dict(step=step, focus=screen.focused(), title=screen.title())
        screen.seed(b"pendiente")
        sleep(0.2)
        xd("key", "ctrl+c")
        sleep(0.4)
        state["selection"] = screen.clipboard()
        xd("mousemove", 440, sample, "click", 1)
        xd("key", "--delay", 100, "Home", "shift+End", "ctrl+c")
        sleep(0.4)
        state["line"] = screen.clipboard()
        states.append(state)
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")
