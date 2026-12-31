"""Comparar las consultas accesibles en dos versiones de access-bench."""

import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import median

from access_cost import queries_for


def summarize(data, field="lineNs"):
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
            timings = row[field]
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
    parser.add_argument("--adjacent", action="store_true", help="Incluir las dos líneas vecinas")
    parser.add_argument("--characters", action="store_true", help="Incluir los tres límites de carácter")
    parser.add_argument("--words", action="store_true", help="Incluir las tres consultas de palabra")
    parser.add_argument("--paragraphs", action="store_true", help="Incluir las tres consultas de párrafo")
    args = parser.parse_args()
    options = ("--adjacent",) if args.adjacent else ()
    metrics = ("lineNs", "previousNs", "nextNs") if args.adjacent else ("lineNs",)
    if args.characters:
        options += ("--characters",)
        metrics += ("characterNs", "beforeCharNs", "afterCharNs")
    if args.words:
        options += ("--words",)
        metrics += ("wordNs", "beforeWordNs", "afterWordNs")
    if args.paragraphs:
        options += ("--paragraphs",)
        metrics += ("paragraphNs", "beforeParagraphNs", "afterParagraphNs")
    fields = ("bytes", "wide", "units", *metrics)
    binaries = {"before": args.before.resolve(strict=True), "after": args.after.resolve(strict=True)}
    hashes = {name: sha256(path.read_bytes()).hexdigest() for name, path in binaries.items()}
    runs = []
    for n in range(4):
        for name in reversed(binaries) if n % 2 else binaries:
            print(n + 1, name, flush=True)
            rows = queries_for({"access-bench": binaries[name]}, *options)
            runs.append(dict(version=name, rows=[{k: row[k] for k in fields} for row in rows]))
    data = dict(binaries=hashes, runs=runs)
    for field in metrics:
        if options:
            print(field)
        for row in summarize(data, field):
            print(*row)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(data, stream)
        stream.write("\n")


if __name__ == "__main__":
    main()
