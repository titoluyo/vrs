"""Auditar las dos aperturas de Ctrl+P en una sesión terminada de VRS_FILES=close."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from atspi_cache import summarize
from atspi_close import check as check_close


def inspect(folder):
    trace = (folder / "files.json").read_bytes()
    if not check_close(json.loads(trace)):
        raise ValueError("La prueba de cierre no conservó la identidad, el foco o el texto")
    qt = (folder / "qt.log").read_text("utf8")
    reader = (folder / "orca.log").read_text("utf8")
    return dict(
        trace=sha256(trace).hexdigest(),
        missing=summarize(qt.splitlines()),
        invalid_text=qt.count("Received text event for invalid interface"),
        defunct=reader.count("Dequeued object:state-changed:selected for [DEAD]"),
        messages=re.findall(r"SPEECH OUTPUT: '(\d+ of \d+, [ab]/nota\.txt)'", reader),
    )


def check(record):
    return (
        record["messages"] == ["1 of 1, a/nota.txt", "1 of 1, b/nota.txt"]
        and not record["missing"] and not record["invalid_text"] and not record["defunct"]
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Uso: python3 parity/quick_pending.py directorio-de-la-sesión")
    result = inspect(Path(sys.argv[1]))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not check(result):
        raise SystemExit("Anuncios incorrectos o referencias caducadas en Ctrl+P")
