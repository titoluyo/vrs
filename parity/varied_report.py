"""Resumir las series emparejadas de líneas largas en X11 y Wayland."""

import argparse
import json
from math import isfinite
from pathlib import Path
from statistics import mean

from transition_report import compare, display_profile, format_number, metrics
from varied import order


def check(data):
    expected = [(n, build, case) for n, build in order() for case in ("varied", "repeat")]
    rows = data["rows"]
    if [(r["round"], r["build"], r["case"]) for r in rows] != expected:
        raise ValueError("Faltan muestras o cambió el orden de la serie")
    for row in rows:
        times = [row["rss_kib"], row["edit_ms"], row["page_ms"], *row["samples_ms"]]
        if (len(row["samples_ms"]) != 20 or any(not isfinite(v) or v <= 0 for v in times)
                or not isfinite(row["cpu_pct"]) or row["cpu_pct"] < 0):
            raise ValueError("Medición de edición inválida")
    for name in ("before", "after"):
        observations = data["idle"][name]
        peaks = [entry["rss_kib"] for entry in observations]
        if (len(observations) != 35 or peaks != sorted(peaks)
                or any(not isfinite(v) or v <= 0 for v in peaks)
                or any(not isfinite(s["cpu_pct"]) or s["cpu_pct"] < 0 for s in observations)):
            raise ValueError("Medición sin entrada inválida")


def pair(values):
    return " / ".join(map(format_number, values))


def report(x11, wayland):
    if display_profile(x11["metadata"]) != "Xvfb" or "Wayland" not in display_profile(wayland["metadata"]):
        raise ValueError("Se requieren X11 y Wayland en ese orden")
    if (x11["control"] == x11["qt"] or any(x11[k] != wayland[k] for k in ("control", "qt"))
            or any(x11["metadata"][k] != wayland["metadata"][k] for k in ("probe", "transition"))
            or x11["metadata"].get("metrics") != wayland["metadata"].get("metrics")):
        raise ValueError("Los perfiles deben comparar los mismos dos binarios y sondas")
    profiles = [("X11", x11), ("Sway", wayland)]
    for _, data in profiles:
        check(data)
    yield "# Líneas de 65 536 bytes en documentos de 10 MiB"
    yield ""
    yield "Control / candidato. Tiempos en ms, CPU en porcentaje de un núcleo y RSS en MiB."
    yield "La última columna indica si las cuatro rondas superan el máximo del control."
    yield "Ver [método y límites](README.md)."
    yield ""
    yield "| Perfil | Texto | Primera edición | p50 | p95 | AvPág | CPU | Pico RSS | Sobre el máximo |"
    yield "|---|---|---:|---:|---:|---:|---:|---:|---|"
    for profile, data in profiles:
        for case, name in [("varied", "Variado"), ("repeat", "Repetitivo")]:
            rows = [row for row in data["rows"] if row["case"] == case]
            groups = [[r for r in rows if r["build"] == b] for b in ("before", "after")]
            cells = [pair(col) for col in zip(*map(metrics, groups), strict=True)]
            higher = [key for key, _, _, flag in compare(*groups) if flag]
            yield "| " + " | ".join([profile, name, *cells, ", ".join(higher) or "Ninguna"]) + " |"
    yield ""
    yield "## Archivo variado sin entrada durante 35 segundos"
    yield ""
    yield "| Perfil | Pico RSS | Reducción | CPU media | CPU media de los últimos 5 s |"
    yield "|---|---:|---:|---:|---:|"
    for profile, data in profiles:
        series = [data["idle"][key] for key in ("before", "after")]
        rss = [samples[-1]["rss_kib"] / 1024 for samples in series]
        reduction = format_number(100 * (1 - rss[1] / rss[0]))
        cpu = [pair(mean(s["cpu_pct"] for s in samples[-n:]) for samples in series) for n in (35, 5)]
        yield f"| {profile} | {pair(rss)} | {reduction} % | {cpu[0]} | {cpu[1]} |"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("x11", type=Path)
    parser.add_argument("wayland", type=Path)
    args = parser.parse_args()
    for line in report(json.loads(args.x11.read_bytes()), json.loads(args.wayland.read_bytes())):
        print(line)
