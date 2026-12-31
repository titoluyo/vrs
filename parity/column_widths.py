"""P01. Medir el editor al estrechar la ventana después de mover el separador."""

import json
from time import sleep

from PIL import Image

from fixture import files
from x11 import X11, xd


# Extremos de la franja bajo las pestañas. El extremo derecho se excluye.
EXPECTED = [
    ("initial", 1280, 353, 979),
    ("drag", 1280, 353, 929),
    ("wide", 900, 335, 549),
    ("narrow", 820, 255, 469),
    ("minimum", 760, 223, 437),
    ("shrink", 625, 223, 437),
    ("restore", 1280, 223, 1092),
]


def edges(path):
    with Image.open(path) as shot:
        image = shot.convert("RGB")
        pixels = image.load()
        xs = [x for x in range(image.width) if pixels[x, 70] == (31, 31, 31)]
        if not xs or xs[-1] - xs[0] + 1 != len(xs):
            raise ValueError("No se pudo localizar la franja del editor")
        return image.width, xs[0], xs[-1] + 1


def validate(states):
    for state, (step, width, left, right) in zip(states, EXPECTED, strict=True):
        if (state["step"] != step or state["edges"] != [width, left, right]
                or not state["focus"] or not state["title"].startswith("a.txt ")):
            raise ValueError(f"Se esperaba {step} en [{left}, {right}). Se obtuvo {state}")
    if states[-1]["copy"] != "001":
        raise ValueError("Se perdió la selección al mover el separador")


def exercise(code, window, pid, out):
    del pid
    screen = X11(window) if isinstance(window, str) else window
    if code:
        sleep(3)
    xd("mousemove", 94, 129, "click", 1)
    sleep(1)
    xd("mousemove", 410, 100, "click", 1)
    xd("key", "--delay", 100, "ctrl+Home", *["shift+Right"] * 3)
    states = []
    for step, width, _, _ in EXPECTED:
        if step == "drag":
            xd("mousemove", 982, 320, "sleep", 0.2, "mousedown", 1, "sleep", 0.1,
               "mousemove", 957, 320, "sleep", 0.1, "mousemove", 932, 320,
               "sleep", 0.2, "mouseup", 1)
        elif step != "initial":
            screen.resize(width, 600)
        xd("mousemove", 10, 590)
        sleep(0.8)
        shot = out / f"{step}.png"
        # X11 puede entregar el fotograma anterior recortado al nuevo tamaño.
        # Esperar a que reaparezca la barra derecha sin exigir un ancho concreto.
        for _ in range(6):
            screen.capture(shot)
            bounds = edges(shot)
            if bounds[0] == width and bounds[2] < width:
                break
            sleep(0.3)
        else:
            raise ValueError(f"Ventana recortada al redimensionar en {step}")
        states.append(dict(step=step, edges=bounds, focus=screen.focused(), title=screen.title()))
    screen.seed(b"pendiente")
    sleep(0.2)
    xd("key", "ctrl+c")
    sleep(0.5)
    states[-1]["copy"] = screen.clipboard()
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")
