"""Validar un JSON de steady_pages.py --forward y separar el primer avance de los siguientes."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

from steady_report import check_metadata, check_series, latency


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


def check(data):
    info, rows = data["metadata"], data["rows"]
    if set(info) not in ({"candidate"}, {"candidate", "control"}):
        raise ValueError("Se requiere un candidato y como máximo un control")
    candidate = info["candidate"]
    if candidate.get("scope") != "process":
        raise ValueError("Se requieren contadores del proceso")
    if "control" in info:
        control = info["control"]
        check_metadata(control)
        if control == candidate or control != candidate | {"binary": control["binary"]}:
            raise ValueError("Los ejecutables deben ser distintos y compartir el entorno")
    order = list(trials(with_control="control" in info))
    check_series(candidate, rows, ((n + 1, width, 10240, theme) for n, width, theme, _ in order))
    positions = {}
    for row, (_, width, _, variant) in zip(rows, order, strict=True):
        if row["variant"] != variant:
            raise ValueError("Cambió el orden de los ejecutables")
        path = page_positions(row)
        if positions.setdefault(width, path) != path:
            raise ValueError("Cambió el recorrido de las páginas")


def report(data):
    check(data)
    groups = defaultdict(list)
    for row in data["rows"]:
        groups[row["line_bytes"], row["aurora"], row["variant"]].append(row)
    yield "bytes tema versión primer_avance_ms siguientes_n siguientes_p50_ms siguientes_p95_ms RSS_proceso_MiB"
    for (width, aurora, variant), group in groups.items():
        first = [row["samples"][22] for row in group]
        rest = [sample for row in group for sample in row["samples"][23:]]
        rss = median(row["process"]["peak_kib"] for row in group) / 1024
        yield " ".join(map(str, (width, "Aurora" if aurora else "base", variant,
                                 latency(first)[0], len(rest), *latency(rest), round(rss, 2))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    try:
        print(*report(json.loads(args.data.read_bytes())), sep="\n")
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as error:
        parser.error(f"Serie de avance inválida · {error}")
