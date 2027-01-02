"""Comprobar trazas del piloto de Qt y mostrar la peor tecla de cada arranque."""

import argparse
import json
from math import isfinite
from pathlib import Path
from statistics import median


def check(row):
    keys = row["samples_ms"]
    trace = row["trace"]
    if len(keys) != 20 or len(trace) != 21:
        raise ValueError("Faltan teclas o el avance de página")
    for duration, sample in zip([*keys, row["page_ms"]], trace, strict=True):
        if type(duration) not in (int, float) or not isfinite(duration) or duration <= 0:
            raise ValueError("Duración inválida")
        for field in ("thread_ns", "queued_ns", "max_gap_ns", "polls"):
            value = sample[field]
            if type(value) is not int or value < 0:
                raise ValueError("Contador inválido")
        if not sample["polls"] or not sample["max_gap_ns"]:
            raise ValueError("Falta observación de la pantalla")


def report(data):
    rows = data["rows"]
    order = [(n, profile) for n in range(1, 4) for profile in ("new", "reuse")]
    if [(row["round"], row["profile"]) for row in rows] != order:
        raise ValueError("Parejas de perfiles incompletas o en otro orden")
    yield "ronda perfil p50_ms p95_ms máximo_ms tecla CPU_ms cola_ms intervalo_ms lecturas"
    for row in rows:
        check(row)
        keys = row["samples_ms"]
        position = keys.index(max(keys))
        peak = row["trace"][position]
        times = [round(peak[k] / 1e6, 3) for k in ("thread_ns", "queued_ns", "max_gap_ns")]
        yield " ".join(map(str, (row["round"], row["profile"], round(median(keys), 3),
                                 sorted(keys)[-2], max(keys), position + 1, *times, peak["polls"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    try:
        print(*report(json.loads(args.data.read_bytes())), sep="\n")
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.error(f"Serie inválida · {error}")
