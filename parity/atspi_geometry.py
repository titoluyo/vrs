"""Comprueba las coordenadas de ambas vistas en el bus de prueba de Orca."""

import json
from atspi_keyboard import descendants

PREFIX = "Editor de texto reader.txt, grupo "
CONTENT = "one two\nhola café\ntres\n"


def geometry(root, atspi):
    result = {}
    for node in descendants(root):
        name = node.get_name() or ""
        if node.get_role() != atspi.Role.TEXT or not name.startswith(PREFIX):
            continue
        text = node.get_text_iface()
        if atspi.Text.get_text(text, 0, -1) != CONTENT:
            raise ValueError("El texto accesible cambió")
        mode = atspi.CoordType.WINDOW
        cells = []
        for i, char in enumerate(CONTENT):
            if char == "\n":
                continue
            rect = atspi.Text.get_character_extents(text, i, mode)
            x, y, w, h = rect.x, rect.y, rect.width, rect.height
            offsets = [
                atspi.Text.get_offset_at_point(text, a, b, mode)
                for a, b in (
                    (x, y),
                    (x + w - 1, y),
                    (x + w // 2, y + h // 2),
                    (x, y + h - 1),
                    (x + w - 1, y + h - 1),
                )
            ]
            cells.append(dict(offset=i, box=[x, y, w, h], hits=offsets))
        result[name.removeprefix(PREFIX)] = cells
    return result


def check(result):
    if set(result) != {"0", "3"}:
        return False
    positions = [i for i, c in enumerate(CONTENT) if c != "\n"]
    for cells in result.values():
        if [c["offset"] for c in cells] != positions:
            return False
        for cell in cells:
            x, y, w, h = cell["box"]
            if min(x, y) < 0 or min(w, h) <= 0 or cell["hits"] != [cell["offset"]] * 5:
                return False
    right = max(x + w for x, _, w, _ in (c["box"] for c in result["0"]))
    return right <= min(c["box"][0] for c in result["3"])


if __name__ == "__main__":
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    data = geometry(Atspi.get_desktop(0), Atspi)
    print(json.dumps(data, ensure_ascii=False))
    if not check(data):
        raise SystemExit("La geometría AT-SPI no coincide con los caracteres visibles")
