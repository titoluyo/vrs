"""Ctrl+Tab en la sesión de prueba privada de orca.sh con dos rutas homónimas."""

import json
from pathlib import Path
import re
import subprocess
from time import sleep

from atspi_cache import summarize
from atspi_files import snapshot
from atspi_keyboard import descendants


FIRST = "2 of 2, a/nota.txt"
SECOND = "2 of 2, b/nota.txt, unsaved changes"
ANNOUNCEMENTS = [FIRST, SECOND, FIRST]


def check(record):
    first = "Editor de texto nota.txt a, grupo 0"
    second = "Editor de texto nota.txt b, grupo 0"
    return (
        record["initial"] == [second, "xdos"]
        and record["cases"] == [
            dict(tabs=1, cancel=False, rows=["b/nota.txt", "a/nota.txt"],
                 selected=1, editor=[first, "uno"]),
            dict(tabs=9, cancel=False, rows=["a/nota.txt", "b/nota.txt"],
                 selected=1, editor=[second, "xdos"]),
            dict(tabs=7, cancel=True, rows=["b/nota.txt", "a/nota.txt"],
                 selected=1, editor=[second, "xdos"]),
        ]
        and record["saved"] == ["uno", "dos"]
        and record["messages"] == ANNOUNCEMENTS
        and not record["defunct"] and not record["missing"]
    )


def selection(atspi):
    rows = [item for item in descendants(atspi.get_desktop(0))
            if item.get_role() == atspi.Role.LIST_ITEM
            and item.get_parent().get_name() == "Editores recientes"
            and item.get_state_set().contains(atspi.StateType.SHOWING)]
    selected, = [i for i, item in enumerate(rows)
                 if item.get_state_set().contains(atspi.StateType.SELECTED)]
    return [item.get_name() for item in rows], selected


def send(*args):
    subprocess.run(["xdotool", *args], check=True)


def prepare_tabs(folders):
    for folder in folders:
        send("key", "--delay", "80", "ctrl+p", folder, "slash", "n")
        sleep(1)
        send("key", "Return")
        sleep(1)
    send("key", "ctrl+Home", "x")
    sleep(1)


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    prepare_tabs(("a", "b"))
    initial = snapshot(Atspi, editor=True)
    log = Path.home() / "orca.log"
    start = log.stat().st_size
    cases = []
    for count, cancel in ((1, False), (9, False), (7, True)):
        send("keydown", "Control_L")
        try:
            send("key", "--delay", "100", *(["Tab"] * count))
            sleep(1.7)
            rows, index = selection(Atspi)
            if cancel:
                send("key", "Escape")
        finally:
            send("keyup", "Control_L")
        sleep(1.4)
        cases.append(dict(tabs=count, cancel=cancel, rows=rows, selected=index,
                          editor=snapshot(Atspi, editor=True)))
    with log.open("rb") as stream:
        stream.seek(start)
        events = stream.read().decode("utf8")
    spoken = re.findall(r"SPEECH OUTPUT: '([^']*)'", events)
    project = Path.home() / "project"
    saved = [(project / folder / "nota.txt").read_text("utf8") for folder in ("a", "b")]
    with (Path.home() / "qt.log").open(encoding="utf8") as qt:
        missing = summarize(qt)
    return dict(initial=initial, cases=cases, saved=saved,
                messages=[line for line in spoken if "/nota.txt" in line],
                defunct=events.count("Dequeued object:state-changed:selected for [DEAD]"),
                missing=missing)


if __name__ == "__main__":
    result = sample()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not check(result):
        raise SystemExit("No coinciden los anuncios, la selección o los datos del recorrido de Ctrl+Tab")
