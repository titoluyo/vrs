"""Alternar las zonas del título por AT-SPI en el escritorio privado de Orca."""

import json
from time import monotonic, sleep

from atspi_geometry import CONTENT, PREFIX
from atspi_keyboard import descendants, invoke

NAMES = ("Barra lateral principal", "Panel", "Barra lateral secundaria")
ORDER = (0, 1, 2, 2, 1, 0)


def check(steps):
    if len(steps) != 7 or steps != steps[::-1]:
        return False
    flags = [False, False, True]
    if steps[0]["checked"] != flags:
        return False
    for previous, current, index in zip(steps[:-1], steps[1:], ORDER, strict=True):
        flags[index] = not flags[index]
        if current["checked"] != flags:
            return False
        width, height = previous["size"]
        w, h = current["size"]
        if min(w, h, width, height) <= 0:
            return False
        if index == 1:
            if w != width or h == height or (h < height) != flags[index]:
                return False
        elif h != height or w == width or (w < width) != flags[index]:
            return False
    return True


def exercise(root, atspi):
    buttons = {}
    editor = None
    for item in descendants(root):
        name = item.get_name()
        if name == PREFIX + "0":
            editor = item
        if name in NAMES and item.get_role() == atspi.Role.CHECK_BOX:
            buttons[name] = item
    if editor is None or set(buttons) != set(NAMES):
        raise ValueError("Faltan los controles del título o el editor")

    def snapshot():
        rect = atspi.Component.get_extents(editor.get_component_iface(), atspi.CoordType.WINDOW)
        if not editor.get_state_set().contains(atspi.StateType.FOCUSED):
            raise ValueError("El editor perdió el foco")
        if atspi.Text.get_text(editor.get_text_iface(), 0, -1) != CONTENT:
            raise ValueError("Cambió el texto del editor")
        states = [buttons[name].get_state_set().contains(atspi.StateType.CHECKED) for name in NAMES]
        return dict(checked=states, size=[rect.width, rect.height])

    steps = [snapshot()]
    for index in ORDER:
        invoke(buttons[NAMES[index]], atspi, "Toggle")
        deadline = monotonic() + 4
        while True:
            sleep(0.1)
            step = snapshot()
            if step["checked"] != steps[-1]["checked"] and step["size"] != steps[-1]["size"]:
                break
            if monotonic() >= deadline:
                raise ValueError("No cambiaron la marca y el tamaño al alternar " + NAMES[index])
        steps.append(step)
    return steps


if __name__ == "__main__":
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    records = exercise(Atspi.get_desktop(0), Atspi)
    print(json.dumps(records, indent=2))
    if not check(records):
        raise SystemExit("La visibilidad y el espacio del editor no coinciden")
