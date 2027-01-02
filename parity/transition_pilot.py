"""Resumir los seis arranques de un piloto sin admitirlos como matriz de G."""

import argparse
import json
from pathlib import Path

from transition import APPS, CASES
from transition_report import PROFILES, check_rows, compositor_name, format_number, metrics


def read_pilot(directory):
    meta = json.loads((directory / "metadata.json").read_bytes())
    case = tuple(meta["pilot"])
    if case not in CASES or set(meta["binaries"]) != set(APPS):
        raise ValueError("Caso o binarios del piloto incompletos")
    width, kib = case
    expected = [(1, width, kib, "aurora", app, profile) for app in APPS for profile in PROFILES]
    rows = []
    for app in APPS:
        path = directory / f"1-{width}-{kib}-aurora-{app}.json"
        pair = json.loads(path.read_bytes())
        if len(pair) != 2 or any(row["app"] != app for row in pair):
            raise ValueError(f"Se esperaba una pareja de {app}")
        rows.extend(pair)
    check_rows(rows, expected)
    return meta, rows


def report(directory):
    meta, rows = read_pilot(directory)
    width, kib = meta["pilot"]
    screen = compositor_name(meta)
    yield f"### Piloto en {screen} · {kib} KiB · líneas de {width} B · Aurora"
    yield ""
    yield "| Editor | Perfil | Edición | p50 | p95 | Máximo | Tecla n.º | AvPág | CPU % | RSS MiB |"
    yield "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"
    for row in rows:
        edit, p50, p95, page, cpu, rss = metrics([row])
        samples = row["samples_ms"]
        peak = max(samples)
        position = samples.index(peak) + 1
        profile = "nuevo" if row["profile"] == "new" else "reutilizado"
        values = [format_number(v) for v in (edit, p50, p95, peak, page, cpu, rss)]
        values.insert(4, str(position))
        yield f"| {row['app']} | {profile} | " + " | ".join(values) + " |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        print(*report(args.directory), sep="\n")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(f"Piloto inválido · {error}")
