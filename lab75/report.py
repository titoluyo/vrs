"""Regenerar la tabla y comprobar que no faltan muestras."""

import json
from math import ceil, isfinite, log2
from pathlib import Path
from statistics import median
import sys

# Juicios argumentados en FASE75.md, independientes de los tiempos.
DESIGN = {
    "egui": ("egui", 4, 3, 4),
    "widgets": ("Qt Widgets", 4, 5, 5),
    "quick": ("Qt Quick", 5, 4, 5),
    "gpui": ("GPUI", 5, 5, 3),
    "fast": ("GPUI Fast", 5, 5, 2),
    "slint": ("Slint", 4, 3, 4),
}


def percentile(values, q):
    return sorted(values)[ceil(q * len(values)) - 1]


def summarize(rows):
    sizes = sorted({r["size"] for r in rows})
    if len(sizes) != 2 or {r["app"] for r in rows} != set(DESIGN):
        raise ValueError("Se requieren seis adaptadores y dos archivos")
    stats = {}
    for size in sizes:
        for app in DESIGN:
            group = [r for r in rows if (r["size"], r["app"]) == (size, app)]
            if sorted(r["run"] for r in group) != list(range(6)):
                raise ValueError((app, size, "rondas"))
            for row in group:
                if len(row["insert_ms"]) != 10 or len(row["undo_ms"]) != 10:
                    raise ValueError((app, size, "pares"))
                values = [
                    row["start_ms"],
                    row["idle_mib"],
                    row["end_mib"],
                    *row["insert_ms"],
                    *row["undo_ms"],
                ]
                if not all(isfinite(x) and x > 0 for x in values):
                    raise ValueError((app, size, "métrica"))
            edits = [x for r in group for x in r["insert_ms"]]
            undos = [x for r in group for x in r["undo_ms"]]
            stats[size, app] = [
                median(r["idle_mib"] for r in group),
                median(r["end_mib"] for r in group),
                median(r["start_ms"] for r in group),
                median(edits),
                percentile(edits, 0.95),
                percentile(undos, 0.95),
            ]
    return sizes, stats


def points(value, best):
    return max(1, 5 - log2(value / best))


def render(rows):
    sizes, stats = summarize(rows)
    scores = {app: [0, 0] for app in DESIGN}
    for size in sizes:
        print(f"\n### {size:,} bytes\n")
        print(
            "| Adaptador | RSS inicial MiB | RSS final MiB | Inicio ms | X p50 ms | X p95 ms | Z p95 ms |"
        )
        print("|---|---:|---:|---:|---:|---:|---:|")
        best = [min(column) for column in zip(*(stats[size, app] for app in DESIGN))]
        for app, (name, *_) in DESIGN.items():
            values = stats[size, app]
            print(f"| {name} | " + " | ".join(f"{x:.2f}" for x in values) + " |")
            p = [points(v, b) for v, b in zip(values, best)]
            scores[app][0] += (p[0] + p[1]) / 4
            scores[app][1] += p[2] / 4 + (p[4] + p[5]) / 8

    print("\n### Decisión provisional sobre cinco puntos\n")
    print(
        "| Adaptador | Fidelidad | IDE | Madurez | Memoria | Velocidad | Media | Píxeles distintos P01 |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for app, (name, f, i, m) in DESIGN.items():
        mem, speed = scores[app]
        total = (f + i + m + mem + speed) / 5
        (diff,) = [
            r["difference_pct"]
            for r in rows
            if r["app"] == app and "difference_pct" in r
        ]
        print(
            f"| {name} | {f} | {i} | {m} | {mem:.2f} | {speed:.2f} | {total:.2f} | {diff:.3f} % |"
        )


if __name__ == "__main__":
    render([json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()])
