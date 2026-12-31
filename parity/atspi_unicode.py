"""Lee la selección Unicode al cambiar de pestaña en la sesión privada de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

from atspi_keyboard import descendants

SAMPLES = (
    ("edición 東京.txt", "uno e\u0301 🌍\r\ndos", "e\u0301 🌍"),
    ("otro.txt", "a🌍\r\n東京\r\n", "東京"),
)


def reader_events(log):
    # Registrar el nombre preparado para voz y las consultas completas de
    # selección. Orca puede repetir la misma consulta al mover el cursor.
    events = []
    for line in log.splitlines():
        title = re.search(r"SPEECH OUTPUT: '(Editor de texto .*?, grupo [0-9]+) text\.?'", line)
        selected = re.search(r"Selected text of \[text: '(.*?)'\] '(.*?)' \((\d+)-(\d+)\)", line)
        if title:
            events.append([title[1]])
        elif selected and selected[2] in {s[2] for s in SAMPLES}:
            row = [selected[1], selected[2], int(selected[3]), int(selected[4])]
            if not events or row != events[-1]:
                events.append(row)
    return events


def units(text):
    return len(text.encode("utf-16-le")) // 2


def check(record):
    states, events = [], []
    for index in (0, 1, 0):
        file, text, selected = SAMPLES[index]
        name = f"Editor de texto {file}, grupo 0"
        start = units(text[:text.index(selected)])
        end = start + units(selected)
        states.append(dict(name=name, text=text, editable=True, count=units(text),
                           selection=[start, end], caret=end, selected=selected))
        events.extend([[name], [name, selected, start, end]])
    return record == dict(states=states, orca=events)


def snapshot(atspi):
    editor, = (node for node in descendants(atspi.get_desktop(0))
               if node.get_role() == atspi.Role.TEXT
               and node.get_state_set().contains(atspi.StateType.FOCUSED)
               and node.get_name().startswith("Editor de texto "))
    text = editor.get_text_iface()
    selection = atspi.Text.get_selection(text, 0) if atspi.Text.get_n_selections(text) else None
    start, end = (selection.start_offset, selection.end_offset) if selection else (0, 0)
    return dict(name=editor.get_name(), text=atspi.Text.get_text(text, 0, -1),
                editable=editor.get_state_set().contains(atspi.StateType.EDITABLE),
                count=atspi.Text.get_character_count(text), selection=[start, end],
                caret=atspi.Text.get_caret_offset(text),
                selected=atspi.Text.get_text(text, start, end))


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    Atspi.init()
    result = []
    for keys in [
        ["ctrl+Home"] + ["Right"] * 4 + ["shift+Right"] * 3,
        ["ctrl+Page_Up", "ctrl+Home", "Down", "Home", "shift+Right", "shift+Right"],
        ["ctrl+w"],
    ]:
        sleep(0.5)
        subprocess.run(["xdotool", "key", "--delay", "90", *keys], check=True, timeout=5)
        sleep(0.8)
        result.append(snapshot(Atspi))
    return result


if __name__ == "__main__":
    if os.environ.get("VRS_FILES") != "unicode":
        raise SystemExit("Ejecutar mediante VRS_FILES=unicode en parity/orca.sh")
    if sys.argv[1:] == ["--fixture"]:
        for name, text, _ in SAMPLES:
            with (Path.home() / name).open("xb") as stream:
                stream.write(text.encode())
    else:
        states = sample()
        log = (Path.home() / "orca.log").read_text("utf8")
        record = dict(states=states, orca=reader_events(log))
        print(json.dumps(record, indent=2, ensure_ascii=False))
        if not check(record):
            raise SystemExit("Revisar los rangos, los nombres anunciados y el retorno a la selección")
        for name, text, _ in SAMPLES:
            if (Path.home() / name).read_bytes() != text.encode():
                raise SystemExit("El archivo cambió durante el ensayo")
