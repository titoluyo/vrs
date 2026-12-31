"""Identidad de los cierres de Ctrl+Tab en la sesión privada de orca.sh."""

import json
from pathlib import Path
import subprocess
from time import sleep

from atspi_close import close_buttons
from atspi_cycle import selection
from atspi_files import snapshot
from atspi_keyboard import press


def check(record):
    return (
        record["buttons"] == ["Cerrar a/nota.txt", "Cerrar b/nota.txt", "Cerrar a/nota.txt"]
        and record["selection"] == [1, 0, 1]
        and not record["reused"]
        and record["action"] == "Press"
        and record["tabs"] == ["Cerrar nota.txt"]
        and record["editor"] == ["Editor de texto nota.txt, grupo 0", "xdos"]
        and record["saved"] == ["uno", "dos"]
    )


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, GLib

    def send(*keys):
        subprocess.run(["xdotool", *keys], check=True, timeout=5)

    for folder in ("a", "b"):
        send("key", "--delay", "80", "ctrl+p", folder, "slash", "n")
        sleep(1)
        send("key", "Return")
        sleep(1)
    send("key", "ctrl+Home", "x")
    sleep(1)
    Atspi.init()
    loop = GLib.MainLoop()
    names = []
    controls = []
    selected = []

    def receive(event, data):
        if event.any_data in ("Cerrar a/nota.txt", "Cerrar b/nota.txt"):
            names.append(event.any_data)
            controls.append(event.source)

    # El botón aparece sobre el viewport y no es una fila del árbol de la lista.
    change = "object:property-change:accessible-name"
    listener = Atspi.EventListener.new(receive, None)
    listener.register(change)
    send("keydown", "Control_L")
    try:
        for key in ("Tab", "Down", "Up"):
            send("key", key)
            GLib.timeout_add(1000, loop.quit)
            loop.run()
            _, index = selection(Atspi)
            selected.append(index)
        first, second, third = controls
        action = press(third, Atspi)
        sleep(1)
    finally:
        send("keyup", "Control_L")
        listener.deregister(change)
    send("key", "Escape")
    sleep(1)
    tabs = sorted(close_buttons(Atspi))
    editor = snapshot(Atspi, editor=True)
    project = Path.home() / "project"
    saved = [(project / folder / "nota.txt").read_text("utf8") for folder in ("a", "b")]
    return dict(buttons=names, selection=selected, reused=first == second or second == third,
                action=action, tabs=tabs, editor=editor, saved=saved)


if __name__ == "__main__":
    result = sample()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not check(result):
        raise SystemExit("Cambió la identidad de un cierre de Ctrl+Tab o la edición pendiente")
