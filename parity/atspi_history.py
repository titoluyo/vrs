"""Acciones de recientes con Orca y AT-SPI en la sesión privada de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
from time import sleep

from atspi_files import HINT, snapshot
from atspi_keyboard import descendants, press
from orca_log import plain


ANNOUNCEMENTS = [
    "1 of 2, b/nota.txt",
    "Removed b/nota.txt from Recently Opened. Choose a file with the arrow keys.",
    "1 of 1, a/nota.txt",
    "Removed a/nota.txt from Recently Opened. No recent files.",
]


def check(record):
    paths = ["b/nota.txt", "", "a/nota.txt", ""]
    return (
        record["rows"] == [["", path, HINT] for path in paths]
        and record["buttons"] == [[f"Remove {path} from Recently Opened"] if path else []
                                  for path in paths]
        and record["actions"] == ["Press", "Press"]
        and record["editor"] == record["restored"] == ["Editor de texto nota.txt b, grupo 0", "xdos"]
        and record["saved"] == ["uno", "dos"]
        and record["missing_paths"] == 0
        and record["messages"] == ANNOUNCEMENTS
        and record["announcements"] == len(ANNOUNCEMENTS)
    )


def remove_buttons(atspi):
    return [item for item in descendants(atspi.get_desktop(0))
            if item.get_role() == atspi.Role.BUTTON
            and item.get_state_set().contains(atspi.StateType.SHOWING)
            and item.get_name().startswith("Remove ")
            and item.get_name().endswith(" from Recently Opened")]


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    voice = os.getenv("VRS_VOICE") == "1"

    def key(*keys):
        subprocess.run(["xdotool", "key", "--delay", "80", *keys], check=True)
        sleep(1.5 if voice else 1)

    for folder in ("a", "b"):
        key("ctrl+p", folder, "slash", "n")
        key("Return")
    key("ctrl+Home", "x")
    editor = snapshot(Atspi, editor=True)
    log = Path.home() / "orca.log"
    start = log.stat().st_size
    qt = Path.home() / "qt.log"
    offset = qt.stat().st_size
    key("ctrl+p")
    rows = []
    buttons = []
    actions = []
    for index in range(4):
        rows.append(snapshot(Atspi))
        visible = remove_buttons(Atspi)
        buttons.append([item.get_name() for item in visible])
        if index in (0, 2):
            button, = visible
            actions.append(press(button, Atspi))
            sleep(2 if voice else 1)
        elif index == 1:
            key("Down")
    with qt.open("rb") as stream:
        stream.seek(offset)
        warnings = stream.read().count(b"Could not find accessible on path")
    key("Escape")
    restored = snapshot(Atspi, editor=True)
    with log.open("rb") as stream:
        stream.seek(start)
        events = plain(stream.read().decode("utf8"))
    spoken = re.findall(r"SPEECH OUTPUT: '([^']*)'", events)
    messages = [line for line in spoken if "/nota.txt" in line or line.startswith("Selection unavailable")]
    count = events.count("Dequeued object:announcement for [text: 'Search files by name']")
    project = Path.home() / "project"
    saved = [(project / folder / "nota.txt").read_text("utf8") for folder in ("a", "b")]
    return dict(missing_paths=warnings, editor=editor, rows=rows, buttons=buttons, actions=actions,
                restored=restored, saved=saved, messages=messages, announcements=count)


if __name__ == "__main__":
    data = sample()
    print(json.dumps(data, ensure_ascii=False, indent=2))
    if not check(data):
        raise SystemExit("No coinciden la retirada, la selección o el contenido de los archivos de prueba")
