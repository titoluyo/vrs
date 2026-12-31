"""P02 y P03. Señales de cierre y cambios sin guardar al pasar el puntero."""

import json
from time import sleep

from fixture import files
from x11 import X11, xd

# Tres pestañas permanentes A B D. Solo se cierra B, sin activarla.
STEPS = {
    "rest": "d", "label": "d", "button": "d", "back": "d",
    "neighbor": "d", "active": "d", "away": "d", "modified": "● a",
    "dirty": "d", "dirty-label": "d", "dirty-button": "d", "dirty-back": "d",
    "close": "d", "after": "d", "return": "● a", "undo": "a",
}
COPIED = {"after": "d", "return": "xa", "undo": "a"}


def check_indicator(step, strip):
    # Perfil Linux a escala 1. La × tiene dos trazos finos y el punto,
    # un diámetro de ocho píxeles. Ignorar la transición entre pestañas.
    if step in ("rest", "away"):
        expected = range(1)
    elif step in ("label", "button", "dirty-button"):
        expected = range(3, 7)
    elif step in ("dirty", "dirty-label", "dirty-back"):
        expected = range(7, 10)
    else:
        return
    icon = strip.crop((64, 10, 79, 24)).convert("L")
    width = max(sum(icon.getpixel((x, y)) > 100 for x in range(icon.width))
                for y in range(icon.height))
    if width not in expected:
        raise ValueError(f"Indicador inesperado en {step} ({width} píxeles por fila)")


def validate(states):
    for (step, name), state in zip(STEPS.items(), states, strict=True):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith(f"{name}.txt ")):
            raise ValueError(f"Se esperaba {name}.txt en {step}. Se obtuvo {state}")
        if step in COPIED and state.get("clipboard") != COPIED[step]:
            raise ValueError(f"Contenido inesperado en {step}: {state}")


def exercise(code, window, pid, out):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    states = []

    def point(label, x=1220):
        xd("mousemove", x, 780 if x == 1220 else 53)
        sleep(0.26)
        screen.capture(out / f"{label}.png")
        state = dict(step=label, title=screen.title(), focus=screen.focused())
        if label in COPIED:
            screen.seed(b"BASE")
            sleep(0.15)
            xd("key", "--delay", 65, "ctrl+Home", "shift+End", "ctrl+c")
            sleep(0.4)
            state["clipboard"] = screen.clipboard()
        states.append(state)

    for row in range(3):
        xd("mousemove", 94, 129 + 22 * row, "click", "--repeat", 2, "--delay", 140, 1)
        sleep(0.75)
    point("rest")
    point("label", 390)
    point("button", 422)
    point("back", 390)
    point("neighbor", 480)
    point("active", 565)
    point("away")
    xd("mousemove", 390, 53, "click", 1)
    sleep(0.4)
    xd("key", "--delay", 85, "ctrl+Home", "x")
    sleep(0.55)
    point("modified")
    xd("mousemove", 565, 53, "click", 1)
    sleep(0.4)
    point("dirty")
    point("dirty-label", 390)
    point("dirty-button", 422)
    point("dirty-back", 390)
    point("close", 508)
    xd("click", 1)
    sleep(0.4)
    point("after")
    xd("key", "ctrl+Prior")
    sleep(0.4)
    point("return")
    xd("key", "ctrl+z")
    sleep(0.6)
    point("undo")
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
