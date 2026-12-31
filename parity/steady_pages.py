"""Alternar el control y el candidato al paginar documentos de 10 MiB."""

import argparse
import json
from pathlib import Path
import platform

from steady import measure, metadata
from steady_report import PLATFORMS, check_resources, latency


def trials():
    for repeat in range(2):
        for width, aurora in ((128, False), (65536, False), (128, True)):
            for variant in ("control", "candidate", "candidate", "control"):
                yield repeat, width, aurora, variant


def compare(binaries, qpa):
    def identify():
        return {key: metadata(value, qpa, isolated=True) for key, value in binaries.items()}

    info = identify()
    rows = []
    for repeat, width, aurora, variant in trials():
        row = measure(binaries[variant], qpa, width, 10240, aurora, isolated=True)
        check_resources(row, "process")
        if len(row["samples"]) != 42 or rows and any(
            row[k] != rows[0][k] for k in ("arch", "qt", "scale", "width", "height")
        ):
            raise ValueError("Serie incompleta o cambio de plataforma o geometría")
        rows.append(dict(row, line_bytes=width, kib=10240, round=repeat + 1, variant=variant))
        print(repeat + 1, width, aurora, variant, latency(row["samples"][22:]), flush=True)
    if identify() != info:
        raise ValueError("El entorno cambió durante la serie")
    return dict(metadata=info, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("qpa", choices=PLATFORMS[platform.system()])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Indica un archivo nuevo")
    result = compare(dict(control=args.control.resolve(), candidate=args.candidate.resolve()), args.qpa)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream)
        stream.write("\n")
