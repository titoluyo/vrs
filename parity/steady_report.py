"""Verificar y resumir la serie de steady-bench sin ejecutar Qt."""

import argparse
from collections import defaultdict
import hashlib
import json
from math import ceil, isfinite
from pathlib import Path
import re
from statistics import median

from extraction import CASES
from process_metrics import document

PLATFORMS = {"Linux": ("xcb", "wayland"), "Darwin": ("cocoa",), "Windows": ("windows",)}


def schedule():
    for n in range(3):
        for i, (width, kib) in enumerate(CASES[n:] + CASES[:n]):
            for aurora in (False, True) if i % 2 == 0 else (True, False):
                yield n + 1, width, kib, aurora


def positive(value):
    return type(value) in (int, float) and isfinite(value) and value > 0


def check_resources(row, scope):
    tree_keys = {"rss_kib", "rss_samples", "max_gap_ms", "cpu_pct"}
    if scope == "process":
        usage = row.get("process")
        if (tree_keys.intersection(row) or not isinstance(usage, dict)
                or any(type(usage.get(k)) is not int for k in ("cpu_us", "elapsed_ns", "peak_kib"))
                or usage["cpu_us"] < 0 or usage["elapsed_ns"] < 950_000_000 or usage["peak_kib"] <= 0):
            raise ValueError("Contadores de proceso inválidos")
    elif (scope != "tree" or "process" in row or not tree_keys.issubset(row)
          or type(row["rss_kib"]) is not int or row["rss_kib"] <= 0
          or type(row["rss_samples"]) is not int or row["rss_samples"] < 2
          or not positive(row["max_gap_ms"]) or type(row["cpu_pct"]) not in (int, float)
          or not isfinite(row["cpu_pct"]) or row["cpu_pct"] < 0):
        raise ValueError("Medición del árbol de procesos inválida")


def check(data):
    info, rows = data["metadata"], data["rows"]
    if len(rows) != 36:
        raise ValueError("Se requieren tres rondas completas")
    check_series(info, rows, schedule())
    for row in rows:
        if len(row["samples"]) != (42 if row["kib"] * 1024 // row["line_bytes"] > 40 else 22):
            raise ValueError("Faltan repintados de edición o desplazamiento")


def check_metadata(info):
    scope = info.get("scope", "tree")
    if scope == "process" and "psutil" in info:
        raise ValueError("Los contadores del proceso no usan psutil")
    if info["qpa"] not in PLATFORMS.get(info["system"], ()):
        raise ValueError("La plataforma Qt no corresponde al sistema")
    if not info["aurora"] or any(not re.fullmatch("[a-f0-9]{64}", value) for value in (
        info["binary"], info["probe"], info["metrics"], *info["aurora"].values()
    )):
        raise ValueError("Faltan huellas del ejecutable, las sondas o Aurora")
    return scope


class PlatformMismatch(ValueError):
    """Datos comparables solo si la plataforma y la geometría permanecen constantes."""


def check_platform(first, row, qpa):
    for field in ("qpa", "arch", "qt", "scale", "width", "height"):
        expected = qpa if field == "qpa" else first[field]
        if row[field] != expected:
            raise PlatformMismatch(f"Cambió {field} de {expected} a {row[field]}")


def check_series(info, rows, sequence):
    """Validaciones comunes a las series ordinarias y a las de avance continuo."""
    scope = check_metadata(info)
    if not rows or not rows[0]["qt"].startswith("6.") or not rows[0]["arch"]:
        raise ValueError("Falta la versión de Qt 6 o la arquitectura")
    sequence = list(sequence)
    documents = {(w, k) for _, w, k, _ in sequence}
    hashes = {(w, k): hashlib.sha256(document(w, k)).hexdigest() for w, k in documents}
    for row, (n, width, kib, aurora) in zip(rows, sequence, strict=True):
        if (any(type(row[key]) is not int for key in ("round", "line_bytes", "kib"))
                or (row["round"], row["line_bytes"], row["kib"]) != (n, width, kib)
                or row["aurora"] is not aurora or row["document"] != hashes[width, kib]):
            raise ValueError("Orden, tema o documento inesperado")
        check_platform(rows[0], row, info["qpa"])
        check_resources(row, scope)
        if (not all(positive(row[k]) for k in ("first_ms", "scale"))
                or any(type(row[k]) is not int or row[k] <= 0 for k in ("width", "height"))):
            raise ValueError("Tiempo de apertura o geometría inválidos")
        check_samples(row["samples"], kib * 1024)


def check_samples(samples, size):
    for i, sample in enumerate(samples):
        indexed = sample["indexed"]
        limit = size + (i % 2 if i < 22 else 0)
        if type(indexed) is not int or not 0 < indexed <= limit or (i >= 2 and indexed != limit):
            raise ValueError("Fase de indexación incorrecta")
        parts = [sample[k] for k in ("key_ns", "wait_ns", "paint_ns")]
        if any(type(t) is not int or t < 0 for t in parts) or not sum(parts):
            raise ValueError("Duración de repintado inválida")


def latency(samples):
    if not samples:
        return "—", "—"
    times = sorted(sum(s[k] for k in ("key_ns", "wait_ns", "paint_ns")) / 1e6 for s in samples)
    return round(median(times), 3), round(times[ceil(0.95 * len(times)) - 1], 3)


def report(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["kib"], row["line_bytes"], row["aurora"]].append(row)
    isolated = "process" in rows[0]
    columns = "CPU_proceso_% RSS_proceso_MiB" if isolated else "CPU_árbol_% RSS_árbol_MiB intervalo_max_ms"
    yield ("KiB bytes tema primera_ms tecla50_ms tecla95_ms página50_ms página95_ms "
           + columns)
    for (kib, width, aurora), group in sorted(groups.items()):
        editing = [s for row in group for s in row["samples"][2:22]]
        pages = [s for row in group for s in row["samples"][22:]]
        if isolated:
            usage = [r["process"] for r in group]
            resources = (round(median(100_000 * u["cpu_us"] / u["elapsed_ns"] for u in usage), 3),
                         round(median(u["peak_kib"] for u in usage) / 1024, 2))
        else:
            resources = (median(r["cpu_pct"] for r in group),
                         round(median(r["rss_kib"] for r in group) / 1024, 2),
                         max(r["max_gap_ms"] for r in group))
        values = (kib, width, "Aurora" if aurora else "base", median(r["first_ms"] for r in group),
                  *latency(editing), *latency(pages), *resources)
        yield " ".join(map(str, values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    data = json.loads(parser.parse_args().data.read_bytes())
    check(data)
    print(*report(data["rows"]), sep="\n")
