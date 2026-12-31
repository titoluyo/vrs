"""Cerrar divisiones del documento activo en la sesión privada de orca.sh."""

import json
from pathlib import Path
import re

from atspi_burst import focused
from atspi_cache import summarize
from atspi_cycle import prepare_tabs, send
from orca_log import plain


def focus_order(log):
    pattern = (r"Dequeued object:state-changed:focused for "
               r"\[text: 'Editor de texto nota\.txt(?: b)?, grupo (\d+)'\] in vrs-qt .*?\(1, 0,")
    return [int(group) for group in re.findall(pattern, plain(log))]


def check(result):
    original = "Editor de texto nota.txt b, grupo 0"
    cases = []
    for group, text in enumerate(("yxdos", "zyxdos", "wzyxdos"), start=4):
        other = f"Editor de texto nota.txt, grupo {group}"
        cases.append(dict(other=[other, text], after=[original, text], lost=0))
    return (result["initial"] == [original, "xdos"] and result["saved"] == ["uno", "dos"]
            and result["focus"][-7:] == [0, 4, 0, 5, 0, 6, 0]
            and result["cases"] == cases and not result["missing"])


def sample():
    prepare_tabs(("a", "b"))
    initial = focused()
    qt = Path.home() / "qt.log"
    cases = []
    for letter in "yzw":
        send("key", "--delay", "80", "ctrl+backslash", "ctrl+Home", letter)
        other = focused()
        start = qt.stat().st_size
        send("key", "ctrl+w")
        after = focused()
        with qt.open("rb") as stream:
            stream.seek(start)
            lost = stream.read().count(b"Could not find accessible on path:")
        cases.append(dict(other=other, after=after, lost=lost))
    with qt.open(encoding="utf8") as stream:
        missing = summarize(stream)
    saved = [(Path.home() / "project" / folder / "nota.txt").read_text("utf8")
             for folder in ("a", "b")]
    focus = focus_order((Path.home() / "orca.log").read_text("utf8"))
    return dict(initial=initial, cases=cases, saved=saved, missing=missing, focus=focus)


if __name__ == "__main__":
    result = sample()
    print(json.dumps(result, indent=2))
    if not check(result):
        raise SystemExit("Falló el cierre de divisiones con Orca")
