"""P05 ampliado en Xvfb privado. Verifica la vista previa y el texto desde el cursor."""

import json
from time import sleep

from PIL import Image

from fixture import files
from probe import run_probe
from x11 import X11, xd

QUERIES = {
    "column": "150:5",
    "near": "153",
    "negative": "-1",
    "over": "300",
    "zero": "0",
    "comma": "8,4",
    "bad": "a",
}


def exercise(code, window, pid, out):
    screen = X11(window)
    screen.seed()
    xd("mousemove", 94, 129, "click", 1)
    sleep(0.65)
    xd("mousemove", 510, 145, "click", 1, "mousemove", 1250, 775)
    sleep(0.35)
    trace = []

    def key(*keys):
        xd("key", "--delay", 80, *keys)

    def snap(name):
        sleep(0.5)
        screen.capture(out / (name + ".png"))
        trace.append(dict(step=name, clipboard=screen.clipboard(),
                          focus=screen.focused(), title=screen.title()))

    key("ctrl+Home", "Right", "shift+Right", "shift+Right")
    snap("start")
    key("ctrl+g")
    snap("prompt")
    key("1", "5", "0")
    snap("preview")
    key("Escape", "ctrl+c")
    snap("cancel")
    for name, query in QUERIES.items():
        key("ctrl+g")
        xd("type", "--delay", 80, "--", query)
        snap(name + "-before")
        key("Return")
        sleep(0.5)
        key("Escape", "shift+End", "ctrl+c")
        snap(name)
        key("Left")
    (out / "result.json").write_text(json.dumps(trace, indent=2), "utf8")


def report(out, binary):
    project = files(out / "project")
    if project != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("El salto alteró el proyecto")
    trace = json.loads((out / "result.json").read_text("utf8"))
    steps = ["start", "prompt", "preview", "cancel"]
    for name in QUERIES:
        steps.extend((name + "-before", name))
    states = {}
    for sample, step in zip(trace, steps, strict=True):
        if sample["step"] != step or not sample["focus"]:
            raise ValueError(f"Orden o foco incorrecto en {step}")
        state = dict(document=sample["title"].split()[0], clipboard=sample["clipboard"])
        if step in ("preview", "cancel", "column-before"):
            # Fila de destino centrada en la ventana de 1280 x 800 del perfil oscuro.
            with Image.open(out / (step + ".png")) as image:
                state["highlight"] = all(
                    image.getpixel((622, y))[:3] in ((39, 39, 39), (40, 40, 40))
                    for y in range(434, 447)
                )
        states[step] = state
    return dict(binary=binary, project=project, states=states)


if __name__ == "__main__":
    run_probe(__doc__, "jump", exercise, report)
