"""Alternar vistas de igual nombre en el Xvfb privado de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

from atspi_cache import summarize
from atspi_cycle import prepare_tabs, send
from atspi_files import snapshot
from orca_log import plain


DELAYS = (100, 30, 10)
TEXT = dict(a="uno", b="dos", c="tres", d="cuatro", e="cinco", f="seis", g="siete", h="ocho")


def folders(count):
    if not 2 <= count <= len(TEXT):
        raise ValueError("Se requieren entre dos y ocho pestañas")
    return list(TEXT)[:count]


def fixture(count):
    for name in folders(count)[2:]:
        directory = Path.home() / "project" / name
        directory.mkdir()
        (directory / "nota.txt").write_text(TEXT[name], "utf8")


def selection_order(log):
    pattern = (r"Queueing object:state-changed:selected for "
               r"\[page tab: 'Editor de texto nota\.txt ([a-h]), grupo 0'\]")
    return "".join(re.findall(pattern, plain(log)))


def check(result, count=2):
    names = folders(count)
    switches = 16 // count * count
    first = ["Editor de texto nota.txt a, grupo 0", "uno"]
    last = [f"Editor de texto nota.txt {names[-1]}, grupo 0", "x" + TEXT[names[-1]]]
    expected = "".join(names[1:]) + "".join(names) * (len(DELAYS) * switches // count)
    return (result["initial"] == last and result["saved"] == [TEXT[name] for name in names]
            and not result["missing"] and not result["defunct"]
            and result["order"] == expected
            and result["cases"] == [
                dict(delay_ms=delay, switches=switches, first=first, last=last, created=0)
                for delay in DELAYS
            ])


def focused():
    # Separar la caché del observador de la de Orca, que permanece activo durante la ráfaga.
    sleep(1)
    return json.loads(subprocess.check_output([sys.executable, __file__, "--focus"], timeout=10))


def sample(count):
    names = folders(count)
    switches = 16 // count * count
    prepare_tabs(names)
    initial = focused()
    qt = Path.home() / "qt.log"
    orca = Path.home() / "orca.log"
    start = orca.stat().st_size
    cases = []
    for delay in DELAYS:
        offset = qt.stat().st_size
        send("key", "--delay", str(delay), "ctrl+Page_Down")
        first = focused()
        send("key", "--delay", str(delay), *(["ctrl+Page_Down"] * (switches - 1)))
        last = focused()
        with qt.open("rb") as stream:
            stream.seek(offset)
            created = sum(b"cache: insert" in line and b"role=EditableText" in line
                          and b"QAbstractScrollArea" in line for line in stream)
        cases.append(dict(delay_ms=delay, switches=switches, first=first, last=last, created=created))
    with orca.open("rb") as stream:
        stream.seek(start)
        defunct = stream.read().count(b"Dequeued object:state-changed:selected for [DEAD]")
    with qt.open(encoding="utf8") as stream:
        missing = summarize(stream)
    saved = [(Path.home() / "project" / folder / "nota.txt").read_text("utf8") for folder in names]
    return dict(initial=initial, cases=cases, saved=saved, missing=missing, defunct=defunct,
                order=selection_order(orca.read_text("utf8")))


if __name__ == "__main__":
    count = int(os.environ.get("VRS_BURST_TABS", "2"))
    if sys.argv[1:] == ["--fixture"]:
        fixture(count)
    elif sys.argv[1:] == ["--focus"]:
        import gi
        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi

        print(json.dumps(snapshot(Atspi, editor=True)))
    else:
        result = sample(count)
        print(json.dumps(result, indent=2))
        if not check(result, count):
            raise SystemExit("Falló el cambio consecutivo de pestañas con Orca")
