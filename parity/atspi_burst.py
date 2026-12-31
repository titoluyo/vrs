"""Alternar dos vistas de igual nombre en el Xvfb privado de orca.sh."""

import json
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

from atspi_cache import summarize
from atspi_cycle import prepare_pair, send
from atspi_files import snapshot


DELAYS = (100, 30, 10)
COUNT = 16


def selection_order(log):
    pattern = (r"Queueing object:state-changed:selected for "
               r"\[page tab: 'Editor de texto nota\.txt ([ab]), grupo 0'\]")
    return "".join(re.findall(pattern, log))


def check(result):
    first = ["Editor de texto nota.txt a, grupo 0", "uno"]
    second = ["Editor de texto nota.txt b, grupo 0", "xdos"]
    return (result["initial"] == second and result["saved"] == ["uno", "dos"]
            and not result["missing"] and not result["defunct"]
            and result["order"] == "b" + "ab" * (len(DELAYS) * COUNT // 2)
            and result["cases"] == [
                dict(delay_ms=delay, switches=COUNT, first=first, last=second, created=0)
                for delay in DELAYS
            ])


def focused():
    # Separar la caché del observador de la de Orca, que permanece activo durante la ráfaga.
    sleep(1)
    return json.loads(subprocess.check_output([sys.executable, __file__, "--focus"], timeout=10))


def sample():
    prepare_pair()
    initial = focused()
    qt = Path.home() / "qt.log"
    orca = Path.home() / "orca.log"
    start = orca.stat().st_size
    cases = []
    for delay in DELAYS:
        offset = qt.stat().st_size
        send("key", "--delay", str(delay), "ctrl+Page_Down")
        first = focused()
        send("key", "--delay", str(delay), *(["ctrl+Page_Down"] * (COUNT - 1)))
        last = focused()
        with qt.open("rb") as stream:
            stream.seek(offset)
            created = sum(b"cache: insert" in line and b"role=EditableText" in line
                          and b"QAbstractScrollArea" in line for line in stream)
        cases.append(dict(delay_ms=delay, switches=COUNT, first=first, last=last, created=created))
    with orca.open("rb") as stream:
        stream.seek(start)
        defunct = stream.read().count(b"Dequeued object:state-changed:selected for [DEAD]")
    with qt.open(encoding="utf8") as stream:
        missing = summarize(stream)
    saved = [(Path.home() / "project" / folder / "nota.txt").read_text("utf8") for folder in ("a", "b")]
    return dict(initial=initial, cases=cases, saved=saved, missing=missing, defunct=defunct,
                order=selection_order(orca.read_text("utf8")))


if __name__ == "__main__":
    if sys.argv[1:] == ["--focus"]:
        import gi
        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi

        print(json.dumps(snapshot(Atspi, editor=True)))
    else:
        result = sample()
        print(json.dumps(result, indent=2))
        if not check(result):
            raise SystemExit("Falló el cambio consecutivo de pestañas con Orca")
