"""Valida la serie completa y compara la respuesta al girar la rueda."""

import argparse
import json
from math import ceil, isfinite
from pathlib import Path
from statistics import median

from scroll_wheel import DIRECTIONS, OFFSETS, order
from sway_session import CONFIG


STAGES = ("wheel_ns", "wait_ns", "paint_ns")


def timings(row):
    samples = row["samples_ms"]
    stages = row["stages"]
    for offset, ms, event in zip(OFFSETS, samples, stages, strict=True):
        if event["row"] != offset or event["clipped"] != 0:
            raise ValueError("La fila de Qt difiere del destino de la rueda")
        values = [event[key] for key in STAGES]
        if any(type(x) is not int or x < 0 for x in values):
            raise ValueError("Intervalo de Qt inválido")
        # El reloj externo redondea al centésimo de milisegundo.
        remainder = ms - sum(values) / 1e6
        if remainder < -0.005:
            raise ValueError("Los eventos de Qt superan el intervalo observado")
        yield (*(x / 1e6 for x in values), remainder, ms)


def check(data):
    if data["display"] == "wayland":
        if data["config"] != CONFIG or not data["compositor"]:
            raise ValueError("Configuración Wayland distinta")
    elif data["display"] != "xcb" or "config" in data:
        raise ValueError("Perfil de pantalla desconocido")
    if data["binaries"]["before"] == data["binaries"]["after"]:
        raise ValueError("Se esperaba una comparación de dos ejecutables")
    cases = ("128-100", "128-1024", "128-10240", "65536-10240", "varied")
    expected = [
        (n, case, label)
        for n in range(1, 5)
        for case in cases
        for label in order(n)
    ]
    rows = data["rows"]
    if set(data["documents"]) != set(cases) or [
        (row["round"], row["case"], row["build"]) for row in rows
    ] != expected:
        raise ValueError("Serie incompleta o desordenada")
    frames = {}
    for row in rows:
        samples = row["samples_ms"]
        if len(samples) != len(DIRECTIONS) or not all(
            isfinite(x) and x > 0 for x in [*samples, row["rss_kib"]]
        ):
            raise ValueError("Muestra inválida")
        if data.get("instrumented", False) != ("stages" in row):
            raise ValueError("Serie con instrumentación parcial")
        if "stages" in row:
            list(timings(row))
        if frames.setdefault(row["case"], row["frames"]) != row["frames"]:
            raise ValueError("Las filas medidas no coinciden en todas las repeticiones")
    return cases


def metrics(rows):
    times = sorted(x for row in rows for x in row["samples_ms"])
    return (
        median(times),
        times[ceil(len(times) * 0.95) - 1],
        median(row["rss_kib"] for row in rows) / 1024,
    )


def compare(data):
    for case in check(data):
        builds = [
            [r for r in data["rows"] if r["case"] == case and r["build"] == label]
            for label in ("before", "after")
        ]
        values = [metrics(rows) for rows in builds]
        ranges = [
            list(zip(*(metrics([row]) for row in rows), strict=True)) for rows in builds
        ]
        for i, name in enumerate(("p50_ms", "p95_ms", "rss_mib")):
            before, after = (samples[i] for samples in ranges)
            yield (
                case, name, values[0][i], values[1][i],
                min(before), max(before), min(after), max(after),
            )


def stage_report(data):
    if not data.get("instrumented"):
        raise ValueError("Se necesita una serie de scroll-bench")
    for case in check(data):
        for label in ("before", "after"):
            samples = [
                sample
                for row in data["rows"]
                if row["case"] == case and row["build"] == label
                for sample in timings(row)
            ]
            for name, intervals in zip(
                ("evento", "espera", "pintura", "resto", "total"),
                zip(*samples, strict=True),
                strict=True,
            ):
                values = sorted(intervals)
                yield (case, label, name, median(values),
                       values[ceil(len(values) * 0.95) - 1], max(values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("--stages", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.samples.read_text("utf8"))
    if args.stages:
        print("caso,versión,intervalo,p50_ms,p95_ms,máx_ms")
        for key, label, metric, *values in stage_report(data):
            print(key, label, metric, *(f"{x:.3f}" for x in values), sep=",")
    else:
        print("caso,métrica,antes,después,mín_antes,máx_antes,mín_después,máx_después")
        for key, metric, *values in compare(data):
            print(key, metric, *(f"{x:.3f}" for x in values), sep=",")
