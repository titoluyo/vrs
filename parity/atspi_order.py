"""P06. Comprobar el orden de las celdas usando los controles accesibles."""

import json
import subprocess
from time import monotonic, sleep

from atspi_keyboard import descendants, keyboard, press
from atspi_record import toggle


def panel_rows(root, atspi, expected):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        table = keyboard(root, atspi)
        if table.get("filter") == "toggle panel" and table.get("cells", [])[::4] == expected:
            return table
        sleep(0.1)
    raise ValueError(f"No se encontró el orden {expected}. Se obtuvo {table}")


if __name__ == "__main__":
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    root = Atspi.get_desktop(0)
    label = "Sort by Precedence (Highest first)"
    titles = ["View: Toggle Maximized Panel", "View: Toggle Panel Visibility",
              "View: Toggle Secondary Side Bar Visibility"]
    subprocess.run(["xdotool", "type", "--delay", "50", "toggle panel"], check=True)
    sleep(0.4)
    alpha = panel_rows(root, Atspi, titles)
    expand = toggle(root, Atspi, "Maximize Modal Editor", True)
    if panel_rows(root, Atspi, titles) != alpha:
        raise ValueError("El filtro o sus filas cambiaron al maximizar")
    restore = toggle(root, Atspi, "Restore Modal Editor", False)
    if panel_rows(root, Atspi, titles) != alpha:
        raise ValueError("El filtro o sus filas cambiaron al restaurar")
    start = toggle(root, Atspi, label, True)
    priority = panel_rows(root, Atspi, titles[1:] + titles[:1])
    stop = toggle(root, Atspi, label, False)
    if panel_rows(root, Atspi, titles) != alpha:
        raise ValueError("No se recuperaron las filas originales")
    clear, = (item for item in descendants(root) if item.get_name() == "Clear Keybindings Search"
              and item.get_state_set().contains(Atspi.StateType.SHOWING))
    action = press(clear, Atspi)
    sleep(0.4)
    reset = keyboard(root, Atspi)
    if reset.get("filter") != "" or len(reset.get("cells", [])) <= len(alpha["cells"]):
        raise ValueError("No se recuperó el catálogo completo al limpiar el filtro")
    print(json.dumps(dict(alpha=alpha, expand=expand, restore=restore,
                          start=start, priority=priority, stop=stop,
                          clear=action, total=len(reset["cells"]) // 4), indent=2))
