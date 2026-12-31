"""Comprueba dos vistas de reader.txt en la sesión AT-SPI de prueba."""

import argparse
import json
from time import monotonic, sleep


def views(root, atspi):
    name = root.get_name()
    if root.get_role() == atspi.Role.TEXT and name and name.startswith("Editor de texto reader.txt, grupo "):
        text = root.get_text_iface()
        count = atspi.Text.get_n_selections(text)
        selected = atspi.Text.get_selection(text, 0) if count else None
        yield {
            "name": name,
            "focused": root.get_state_set().contains(atspi.StateType.FOCUSED),
            "editable": root.get_state_set().contains(atspi.StateType.EDITABLE),
            "caret": atspi.Text.get_caret_offset(text),
            "selected": atspi.Text.get_text(text, selected.start_offset, selected.end_offset)
            if selected else "",
            "text": atspi.Text.get_text(text, 0, -1),
        }
        return
    for i in range(root.get_child_count()):
        child = root.get_child_at_index(i)
        if child:
            yield from views(child, atspi)


def check(results, closed=None):
    left = "Editor de texto reader.txt, grupo 0"
    right = "Editor de texto reader.txt, grupo 3"
    expected = {left: (True, 3, "one"), right: (False, 8, "")}
    if closed == 1:
        expected = {right: (True, 8, "")}
    elif closed == 2:
        del expected[right]
    if len(results) != len(expected):
        return False
    if not all(item["editable"] and item["text"] == "one two\nhola café\ntres\n"
               for item in results):
        return False
    states = {r["name"]: (r["focused"], r["caret"], r["selected"]) for r in results}
    return states == expected


if __name__ == "__main__":
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--closed", type=int, choices=(1, 2))
    args = parser.parse_args()
    deadline = monotonic() + 5
    while True:
        rows = list(views(Atspi.get_desktop(0), Atspi))
        if check(rows, args.closed):
            print(json.dumps(rows, indent=2, ensure_ascii=False))
            break
        if monotonic() >= deadline:
            raise SystemExit("Las vistas no coinciden con el proyecto sintético")
        sleep(0.1)
