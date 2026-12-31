"""Comprueba la consulta activa y el contenido accesible de una única fila."""

import json
from time import monotonic, sleep


def descendants(node):
    yield node
    for i in range(node.get_child_count()):
        child = node.get_child_at_index(i)
        if child:
            yield from descendants(child)


def invoke(button, atspi, requested):
    # Qt 6.8.2 devuelve un error de D-Bus para GetLocalizedName en este botón.
    actions = button.get_action_iface()
    for i in range(atspi.Action.get_n_actions(actions)):
        name = atspi.Action.get_action_name(actions, i)
        if name == requested and atspi.Action.do_action(actions, i):
            return name
    raise ValueError(f"No se pudo ejecutar {requested} mediante AT-SPI")


def press(button, atspi):
    return invoke(button, atspi, "Press")


def keyboard(root, atspi):
    result = {}
    for app in descendants(root):
        if app.get_role() != atspi.Role.APPLICATION or app.get_name() != "vrs-qt":
            continue
        for item in descendants(app):
            if (
                item.get_name() == "Keyboard Shortcuts"
                and item.get_state_set().contains(atspi.StateType.FOCUSED)
            ):
                result["filter"] = atspi.Text.get_text(item.get_text_iface(), 0, -1)
            if item.get_name() == "Métodos abreviados de teclado":
                result["cells"] = [
                    cell.get_name()
                    for cell in descendants(item)
                    if cell.get_role() == atspi.Role.TABLE_CELL
                ]
        return result
    return result


if __name__ == "__main__":
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    expected = {
        "filter": "@command:workbench.action.files.save",
        "cells": ["File: Save", "Ctrl+S", "editorTextFocus", "System"],
    }
    deadline = monotonic() + 5
    while True:
        data = keyboard(Atspi.get_desktop(0), Atspi)
        if data == expected:
            print(json.dumps(data, indent=2, ensure_ascii=False))
            break
        if monotonic() >= deadline:
            raise SystemExit("El filtro o las celdas de atajos no son accesibles")
        sleep(0.1)
