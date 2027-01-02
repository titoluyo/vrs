"""Alternar el control y el candidato al paginar documentos de 10 MiB."""

import argparse
import json
from pathlib import Path
import platform

from forward_report import page_positions, report as forward_summary, trials
from steady import measure, metadata
from steady_report import PLATFORMS, check_resources, check_samples, latency, report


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
    pages = list(forward_summary(result)) if args.forward else []
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream)
        stream.write("\n")
    for name in binaries:
        print(name)
        print(*report([r for r in result["rows"] if r["variant"] == name]), sep="\n")
    if pages:
        print(*pages, sep="\n")
