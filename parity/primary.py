"""P01 y P04. Posición, cierre y foco de la barra lateral principal en Linux."""

import json
from time import monotonic, sleep

from PIL import Image

from fixture import files
from x11 import X11, xd


STEPS = {
    "start": (24, 31, 24),
    "right": (31, 24, 24),
    "closed": (31, 31, 24),
    "cancel": (31, 31, 24),
    "focus": (31, 24, 24),
    "left": (24, 31, 24),
}


def validate(states):
    for state, (step, expected) in zip(states, STEPS.items(), strict=True):
        if (state["step"] != step or not state["focus"] or not state["title"].startswith("a.txt ")
                or state["clipboard"] != "001" or state["colors"] != [[c] * 3 for c in expected]):
            raise ValueError(f"Se perdió el estado del editor en {step}: {state}")


def exercise(code, window, pid, out):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    xd("mousemove", 94, 129, "click", "--repeat", 2, "--delay", 85, 1)
    deadline = monotonic() + 12
    while not screen.title().startswith("a.txt "):
        if monotonic() >= deadline:
            raise ValueError("El editor no abrió a.txt")
        sleep(0.2)
    sleep(1)
    xd("key", "--delay", 160, "ctrl+Home", "shift+Right", "shift+Right", "shift+Right")
    xd("mousemove", 622, 432)
    states = []
    for step in STEPS:
        if step == "focus":
            xd("key", "ctrl+0")
            sleep(0.8)
            screen.capture(out / "tree.png")
            xd("key", "ctrl+1")
        elif step != "start":
            move = step in ("right", "left")
            screen.seed(b"Toggle Primary Side Bar Position" if move else b"Close Primary Side Bar")
            sleep(0.25)
            xd("key", "F1")
            sleep(0.6)
            xd("key", "ctrl+v")
            sleep(1.1)
            screen.capture(out / f"filter-{step}.png")
            # Con la barra oculta la referencia ofrece otras acciones. No ejecutarlas.
            xd("key", "Escape" if step == "cancel" else "Return")
        # Electron puede aplicar el cambio de posición tras cerrar la paleta.
        # No enviar gestos nuevos durante la espera ni omitir un fallo al vencer.
        sleep(1.2)
        image = out / f"{step}.png"
        deadline = monotonic() + 10
        while True:
            screen.capture(image)
            with Image.open(image) as pixels:
                rgb = pixels.convert("RGB")
                colors = [rgb.getpixel((x, 406)) for x in (320, 960, 190)]
            if colors == [(c,) * 3 for c in STEPS[step]] or monotonic() >= deadline:
                break
            sleep(0.35)
        screen.seed(b"BASE")
        sleep(0.25)
        xd("key", "ctrl+c")
        sleep(0.65)
        deadline = monotonic() + 4
        copied = screen.clipboard()
        while copied == "BASE" and monotonic() < deadline:
            sleep(0.2)
            copied = screen.clipboard()
        states.append(dict(step=step, title=screen.title(), focus=screen.focused(),
                           colors=colors, clipboard=copied))
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos del proyecto")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
