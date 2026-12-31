"""P06. Alternar el orden, copiar el primer comando y vaciar el filtro."""

import json
from time import sleep

from fixture import files
from record_shortcut import open_table
from x11 import xd


TITLE = "File: Save"
SAVE_AS = "@command:workbench.action.files.saveAs"


def validate(states, *, code):
    query, first, reset, clean, back = states
    for state in states:
        if not state["focus"] or not state["title"].startswith("alpha.txt "):
            raise ValueError("La consulta perdió el documento o el foco")
    if query["clipboard"] != TITLE or clean["clipboard"] != SAVE_AS:
        raise ValueError("No se seleccionó o limpió la consulta al cambiar de orden")
    binding = json.loads(first["clipboard"])
    if (not isinstance(binding, dict) or binding.get("command") != "workbench.action.files.save"
            or binding.get("key") != "ctrl+s"):
        raise ValueError("File: Save debe ser la primera acción al ordenar por precedencia")
    cleared = json.loads(reset["clipboard"])
    expected = ("workbench.action.exitZenMode", "escape escape") if code else (
        "workbench.action.togglePanel", "ctrl+j")
    if not isinstance(cleared, dict) or (cleared.get("command"), cleared.get("key")) != expected:
        raise ValueError("El borrado debe conservar el foco de la tabla y permitir copiar otra fila")
    if back["clipboard"] != "inicio":
        raise ValueError("No se recuperó el texto original")


def exercise(code, window, pid, out):
    del pid
    screen = open_table(code, window)
    result = []

    def paste(text):
        screen.seed(text.encode())
        sleep(0.25)
        xd("key", "ctrl+v")
        sleep(2 if code else 1)

    def copy():
        screen.seed(b"pendiente")
        sleep(0.25)
        xd("key", "--delay", 100, "ctrl+c")
        sleep(0.45)
        result.append(dict(title=screen.title(), focus=screen.focused(), clipboard=screen.clipboard()))

    def click(x, y):
        xd("mousemove", x, y, "click", 1, "mousemove", 1100, 600)
        sleep(1.4 if code else 0.75)

    paste(TITLE)
    screen.capture(out / "title.png")
    click(1090, 154)
    screen.capture(out / "priority.png")
    copy()
    click(306, 222)
    copy()
    click(1115, 154)
    screen.capture(out / "clear.png")
    copy()
    xd("key", "--delay", 160, "ctrl+f", "End")
    paste(SAVE_AS)
    xd("key", "alt+p")
    sleep(0.75)
    screen.capture(out / "again.png")
    copy()
    xd("key", "Escape")
    sleep(1)
    xd("key", "ctrl+a")
    sleep(0.6)
    copy()
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
