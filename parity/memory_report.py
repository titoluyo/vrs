"""Medianas del RSS del árbol por proceso y por geometría, en MiB."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median

from memory_trial import ORDER, SIZE
from process_metrics import document


def report(data):
    if data["document"] != sha256(document(128, 100)).hexdigest():
        raise ValueError("No se midió el documento Unicode de control")
    if data["qpa"] not in ("xcb", "cocoa"):
        raise ValueError("Escritorio no reconocido")
    binaries = data["binaries"]
    if (set(binaries) != set(ORDER) or len(set(binaries.values())) != 2
            or not all(re.fullmatch("[a-f0-9]{64}", value) for value in binaries.values())):
        raise ValueError("No se identificaron ambos editores")
    if tuple(r["editor"] for r in data["rows"]) != ORDER:
        raise ValueError("Cambió el orden de los procesos")
    for geometry in ("normal", "compact"):
        for editor in ("egui", "qt"):
            samples = [r[geometry] for r in data["rows"] if r["editor"] == editor]
            values = []
            for sample in samples:
                width, height = sample["size"]
                if (not all(type(n) is int and n > 0 for n in (width, height))
                        or geometry == "compact" and (width, height) != SIZE):
                    raise ValueError("Tamaño incorrecto")
                readings = sample["rss_kib"]
                if (len(readings) != 10 or not all(type(n) is int and n > 0 for n in readings)
                        or type(sample["children"]) is not int or sample["children"] < 0):
                    raise ValueError("Medición de RSS incompleta")
                values.append(median(readings) / 1024)
            yield dict(geometry=geometry, editor=editor, sizes=[s["size"] for s in samples],
                       children=max(s["children"] for s in samples), mib=values, median=median(values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    try:
        rows = list(report(json.loads(args.data.read_bytes())))
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    for row in rows:
        print(row["geometry"], row["editor"], row["sizes"], row["children"],
              [round(n, 2) for n in row["mib"]], round(row["median"], 2))
