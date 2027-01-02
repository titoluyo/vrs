"""Medianas del RSS del árbol por proceso y por geometría, en MiB."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median

from memory_trial import ORDER, SIZE
from process_metrics import document
from private_memory import MISSING


def rss_mib(sample, compact):
    width, height = sample["size"]
    if (not all(type(n) is int and n > 0 for n in (width, height))
            or compact and (width, height) != SIZE):
        raise ValueError("Tamaño incorrecto")
    readings = sample["rss_kib"]
    if (len(readings) != 10 or not all(type(n) is int and n > 0 for n in readings)
            or type(sample["children"]) is not int or sample["children"] < 0):
        raise ValueError("Medición de RSS incompleta")
    return median(readings) / 1024


def check_host(data, *, growth=False):
    if data["qpa"] == "wayland" and growth:
        if (data.get("compositor") != "sway" or data.get("xwayland") is not False
                or data.get("initial_size") != [1280, 800] or data.get("query_verified") is not True):
            raise ValueError("Perfil de Sway incompleto")
    elif any(k in data for k in ("compositor", "xwayland", "initial_size")):
        raise ValueError("Perfil gráfico mezclado")
    elif data["qpa"] == "windows" and growth:
        if (data.get("labels") != ["windows-11-arm"] or data.get("arch") != "x86_64"
                or data.get("isolated_desktop") is not True or data.get("software_graphics") is not True
                or data.get("query_verified") is not True):
            raise ValueError("Perfil de Windows 11 incompleto")
    elif data["qpa"] not in ("xcb", "cocoa"):
        raise ValueError("Escritorio no reconocido")
    if data["qpa"] == "cocoa":
        labels = {"arm64": "macos-15", "x86_64": "macos-15-intel"}
        if data["arch"] not in labels or data["labels"] != [labels[data["arch"]]]:
            raise ValueError("El Mac no corresponde a la arquitectura")
    if data["qpa"] in ("windows", "cocoa"):
        if (data["conclusion"] != "success" or not re.fullmatch("[a-f0-9]{40}", data["head_sha"])
                or not re.fullmatch("[a-f0-9]{64}", data["index"])):
            raise ValueError("Trabajo sin completar o sin identificar")
    binaries = data["binaries"]
    if (set(binaries) != set(ORDER) or len(set(binaries.values())) != 2
            or not all(re.fullmatch("[a-f0-9]{64}", value) for value in binaries.values())):
        raise ValueError("No se identificaron ambos editores")


def report(data):
    if data["document"] != sha256(document(128, 100)).hexdigest():
        raise ValueError("No se midió el documento Unicode de control")
    check_host(data)
    if tuple(r["editor"] for r in data["rows"]) != ORDER:
        raise ValueError("Cambió el orden de los procesos")
    private = [r["compact"].get("uss_kib") for r in data["rows"]]
    if any("uss_kib" in r["compact"] for r in data["rows"]) and not all(
            n in MISSING or type(n) is int and n > 0 for n in private):
        raise ValueError("Medición de USS incompleta")
    for geometry in ("normal", "compact"):
        for editor in ("egui", "qt"):
            samples = [r[geometry] for r in data["rows"] if r["editor"] == editor]
            values = [rss_mib(sample, geometry == "compact") for sample in samples]
            uss = [s["uss_kib"] for s in samples if "uss_kib" in s and geometry == "compact"]
            yield dict(uss=uss, geometry=geometry, editor=editor, sizes=[s["size"] for s in samples],
                       children=max(s["children"] for s in samples), mib=values, median=median(values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    try:
        rows = list(report(json.loads(args.data.read_bytes())))
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    for row in rows:
        print(row["geometry"], row["editor"], row["sizes"], row["children"],
              [round(n, 2) for n in row["mib"]], round(row["median"], 2))
        if row["uss"]:
            values = row["uss"]
            print("USS KiB", values, "mediana MiB",
                  round(median(values) / 1024, 2) if not any(n in MISSING for n in values) else "sin determinar")
