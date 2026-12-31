"""P06. Maximizar los atajos y comprobar el filtro y la vuelta al editor."""

import json
from time import sleep

from PIL import Image

from fixture import files
from record_shortcut import open_table
from x11 import xd


QUERY = "@command:workbench.action.files.save"
NORMAL = [156, 139, 1141, 169]
LARGE = [36, 80, 1261, 110]
NARROW = [36, 80, 801, 110]


def outline(path):
    # El contorno azul indica el foco. Usar los lados, lejos del texto y del puntero.
    with Image.open(path) as image:
        frame = image.convert("RGB")
        pixels = frame.load()
        spans = []
        for y in range(65, 175):
            xs = [x for x in range(frame.width) if pixels[x, y] == (0, 120, 212)]
            if len(xs) > frame.width // 2:
                spans.append((xs[0], xs[-1], y))
        if len(spans) != 2:
            return None
        left, right, top = spans[0]
        mid = (top + spans[1][2]) // 2
        edges = [x for x in range(frame.width) if pixels[x, mid] == (0, 120, 212)]
        if len(edges) < 2 or edges[0] > left or edges[-1] < right:
            return None
        return [edges[0], top, edges[-1] + 1, spans[1][2] + 1]


def validate(states):
    expected = [
        ("open", NORMAL), ("expand", LARGE), ("restore", NORMAL), ("double", LARGE),
        ("reopen", LARGE), ("narrow", NARROW), ("back", None),
    ]
    for state, (step, rect) in zip(states, expected, strict=True):
        if (state["step"] != step or state["rect"] != rect or not state["focus"]
                or not state["title"].startswith("alpha.txt ")):
            raise ValueError(f"Tamaño, documento o foco incorrecto en {step}")
    if states[3]["copy"] != QUERY or states[-1]["copy"] != "inicio":
        raise ValueError("La consulta o el documento han cambiado")


def exercise(code, window, pid, out):
    del pid
    screen = open_table(code, window)
    states = []

    def snapshot(step, copy=False):
        sleep(0.9)
        shot = out / f"{step}.png"
        screen.capture(shot)
        item = dict(step=step, rect=outline(shot), focus=screen.focused(), title=screen.title())
        if copy:
            screen.seed(b"pendiente")
            sleep(0.2)
            xd("key", "--delay", 100, "ctrl+a", "ctrl+c")
            sleep(0.4)
            item["copy"] = screen.clipboard()
        states.append(item)

    screen.seed(QUERY.encode())
    sleep(0.2)
    xd("key", "ctrl+v")
    snapshot("open")
    for step, x, y, count in [
        ("expand", 1106, 111, 1), ("restore", 1226, 52, 1), ("double", 490, 111, 2)
    ]:
        xd("mousemove", x, y, "click", "--repeat", count, "--delay", 110, 1, "mousemove", 1250, 775)
        snapshot(step, step == "double")
    xd("key", "--delay", 180, "Escape", "ctrl+k", "ctrl+s")
    snapshot("reopen")
    screen.resize(820, 600)
    snapshot("narrow")
    xd("key", "Escape")
    snapshot("back", True)
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")
