"""Linux. Alternar dos compilaciones release de access-bench y measure."""

import argparse
import csv
from math import ceil
from statistics import median
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def execute(binary, *args):
    return subprocess.check_output([binary, *args], timeout=120, text=True).strip()


def core(binary, path, width):
    pattern = "café 東京 👩🏽‍💻 🇪🇸 مرحبا ".encode()
    repeats, pad = divmod(width - 2, len(pattern))
    line = pattern * repeats + b"x" * pad + b"\r\n"
    path.write_bytes(line * (10 * 1024 * 1024 // width))
    fields = ("openUs", "firstUs", "p50Us", "p95Us", "peakKiB", "advanceUs")
    values = map(int, execute(binary, path, "advance").split(","))
    return dict(width=width, **dict(zip(fields, values, strict=True)))


def queries_for(binaries, *args):
    data = execute(binaries["access-bench"], "-platform", "offscreen", *args)
    queries = [json.loads(line) for line in data.splitlines()]
    if len(queries) != 6 or any(
        r["indexed"] >= r["bytes"] or len(r[k]) != 32
        for r in queries for k in ("countNs", "selectionNs", "rangeNs", "imeNs")
    ):
        raise ValueError("Medición incompleta o documento ya indexado")
    return queries


def measure(binaries, sample):
    queries = queries_for(binaries)
    edits = [core(binaries["measure"], sample, width) for width in (128, 65536)]
    return dict(queries=queries, edits=edits)


def summarize(out):
    records = {
        variant: [
            json.loads((out / f"{n}-{variant}.json").read_text())["queries"]
            for n in range(1, 5)
        ]
        for variant in ("before", "after")
    }
    with (out / "queries.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["bytes", "line", "source", "before_p50_us", "before_p95_us",
                         "after_p50_us", "after_p95_us"])
        for i, row in enumerate(records["before"][0]):
            for key in ("firstCountNs", "countNs", "rangeNs", "selectionNs", "imeNs"):
                fields = [row["bytes"], "larga" if row["wide"] else "corta", key]
                for runs in records.values():
                    times = []
                    for run in runs:
                        value = run[i][key]
                        times.extend([value] if isinstance(value, int) else value)
                    times.sort()
                    p95 = times[ceil(0.95 * len(times)) - 1]
                    fields.extend([median(times) / 1000, p95 / 1000])
                writer.writerow(fields)


def check_first_count(binaries, out):
    # Repetir la primera lectura en un proceso nuevo para cada versión y ronda.
    samples = []
    for n in range(1, 21):
        order = list(binaries) if n % 2 else list(reversed(binaries))
        for variant in order:
            for row in queries_for(binaries[variant]):
                samples.append(dict(variant=variant, run=n, bytes=row["bytes"],
                                    wide=row["wide"], firstCountNs=row["firstCountNs"]))
    (out / "first.json").write_text(json.dumps(samples, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--extra", action="store_true", help="Añadir doce rondas del núcleo")
    mode.add_argument("--first", action="store_true", help="Repetir veinte veces el primer recuento")
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    binaries = {
        variant: {name: (folder / name).resolve(strict=True) for name in ("measure", "access-bench")}
        for variant, folder in (("before", args.before), ("after", args.after))
    }
    hashes = {
        variant: {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in paths.items()}
        for variant, paths in binaries.items()
    }
    (out / "binaries.json").write_text(json.dumps(hashes, indent=2) + "\n")
    if args.first:
        check_first_count(binaries, out)
        return
    with TemporaryDirectory() as folder:
        sample = Path(folder) / "document.txt"
        for n in range(1, 5):
            order = list(binaries) if n % 2 else list(reversed(binaries))
            for variant in order:
                print(n, variant, flush=True)
                data = measure(binaries[variant], sample)
                (out / f"{n}-{variant}.json").write_text(json.dumps(data) + "\n")
        summarize(out)
        if args.extra:
            rows = []
            for n in range(1, 13):
                order = list(binaries) if n % 2 else list(reversed(binaries))
                for variant in order:
                    for width in (128, 65536):
                        result = core(binaries[variant]["measure"], sample, width)
                        rows.append(dict(variant=variant, run=n, **result))
            (out / "extra.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
