"""Activación de pestañas con AT-SPI en la sesión privada de orca_wayland.sh."""

import json
from time import monotonic, sleep

from atspi_keyboard import descendants, press
from atspi_probe import check as check_views, views


def tab_label(name, group=0):
    # Validar la identidad completa antes de comparar la etiqueta visible
    # con las trazas de archivos, cierres y activación de pestañas.
    prefix = "Editor de texto "
    suffix = f", grupo {group}"
    if not name or not name.startswith(prefix) or not name.endswith(suffix):
        raise ValueError(f"Pestaña sin identidad de editor del grupo {group}: {name!r}")
    label = name[len(prefix):-len(suffix)]
    if not label:
        raise ValueError("Falta el nombre de archivo")
    return label


def check(record):
    return (
        record["before"] == ["reader.txt", "Untitled-1"]
        and record["after"] == ["reader.txt", "reader.txt"]
        and record["focused_tabs"] == [0, 0]
        and record["close_buttons"] == [3, 3]
        and record["action"] == "Press"
        and check_views(record["editors"])
    )


def inspect(root, atspi):
    selected = []
    focus = buttons = 0
    activate = None
    for bar in descendants(root):
        if bar.get_role() != atspi.Role.PAGE_TAB_LIST or bar.get_name() != "Pestañas del grupo":
            continue
        current = []
        items = list(descendants(bar))
        pages = [item for item in items if item.get_role() == atspi.Role.PAGE_TAB]
        buttons += sum((item.get_name() or "").startswith("Cerrar ") for item in items)
        # El primer grupo contiene dos pestañas, la copia de la derecha solo una.
        group = 0 if len(pages) == 2 else 3
        for item in pages:
            label = tab_label(item.get_name(), group)
            state = item.get_state_set()
            focus += int(state.contains(atspi.StateType.FOCUSED))
            if state.contains(atspi.StateType.SELECTED):
                current.append(label)
            elif group == 0 and label == "reader.txt":
                activate = item
        if len(current) != 1:
            raise ValueError("Se requiere una pestaña seleccionada por grupo")
        selected.extend(current)
    return sorted(selected, key=str.lower), focus, buttons, activate


def exercise(root, atspi):
    before, focus, buttons, activate = inspect(root, atspi)
    if before != ["reader.txt", "Untitled-1"] or activate is None:
        raise ValueError("Faltan los dos grupos de la prueba")
    action = press(activate, atspi)
    deadline = monotonic() + 5
    while True:
        sleep(0.1)
        editors = list(views(root, atspi))
        if check_views(editors):
            break
        if monotonic() >= deadline:
            raise ValueError("La acción no restauró el documento, el foco y los dos cursores")
    after, next_focus, next_buttons, _ = inspect(root, atspi)
    return dict(before=before, after=after, action=action, editors=editors,
                focused_tabs=[focus, next_focus], close_buttons=[buttons, next_buttons])


if __name__ == "__main__":
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    result = exercise(Atspi.get_desktop(0), Atspi)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not check(result):
        raise SystemExit("Foco, acciones o selección de pestañas incorrectos")
