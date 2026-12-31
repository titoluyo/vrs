"""P06. Accionar la captura por AT-SPI y consultar la secuencia desde otro proceso."""

import json
import subprocess
from time import monotonic, sleep

from atspi_keyboard import descendants, keyboard


def toggle(root, atspi, label, active):
    buttons = [item for item in descendants(root) if item.get_name() == label
               and item.get_state_set().contains(atspi.StateType.SHOWING)]
    if len(buttons) != 1:
        raise ValueError(f"Se esperaba un control visible para {label}, hay {len(buttons)}")
    button = buttons[0]
    actions = button.get_action_iface()
    for i in range(atspi.Action.get_n_actions(actions)):
        name = atspi.Action.get_action_name(actions, i)
        if name in ("Toggle", "Press") and atspi.Action.do_action(actions, i):
            deadline = monotonic() + 3
            while monotonic() < deadline:
                button.clear_cache()
                if button.get_state_set().contains(atspi.StateType.CHECKED) == active:
                    return {"action": name, "checked": active}
                sleep(0.1)
    raise ValueError(f"No se pudo cambiar el estado de {label}")


if __name__ == "__main__":
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    root = Atspi.get_desktop(0)
    start = toggle(root, Atspi, "Record Keys", True)
    subprocess.run(["xdotool", "key", "--delay", "130", "ctrl+k", "ctrl+s"], check=True)
    sleep(0.5)
    expected = {
        "filter": '"ctrl+k ctrl+s"',
        "cells": ["Preferences: Open Keyboard Shortcuts", "Ctrl+K Ctrl+S", "editorTextFocus", "System"],
    }
    table = keyboard(root, Atspi)
    if table != expected:
        raise SystemExit(f"Falló la consulta por teclas. Se obtuvo {table}")
    stop = toggle(root, Atspi, "Record Keys", False)
    if keyboard(root, Atspi) != expected:
        raise SystemExit("La consulta se perdió al detener la captura")
    print(json.dumps(dict(start=start, table=table, stop=stop), indent=2))
