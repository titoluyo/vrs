"""Comparar textAtOffset(LineBoundary) en dos versiones de access-bench."""

import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median

from access_cost import queries_for


def summarize(data):
    profiles = None
    times = {}
    for attempt in data["runs"]:
        rows = attempt["rows"]
        inputs = [(row["bytes"], row["wide"], row["units"]) for row in rows]
        if profiles is None:
            profiles = inputs
        if profiles != inputs or len(set(inputs)) != 6:
            raise ValueError("Los documentos de entrada no coinciden")
        for row in rows:
            timings = row["lineNs"]
            if len(timings) != 32 or any(t <= 0 for t in timings):
                raise ValueError("Serie de tiempos incompleta")
            key = (row["bytes"], row["wide"], attempt["version"])
            times.setdefault(key, []).extend(timings)
    if not profiles or len(data["runs"]) != 8:
        raise ValueError("Se requieren cuatro rondas por versión")
    for size, wide, _ in profiles:
        stats = []
        for version in ("before", "after"):
            samples = sorted(times.get((size, wide, version), []))
            if len(samples) != 128:
                raise ValueError("Se requieren 128 consultas por versión y perfil")
            stats.extend([median(samples) / 1000, samples[ceil(0.95 * len(samples)) - 1] / 1000])
        yield size, "larga" if wide else "corta", *stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    binaries = {"before": args.before.resolve(strict=True), "after": args.after.resolve(strict=True)}
    hashes = {name: sha256(path.read_bytes()).hexdigest() for name, path in binaries.items()}
    runs = []
    for n in range(4):
        for name in reversed(binaries) if n % 2 else binaries:
            print(n + 1, name, flush=True)
            rows = queries_for({"access-bench": binaries[name]})
            fields = ("bytes", "wide", "units", "lineNs")
            runs.append(dict(version=name, rows=[{k: row[k] for k in fields} for row in rows]))
    data = dict(binaries=hashes, runs=runs)
    for row in summarize(data):
        print(*row)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(data, stream)
        stream.write("\n")


if __name__ == "__main__":
    main()
