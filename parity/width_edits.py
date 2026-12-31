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


def document(indented, *, table=False):
    data = varied()
    if table:
        data = data.replace(b" ", b"\t")
    return b"\t" + data[1:] if indented or table else data


def summarize(rounds, *, indented=False):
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
            # La x antes del primer tabulador cabe en la misma parada.
            if any(type(x) is not int or x <= 0 for x in row):
                raise ValueError("Duración o rango incorrecto")
            expected = final == full if indented else final > full
            if not expected:
                raise ValueError("La inserción no respetó el ancho esperado")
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


def measure(control, candidate, output, wayland, *, indented=False, table=False):
    binaries = {"before": control, "after": candidate}
    data = document(indented, table=table)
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
    print(json.dumps(summarize(rounds, indented=indented or table), indent=2))
    with output.open("x", encoding="utf8") as stream:
        json.dump(result, stream)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument("--table", action="store_true", help="Separar campos con tabuladores")
    variant.add_argument("--indented", action="store_true", help="Comenzar la primera fila con un tabulador")
    args = parser.parse_args()
    measure(args.control, args.candidate, args.output, args.wayland, indented=args.indented, table=args.table)
