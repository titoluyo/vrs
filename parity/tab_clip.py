"""P03. Cierre central en una pestaña parcialmente visible de la barra Qt."""

import json
from time import sleep

from fixture import files
from x11 import X11, xd

# Coordenadas del perfil Linux a 1280 × 800, escala 1. G empieza en
# x = 862. La flecha derecha y la acción de división quedan sobre la
# prolongación de la pestaña que QTabBar devuelve al consultar tabAt.
RELEASE = {"outside": 931, "arrow": 912, "inside": 877}
NAMES = "abcdefgh"


def setup(root):
    for name in NAMES:
        (root / f"{name}.txt").write_text(name, "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def exercise(code, window, pid, out, *, release):
    del code, pid
    screen = X11(window) if isinstance(window, str) else window
    states = []

    def record(step):
        sleep(0.4)
        states.append(dict(step=step, title=screen.title(), focus=screen.focused()))

    for index, name in enumerate(NAMES):
        xd("mousemove", 94, 129 + 22 * index, "click", "--repeat", 2, "--delay", 85, 1)
        record(name)
    xd("key", "ctrl+Next")
    record("first")
    screen.capture(out / "first.png")
    xd("mousemove", 873, 53, "mousedown", 2)
    try:
        sleep(0.2)
        xd("mousemove", RELEASE[release], 53)
        sleep(0.2)
    finally:
        xd("mouseup", 2)
    record(release)
    screen.capture(out / "released.png")

    # Desde A, dos pasos atrás llevan a G solo si se conservó la pestaña.
    xd("key", "--delay", 125, "ctrl+Prior", "ctrl+Prior")
    record("target")
    screen.seed(b"BASE")
    sleep(0.2)
    xd("key", "--delay", 100, "ctrl+Home", "shift+End", "ctrl+c")
    sleep(0.4)
    states[-1]["clipboard"] = screen.clipboard()
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")


def validate(states, release):
    target = "f" if release == "inside" else "g"
    steps = [*NAMES, "first", release, "target"]
    for state, step, name in zip(states, steps, NAMES + "aa" + target, strict=True):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith(f"{name}.txt ")
                or (step == "target" and state.get("clipboard") != name)):
            raise ValueError(f"Se esperaba {name}.txt en {step}. Se obtuvo {state}")
