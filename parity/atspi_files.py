"""Verifica el texto preparado por Orca y la selección de Ctrl+P en el Xvfb de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
from time import sleep

from atspi_keyboard import descendants, press
from orca_log import plain


FIRST = "1 of 2, a/nota.txt"
SECOND = "2 of 2, b/nota.txt"
EMPTY = "No matching files"
ANNOUNCEMENTS = [FIRST, SECOND, EMPTY, FIRST, SECOND]
HINT = "Open to the Side (Ctrl+Return)"


def observe(log):
    log = plain(log)
    output = re.findall(r"SPEECH OUTPUT: '([^']*)'", log)
    return {
        "messages": [line for line in output if "/nota.txt" in line or EMPTY in line],
        "announcements": log.count("Dequeued object:announcement for [text: 'Search files by name']"),
        # Orca 48 terminaba la línea leída con un punto.
        "content": "dos" in output or "dos." in output,
    }


def check(record, *, button=False):
    if record["rows"] != [
        ["nota", "a/nota.txt", HINT], ["nota", "b/nota.txt", HINT],
        ["notaz", "", HINT], ["nota", "a/nota.txt", HINT], ["nota", "b/nota.txt", HINT],
    ]:
        return False
    if button:
        first = "Open a/nota.txt to the Side"
        second = "Open b/nota.txt to the Side"
        if record.get("buttons") != [[first], [second], [], [first], [second]]:
            return False
        if record.get("action") != "Press":
            return False
    if record["editor"] != ["Editor de texto nota.txt, grupo 3", "dos"]:
        return False
    if record["after_cancel"] != record["editor"]:
        return False
    return record["speech"] == dict(
        messages=ANNOUNCEMENTS, announcements=len(ANNOUNCEMENTS), content=True,
    )


def side_buttons(items, atspi):
    return [item for item in items if item.get_role() == atspi.Role.BUTTON
            and item.get_state_set().contains(atspi.StateType.SHOWING)
            and item.get_name().startswith("Open ") and item.get_name().endswith(" to the Side")]


def press_side(atspi):
    button, = side_buttons(descendants(atspi.get_desktop(0)), atspi)
    if button.get_name() != "Open b/nota.txt to the Side":
        raise ValueError("El botón accesible apunta a otro archivo")
    return press(button, atspi)


def snapshot(atspi, editor=False, buttons=None):
    items = list(descendants(atspi.get_desktop(0)))
    texts = [item for item in items if item.get_role() == atspi.Role.TEXT
             and item.get_state_set().contains(atspi.StateType.FOCUSED)]
    field, = texts
    text = atspi.Text.get_text(field.get_text_iface(), 0, -1)
    if editor:
        return [field.get_name(), text]
    if field.get_name() != "Search files by name":
        raise ValueError("El filtro perdió el foco")
    if buttons is not None:
        buttons.append([node.get_name() for node in side_buttons(items, atspi)])
    selected = [item.get_name() for item in items if item.get_role() == atspi.Role.LIST_ITEM
                and item.get_parent().get_name() == "Resultados"
                and item.get_state_set().contains(atspi.StateType.SELECTED)]
    if len(selected) > 1:
        raise ValueError("Selección múltiple en el selector")
    return [text, selected[0] if selected else "", field.get_description()]


def sample(*, button=False):
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    def key(*keys):
        subprocess.run(["xdotool", "key", "--delay", "40", *keys], check=True)

    key("ctrl+p")
    # Al escribir, Orca cancela el anuncio inicial que aún esté en curso.
    sleep(1.25 if os.getenv("VRS_VOICE") == "1" else 0.5)
    rows = []
    buttons = [] if button else None
    extra = {}
    for keys in (("n", "o", "t", "a"), ("Down",), ("z",), ("BackSpace",), ("Down",)):
        key(*keys)
        sleep(1)
        rows.append(snapshot(Atspi, buttons=buttons))
    if button:
        extra = dict(buttons=buttons, action=press_side(Atspi))
    else:
        key("ctrl+Return")
    sleep(1.5)
    editor = snapshot(Atspi, editor=True)
    # Cerrar antes del anuncio pendiente y comprobar que el editor recupera el foco.
    key("ctrl+p", "Escape")
    sleep(1)
    restored = snapshot(Atspi, editor=True)
    speech = observe((Path.home() / "orca.log").read_text("utf8"))
    return dict(rows=rows, editor=editor, after_cancel=restored, speech=speech, **extra)


if __name__ == "__main__":
    use_button = os.getenv("VRS_FILES") == "button"
    data = sample(button=use_button)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    if not check(data, button=use_button):
        raise SystemExit("Los anuncios o la selección no coinciden con el proyecto de prueba")
