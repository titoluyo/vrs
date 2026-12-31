"""P04. Activar el engranaje de la paleta mediante AT-SPI en la pantalla de orca.sh."""

import json
from time import monotonic, sleep

from atspi_keyboard import descendants, keyboard, press


def open_shortcut(root, atspi):
    name = "Configure Keybinding for File: Save"
    buttons = [item for item in descendants(root)
               if item.get_role() == atspi.Role.BUTTON and item.get_name() == name
               and item.get_state_set().contains(atspi.StateType.SHOWING)]
    if len(buttons) != 1:
        raise ValueError(f"Se esperaba un botón visible para File: Save, hay {len(buttons)}")
    return {"button": name, "action": press(buttons[0], atspi)}


if __name__ == "__main__":
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    root = Atspi.get_desktop(0)
    result = open_shortcut(root, Atspi)
    deadline = monotonic() + 5
    while monotonic() < deadline:
        table = keyboard(root, Atspi)
        if table.get("cells") == ["File: Save", "Ctrl+S", "editorTextFocus", "System"]:
            print(json.dumps({**result, **table}, indent=2))
            break
        sleep(0.1)
    else:
        raise SystemExit("No se recibió la fila accesible de File: Save")
