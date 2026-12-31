"""Solicita lectura de texto fuera de pantalla sin mover la selección."""

import json
import sys
from atspi_keyboard import descendants

WIDE = "abc café 東京 " * 500
CONTENT = "one two\n" + WIDE + "\nabcdef" * 200
LAST = len(CONTENT)
EDGE = len("one two\n") + len(WIDE)
RANGES = [(EDGE - 40, EDGE), (LAST - 19, LAST), (0, 3)]


def exercise(root, atspi):
    (editor,) = (
        node
        for node in descendants(root)
        if node.get_role() == atspi.Role.TEXT and node.get_name() == "Editor de texto reader.txt, grupo 0"
    )
    obj = editor.get_text_iface()
    text = atspi.Text
    mode = atspi.CoordType.WINDOW

    def visible(offset):
        rect = text.get_character_extents(obj, offset, mode)
        x, y = rect.x + rect.width // 2, rect.y + rect.height // 2
        return (
            min(rect.width, rect.height) > 0
            and text.get_offset_at_point(obj, x, y, mode) == offset
        )

    if text.get_text(obj, 0, -1) != CONTENT:
        raise ValueError("Archivo accesible inesperado")
    for start, end in RANGES:
        before = visible(start)
        accepted = text.scroll_substring_to(obj, start, end, atspi.ScrollType.ANYWHERE)
        selection = text.get_selection(obj, 0)
        yield dict(
            start=start,
            end=end,
            before=before,
            accepted=accepted,
            first=visible(start),
            last=visible(end - 1),
            selection=[selection.start_offset, selection.end_offset],
            cursor=text.get_caret_offset(obj),
            focused=editor.get_state_set().contains(atspi.StateType.FOCUSED),
        )
    if text.get_text(obj, 0, -1) != CONTENT:
        raise ValueError("Cambió el contenido del editor")


def check(rows):
    return [(r["start"], r["end"]) for r in rows] == RANGES and all(
        not row["before"]
        and row["accepted"]
        and row["first"]
        and row["last"]
        and row["selection"] == [0, 3]
        and row["cursor"] == 3
        and row["focused"]
        for row in rows
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        sys.stdout.buffer.write(CONTENT.encode())
        sys.exit(0)
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    data = list(exercise(Atspi.get_desktop(0), Atspi))
    print(json.dumps(data, indent=2))
    if not check(data):
        raise SystemExit("Desplazamiento o estado accesible incorrecto")
