"""P04. Quitar rutas recientes sin cerrar pestañas ni modificar el documento."""

import json
from time import monotonic, sleep

from PIL import Image

from fixture import files
from x11 import X11, xd


# Número de filas y selección desde cero en la ventana de 1280 × 800.
LISTS = {
    "fresh": (0, None), "initial": (3, 0), "inactive": (2, 0),
    "reopened": (2, 0), "current": (1, None), "last": (1, 0),
    "empty": (0, None), "still-empty": (0, None), "filter": (1, 0), "again": (1, 0),
}
STEPS = ["fresh", "oak", "pine", "ash", "initial", "inactive", "tabs", "reopened",
         "current", "after", "last", "empty", "restored", "end", "still-empty",
         "filter", "pine-again", "again"]


def setup(root):
    for name in ("oak", "pine", "ash"):
        (root / f"zz-{name}.txt").write_text(name, "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def observe(out, step):
    if step not in LISTS:
        return {}
    with Image.open(out / f"{step}.png") as image:
        if image.size != (1280, 800):
            raise ValueError(image.size)
        colors = [image.getpixel((611, 58 + row * 22))[:3] for row in range(4)]
        selected = (4, 57, 94)
        return dict(visible=image.getpixel((611, 8))[:3] == (34, 34, 34),
                    rows=sum(c in (selected, (34, 34, 34)) for c in colors),
                    selected=[i for i, c in enumerate(colors) if c == selected])


def validate(states):
    for step, state in zip(STEPS, states, strict=True):
        if step == "fresh":
            title = "project "
        elif step in ("oak", "pine", "ash"):
            title = f"zz-{step}.txt "
        elif step in ("pine-again", "again"):
            title = "zz-pine.txt "
        else:
            title = "● zz-ash.txt "
        if state["step"] != step or not state["focus"] or not state["title"].startswith(title):
            raise ValueError(f"Se esperaba {title} en {step}. Se obtuvo {state}")
        if step in LISTS:
            rows, index = LISTS[step]
            if (not state["visible"] or state["rows"] != rows
                    or state["selected"] != ([] if index is None else [index])):
                raise ValueError(f"Se esperaba {LISTS[step]} en {step}. Se obtuvo {state}")
        if step in ("end", "pine-again") and state["clipboard"] != ("xash" if step == "end" else "pine"):
            raise ValueError(state)


def exercise(code, window, pid, out):
    del pid
    if code:
        sleep(4)
    screen = X11(window) if isinstance(window, str) else window
    states = []

    def snap(step):
        sleep(0.5)
        screen.capture(out / f"{step}.png")
        state = dict(step=step, title=screen.title(), focus=screen.focused(), **observe(out, step))
        if step in ("end", "pine-again"):
            state["clipboard"] = screen.clipboard()
        states.append(state)

    def key(*keys):
        xd("key", "--delay", 90, *keys)
        sleep(0.4)

    def click(row):
        xd("mousemove", 921, 58 + 22 * row)
        sleep(0.5)
        xd("click", 1)
        sleep(0.4)
        xd("mousemove", 1100, 300)

    def search(name):
        screen.seed(f"zz-{name}".encode())
        sleep(0.2)
        key("ctrl+v")
        sleep(3 if code else 0.5)

    key("ctrl+p")
    snap("fresh")
    key("Escape")
    for name in ("oak", "pine", "ash"):
        key("ctrl+p")
        search(name)
        key("Return")
        deadline = monotonic() + 8
        while not screen.title().startswith(f"zz-{name}.txt ") and monotonic() < deadline:
            sleep(0.1)
        snap(name)
    key("ctrl+Home", "x")
    for row, start, removed, closed in ((1, "initial", "inactive", "tabs"),
                                        (0, "reopened", "current", "after"),
                                        (0, "last", "empty", "restored")):
        key("ctrl+p")
        snap(start)
        click(row)
        snap(removed)
        key("Escape")
        snap(closed)
    key("Escape")
    key("ctrl+Home", "shift+End", "ctrl+c")
    snap("end")
    key("ctrl+p")
    snap("still-empty")
    search("pine")
    snap("filter")
    key("Return")
    key("ctrl+Home", "shift+End", "ctrl+c")
    snap("pine-again")
    key("ctrl+p")
    snap("again")
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")
