"""P04 en Xvfb privado. Cambia de modo con el prefijo del cuadro de acceso rápido."""

import json
from time import sleep

from PIL import Image

from fixture import files
from probe import run_probe
from x11 import X11, xd


def exercise(code, window, pid, out):
    screen = X11(window)
    screen.seed()
    xd("mousemove", 94, 129, "click", 1)
    sleep(0.65)
    xd("mousemove", 510, 145, "click", 1, "mousemove", 1250, 775)
    sleep(0.35)
    trace = []

    def key(*keys):
        xd("key", "--delay", 85, *keys)

    def snap(name):
        sleep(0.65)
        screen.capture(out / (name + ".png"))
        trace.append(dict(step=name, clipboard=screen.clipboard(),
                          focus=screen.focused(), title=screen.title()))

    def query(keys, value, step):
        key(*keys)
        sleep(0.3)
        xd("type", "--delay", 45, "--", value)
        snap(step)

    def accept(step):
        key("Return")
        sleep(0.55)
        key("Escape")
        snap(step)

    key("ctrl+Home", "Right", "shift+Right", "shift+Right")
    snap("start")
    query(["ctrl+p"], ":150:5", "preview")
    key("Escape", "ctrl+c")
    snap("cancel")
    query(["ctrl+p"], ":150:5", "line")
    accept("jump")
    key("shift+End", "ctrl+c")
    snap("copied")
    key("Left")
    query(["F1", "BackSpace"], "b.txt", "file")
    accept("opened")
    query(["ctrl+p"], ">Toggle Primary Side Bar Visibility", "command")
    accept("sidebar")
    query(["ctrl+g", "BackSpace"], "c.txt", "nested")
    accept("child")
    query(["ctrl+p"], ">Toggle Panel", "panel")
    accept("visible")
    query(["F1"], "Toggle Panel", "again")
    accept("restored")
    query(["ctrl+p", "greater", "BackSpace"], "a.txt", "back")
    accept("end")
    (out / "result.json").write_text(json.dumps(trace, indent=2), "utf8")


def report(out, binary):
    project = files(out / "project")
    if project != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("La paleta alteró el proyecto")
    trace = json.loads((out / "result.json").read_text("utf8"))
    steps = [
        "start", "preview", "cancel", "line", "jump", "copied", "file", "opened",
        "command", "sidebar", "nested", "child", "panel", "visible", "again",
        "restored", "back", "end",
    ]
    states = {}
    for sample, step in zip(trace, steps, strict=True):
        if sample["step"] != step or not sample["focus"]:
            raise ValueError(f"Orden o foco incorrecto en {step}")
        state = dict(document=sample["title"].split()[0], clipboard=sample["clipboard"])
        with Image.open(out / (step + ".png")) as image:
            if step in ("preview", "line", "cancel"):
                state["highlight"] = all(
                    image.getpixel((622, y))[:3] in ((39, 39, 39), (40, 40, 40))
                    for y in range(434, 447)
                )
            if step in ("start", "sidebar", "child", "visible", "restored", "end"):
                panel = (24, 24, 24)
                state["bottom"] = image.getpixel((731, 661))[:3] == panel
                state["maximized"] = state["bottom"] and image.getpixel((622, 438))[:3] == panel
                if not state["maximized"]:
                    state["sidebar"] = image.getpixel((220, 300))[:3] == panel
        states[step] = state
    return dict(binary=binary, project=project, states=states)


if __name__ == "__main__":
    run_probe(__doc__, "prefix", exercise, report)
