"""Comparar el RSS antes y después de abrir un documento en el mismo proceso."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from memory_growth import SIZES, schedule
from memory_report import check_host, rss_mib
from process_metrics import document


def report(data):
    check_host(data, allow_sway=True)
    if "query_verified" in data and data["query_verified"] is not True:
        raise ValueError("No se verificó el filtro de Acceso rápido")
    expected = {str(k): sha256(document(128, k)).hexdigest() for k in SIZES}
    if data["documents"] != expected:
        raise ValueError("Los documentos no son los controles Unicode")
    rows = data["rows"]
    if (any(type(r["kib"]) is not int for r in rows)
            or [(r["editor"], r["kib"]) for r in rows] != list(schedule())):
        raise ValueError("Faltan procesos o cambió el orden")
    for kib in SIZES:
        for editor in ("egui", "qt"):
            runs = [r for r in rows if r["editor"] == editor and r["kib"] == kib]
            before = [rss_mib(r["before"], True) for r in runs]
            after = [rss_mib(r["after"], True) for r in runs]
            changes = [end - start for start, end in zip(before, after, strict=True)]
            yield dict(kib=kib, editor=editor, initial=median(before), final=median(after),
                       changes=changes, growth=median(changes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    try:
        rows = list(report(json.loads(args.data.read_bytes())))
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    print("KiB editor inicial final incremento [incrementos por proceso] en MiB")
    for row in rows:
        print(row["kib"], row["editor"], *(round(row[k], 2) for k in ("initial", "final", "growth")),
              [round(value, 2) for value in row["changes"]])
