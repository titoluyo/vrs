"""P06. Buscar pulsando teclas y comprobar el regreso al documento."""

import json
from time import monotonic, sleep

from fixture import files
from x11 import X11, xd


CASES = (
    (("ctrl+k", "ctrl+s"), '"ctrl+k ctrl+s"'),
    (("ctrl+w",), '"ctrl+w"'),
    (("ctrl+k", "ctrl+s", "ctrl+shift+p"), '"ctrl+shift+p"'),
)


def validate(states):
    expected = [query for _, query in CASES] + ["inicio"]
    for state, value in zip(states, expected, strict=True):
        if (not state["focus"] or not state["title"].startswith("alpha.txt ")
                or state["clipboard"] != value):
            raise ValueError(f"Se esperaba {value} en alpha.txt. Se obtuvo {state}")


def open_alpha(code, window):
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    screen.seed(b"alpha.txt")
    sleep(0.2)
    xd("key", "ctrl+p")
    sleep(0.6)
    xd("key", "ctrl+v")
    sleep(3 if code else 1)
    xd("key", "Return")
    deadline = monotonic() + 6
    while not screen.title().startswith("alpha.txt "):
        if monotonic() >= deadline:
            raise ValueError("El archivo de prueba no llegó a abrirse antes de iniciar la consulta")
        sleep(0.2)
    sleep(0.5)
    return screen


def open_table(code, window):
    screen = open_alpha(code, window)
    xd("key", "--delay", 120, "ctrl+k", "ctrl+s")
    sleep(1)
    return screen


def exercise(code, window, pid, out):
    del pid
    screen = open_table(code, window)
    result = []

    def copy():
        screen.seed(b"pendiente")
        sleep(0.2)
        xd("key", "--delay", 120, "ctrl+a", "ctrl+c")
        sleep(0.4)
        result.append(dict(title=screen.title(), focus=screen.focused(), clipboard=screen.clipboard()))

    def toggle():
        xd("mousemove", 1064, 154, "click", 1, "mousemove", 1100, 600)
        sleep(0.3)

    for i, (keys, _) in enumerate(CASES):
        if i:
            xd("key", "alt+k")
            sleep(0.35)
        else:
            toggle()
        xd("key", "--delay", 140, *keys)
        sleep(1)
        screen.capture(out / f"record-{i}.png")
        toggle()
        copy()
    xd("key", "--delay", 160, "alt+k", "ctrl+s", "Escape")
    sleep(0.7)
    screen.capture(out / "back.png")
    copy()
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
