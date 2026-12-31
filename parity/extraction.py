"""Comparación emparejada de dos ejecutables egui con la sonda de fase 6."""

import argparse
import json
from math import ceil
from pathlib import Path
from statistics import median
import subprocess
import sys

CASES = [(w, k) for w in (128, 65536) for k in (100, 1024, 10240)]
ROUNDS = 4


def schedule():
    for number in range(1, ROUNDS + 1):
        for width, kib in CASES:
            order = ("before", "after") if number % 2 else ("after", "before")
            for label in order:
                yield number, label, width, kib


def collect(root, binaries=None):
    for number, label, width, kib in schedule():
        out = root / f"{number}-{label}-{width}-{kib}"
        if binaries:
            subprocess.run(
                [
                    sys.executable, Path(__file__).with_name("perf.py"),
                    "vrs", binaries[label], out, "--only", str(kib), str(width),
                ],
                check=True,
            )
        row = json.loads((out / f"{width}-{kib}" / "perf.json").read_text())
        if (row["width"], row["kib"]) != (width, kib) or len(row["samples_ms"]) != 20:
            raise ValueError(out)
        yield dict(round=number, build=label, **row)


def metrics(rows):
    samples = sorted(ms for row in rows for ms in row["samples_ms"])
    return (
        median(row["edit_ms"] for row in rows),
        median(samples),
        samples[ceil(len(samples) * 0.95) - 1],
        median(row["rss_kib"] for row in rows),
    )


def report(data):
    if [(r["round"], r["build"], r["width"], r["kib"]) for r in data] != list(schedule()):
        raise ValueError("Serie incompleta o en otro orden")
    for width, kib in CASES:
        pair = [
            metrics([r for r in data if (r["width"], r["kib"], r["build"]) == (width, kib, build)])
            for build in ("before", "after")
        ]
        cells = [f"{a:.1f} / {b:.1f}" for a, b in zip(*pair, strict=True)]
        yield f"| {kib} | {width} | " + " | ".join(cells).replace(".", ",") + " |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("--run", nargs=3, type=Path, metavar=("BEFORE", "AFTER", "OUTPUT"))
    args = parser.parse_args()
    if args.run:
        before, after, root = args.run
        root.mkdir(parents=True)
        rows = list(collect(root, {"before": before, "after": after}))
        with args.samples.open("x", encoding="utf8") as stream:
            json.dump(rows, stream, indent=2)
            stream.write("\n")
    else:
        rows = json.loads(args.samples.read_text("utf8"))
    print(*report(rows), sep="\n")
