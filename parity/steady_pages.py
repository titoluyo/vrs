"""Alternar el control y el candidato al paginar documentos de 10 MiB."""

import argparse
import json
from pathlib import Path
import platform

from steady import measure, metadata
from steady_report import PLATFORMS, check_resources, check_samples, latency, report


def trials(*, with_control=True):
    for repeat in range(2):
        for width, aurora in ((128, False), (65536, False), (128, True)):
            for variant in ("control", "candidate", "candidate", "control"):
                if with_control or variant == "candidate":
                    yield repeat, width, aurora, variant


def page_positions(row):
    step, positions = row.get("page_rows"), row.get("first_rows")
    if type(step) is not int or step <= 0 or not isinstance(positions, list):
        raise ValueError("Falta la geometría de las páginas")
    lines = row["kib"] * 1024 // row["line_bytes"]
    count = min(20, lines // step - 1)
    if count < 1 or len(positions) != count or len(row["samples"]) != 22 + count:
        raise ValueError("Serie de avance incompleta")
    previous = 0
    for i, first in enumerate(positions, 1):
        cursor = i * step
        if type(first) is not int or not previous < first <= cursor < first + step:
            raise ValueError("El avance dejó de mostrar filas nuevas o perdió el cursor")
        previous = first
    return step, positions


def compare(binaries, qpa, *, forward=False):
    def identify():
        return {key: metadata(value, qpa, isolated=True) for key, value in binaries.items()}

    info = identify()
    rows = []
    positions = {}
    for repeat, width, aurora, variant in trials(with_control="control" in binaries):
        row = measure(binaries[variant], qpa, width, 10240, aurora, isolated=True, forward=forward)
        check_resources(row, "process")
        row.update(line_bytes=width, kib=10240, round=repeat + 1, variant=variant)
        check_samples(row["samples"], row["kib"] * 1024)
        if forward:
            observed = page_positions(row)
            if positions.setdefault(width, observed) != observed:
                raise ValueError("Cambió el recorrido de las páginas")
        if (not forward and len(row["samples"]) != 42) or rows and any(
            row[k] != rows[0][k] for k in ("arch", "qt", "scale", "width", "height")
        ):
            raise ValueError("Serie incompleta o cambio de plataforma o geometría")
        rows.append(row)
        print(repeat + 1, width, aurora, variant, latency(row["samples"][22:]), flush=True)
    if identify() != info:
        raise ValueError("El entorno cambió durante la serie")
    return dict(metadata=info, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path, nargs="?", help="Control opcional para la comparación por pares")
    parser.add_argument("candidate", type=Path)
    parser.add_argument("qpa", choices=PLATFORMS[platform.system()])
    parser.add_argument("output", type=Path)
    parser.add_argument("--forward", action="store_true", help="Avanzar por páginas nuevas sin retroceder")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Indica un archivo nuevo")
    binaries = {"candidate": args.candidate.resolve(strict=True)}
    if args.control:
        binaries["control"] = args.control.resolve(strict=True)
    result = compare(binaries, args.qpa, forward=args.forward)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream)
        stream.write("\n")
    for name in binaries:
        print(name)
        print(*report([r for r in result["rows"] if r["variant"] == name]), sep="\n")
