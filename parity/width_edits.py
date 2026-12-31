"""Medir la edición y el salto al final de una línea Unicode ya medida."""

import argparse
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import median
import subprocess

from fixture import digest
from varied import order, session, varied


def summarize(rounds):
    if [(r["round"], r["build"]) for r in rounds] != list(order()):
        raise ValueError("Se necesitan cuatro pares alternados")
    samples = {"before": [], "after": []}
    widths = set()
    for group in rounds:
        build = group["build"]
        if len(group["samples"]) != 12:
            raise ValueError("Faltan ediciones")
        for row in group["samples"]:
            edit, end, undo_end, immediate, final, restored, full = row
            if any(type(x) is not int or x <= 0 for x in row) or final <= full:
                raise ValueError("Duración o rango incorrecto")
            widths.add((final, full))
            stable = immediate == final and restored == full
            if build == "after" and not stable:
                raise ValueError("El rango cambió al pulsar Fin")
            samples[build].append((edit, end, edit + end, undo_end, stable))
    if len(widths) != 1:
        raise ValueError("Las dos versiones deben producir la misma geometría")
    result = {}
    for build, rows in samples.items():
        *timings, stable = zip(*rows)
        result[build] = {"stable": sum(stable)}
        for label, series in zip(("edit", "end", "edit_end", "end_after_undo"), timings):
            p95 = sorted(series)[ceil(0.95 * len(series)) - 1]
            result[build][label] = [round(ns / 1e6, 3) for ns in (median(series), p95)]
    return result


def measure(control, candidate, output, wayland):
    binaries = {"before": control, "after": candidate}
    data = varied()
    rounds = []
    for n, build in order():
        exe = binaries[build].resolve()
        with session(exe, wayland) as (path, _, env, _):
            path.write_bytes(data)
            values = subprocess.check_output([exe, path], env=env, timeout=60)
            if path.read_bytes() != data:
                raise RuntimeError("La sonda modificó el archivo")
            rounds.append(dict(round=n, build=build, samples=json.loads(values)))
    result = dict(
        platform="wayland" if wayland else "x11",
        binaries={name: digest(exe) for name, exe in binaries.items()},
        document=hashlib.sha256(data).hexdigest(),
        rounds=rounds,
    )
    print(json.dumps(summarize(rounds), indent=2))
    with output.open("x", encoding="utf8") as stream:
        json.dump(result, stream)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    args = parser.parse_args()
    measure(args.control, args.candidate, args.output, args.wayland)
