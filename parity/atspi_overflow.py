"""Consultar 15 grupos simultáneos, casi todos fuera de la vista, en la sesión privada de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
from time import sleep

from atspi_cache import summarize
from atspi_cycle import prepare_tabs, send
from atspi_group import focus_order
from atspi_keyboard import descendants


COUNT = 15
NAME = re.compile(r"Editor de texto nota\.txt, grupo (\d+)")


def overlap(first, second):
    x, y = max(first[0], second[0]), max(first[1], second[1])
    right = min(first[0] + first[2], second[0] + second[2])
    bottom = min(first[1] + first[3], second[1] + second[3])
    return [x, y, max(0, right - x), max(0, bottom - y)]


def box(item, atspi):
    rect = item.get_component_iface().get_extents(atspi.CoordType.WINDOW)
    return [rect.x, rect.y, rect.width, rect.height]


def groups(atspi):
    rows = []
    for item in descendants(atspi.get_desktop(0)):
        match = item.get_role() == atspi.Role.TEXT and NAME.fullmatch(item.get_name() or "")
        if not match:
            continue
        states = item.get_state_set()
        full = visible = box(item, atspi)
        parent = item.get_parent()
        while parent and parent.get_role() != atspi.Role.APPLICATION:
            visible = overlap(visible, box(parent, atspi))
            parent = parent.get_parent()
        rows.append(dict(
            group=int(match[1]), text=atspi.Text.get_text(item.get_text_iface(), 0, -1),
            focused=states.contains(atspi.StateType.FOCUSED),
            showing=states.contains(atspi.StateType.SHOWING),
            width=full[2], visible=visible[2] if visible[3] else 0,
        ))
    return rows


def check_view(rows, focused, count, text):
    """El grupo enfocado se ve completo y SHOWING coincide con lo que se ve."""
    return (len(rows) == count and len({row["group"] for row in rows}) == count
            and [i for i, row in enumerate(rows) if row["focused"]] == [focused]
            and rows[focused]["visible"] == rows[focused]["width"] > 0
            and all(row["text"] == text for row in rows)
            and all(row["showing"] == (row["visible"] > 0) for row in rows))


def check(result):
    views, last = result["views"], COUNT - 1
    ids = [row["group"] for row in views["last"]]
    return (check_view(views["last"], last, COUNT, "xuno")
            and any(not row["visible"] for row in views["last"])
            and check_view(views["first"], 0, COUNT, "xuno")
            and check_view(views["second"], 1, COUNT, "xuno")
            and check_view(views["edited"], 1, COUNT, "zxuno")
            and check_view(views["closed"], 0, 1, "zxuno")
            # Dividir recorre los grupos. Ctrl+1, Ctrl+2 y los cierres los repiten.
            and result["focus"] == ids * 2 + ids[:1]
            and result["saved"] == "zxuno" and not result["missing"])


def observe():
    # Un observador por consulta evita reutilizar la caché de la anterior.
    sleep(1)
    return json.loads(subprocess.check_output(
        ["/usr/bin/python3", __file__, "--groups"], timeout=20))


def sample(close_ms=250):
    prepare_tabs(("a",))
    for _ in range(1, COUNT):
        send("key", "ctrl+backslash")
        sleep(0.25)
    views = dict(last=observe())
    send("key", "ctrl+1")
    views["first"] = observe()
    send("key", "ctrl+2")
    views["second"] = observe()
    send("key", "--delay", "80", "ctrl+Home", "z", "ctrl+s")
    views["edited"] = observe()
    for _ in range(1, COUNT):
        send("key", "ctrl+w")
        sleep(close_ms / 1000)
    views["closed"] = observe()
    home = Path.home()
    with (home / "qt.log").open(encoding="utf8") as stream:
        missing = summarize(stream)
    return dict(views=views, missing=missing, close_ms=close_ms,
                saved=(home / "project/a/nota.txt").read_text("utf8"),
                focus=focus_order((home / "orca.log").read_text("utf8")))


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--groups"]:
        import gi

        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi

        print(json.dumps(groups(Atspi)))
    else:
        data = sample(1500 if os.environ.get("VRS_FILES") == "overflow-paced" else 250)
        print(json.dumps(data, indent=1))
        if not check(data):
            raise SystemExit(
                f"Falló la prueba de grupos con cierres cada {data['close_ms']} ms. "
                f"Cambios de foco {len(data['focus'])}/{2 * COUNT + 1}, "
                f"consultas perdidas {sum(data['missing'].values())}. Revisar files.json."
            )
