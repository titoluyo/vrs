"""Resumir la latencia de index-bench a partir de JSON individual o series JSONL."""

import argparse
from collections import defaultdict
import json
from math import ceil
from pathlib import Path
from statistics import median
import sys


def phases(run):
    if (run["mode"] != "latency" or run["keys"] != 40 or len(run["samples"]) != 40
            or run["paints"] < 40 or run["width"] not in (128, 65536)
            or not 0 <= run["open_ms"] < run["complete_ms"]):
        raise ValueError("Se requiere una ejecución completa de index-bench en modo latency")
    for i, sample in enumerate(run["samples"]):
        size = 10 * 1024 * 1024 + i % 2
        if not 0 < sample["indexed"] <= size or (sample["indexed"] == size) != (i >= 20):
            raise ValueError(f"Fase de indexación incorrecta en la tecla {i + 1}")
        parts = tuple(sample[k] for k in ("key_ns", "wait_ns", "paint_ns"))
        if any(type(v) is not int or v < 0 for v in parts) or sum(parts) == 0:
            raise ValueError(f"Duración inválida en la tecla {i + 1}")
        yield "durante" if i < 20 else "después", parts


def thread_time(sample, elapsed):
    values = [sample.get(k) for k in ("thread_ns", "voluntary", "involuntary")]
    if any(type(v) is not int or v < 0 for v in values) or values[0] > elapsed:
        raise ValueError("Se requiere la medición de CPU del hilo de Qt en Linux")
    return tuple(values)


def summary(runs, *, thread=False):
    groups = defaultdict(list)
    for run in runs:
        key = (run["qpa"], run["qt"], run["width"], run.get("build", "local"))
        for i, (phase, times) in enumerate(phases(run)):
            parts = thread_time(run["samples"][i], sum(times)) if thread else times
            groups[(*key, phase)].append((sum(times), parts))
    if not groups:
        raise ValueError("Faltan las muestras de index-bench")
    for key, samples in groups.items():
        total, parts = zip(*sorted(samples))
        rank = ceil(len(total) * 0.95) - 1
        if thread:
            cpu, voluntary, involuntary = zip(*parts)
            times = median(cpu), sorted(cpu)[rank], median(total), total[rank]
            extra = sum(v > 0 for v in voluntary), sum(v > 0 for v in involuntary)
        else:
            times = [median(part) for part in zip(*parts)] + [median(total), total[rank]]
            extra = ()
        yield (*key, len(total), *(round(x / 1e6, 3) for x in times), *extra)


def read(stream):
    for i, line in enumerate(stream):
        value = json.loads(line)
        if i == 0 and set(value) == {"before", "after"}:
            continue
        yield value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--thread", action="store_true", help="CPU y cambios de contexto del hilo en Linux")
    args = parser.parse_args()
    columns = ("CPU_p50_ms CPU_p95_ms Total_p50_ms Total_p95_ms Con_cesión Con_desalojo"
               if args.thread else "Tecla_ms Espera_ms Pintura_ms Total_p50_ms Total_p95_ms")
    print("Perfil Qt Bytes Versión Fase N", columns)
    streams = (p.read_text(encoding="utf8").splitlines() for p in args.files) if args.files else [sys.stdin]
    runs = (run for stream in streams for run in read(stream))
    for row in summary(runs, thread=args.thread):
        print(*row)
