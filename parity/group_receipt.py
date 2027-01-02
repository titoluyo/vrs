"""Recuperar los controles P05 de un trabajo de empaquetado público y cotejar sus siete estados."""

import argparse
import json
from pathlib import Path
import re
import subprocess

from save_receipt import FIELDS, api, package_notices
from save_report import package_target


def validate(data):
    package_target(data)
    records = data["records"]
    if [r["editor"] for r in records] != ["egui", "qt"]:
        raise ValueError("Se requieren dos informes de grupos distintos, egui y Qt")
    binaries = {r["binary"] for r in records}
    if len(binaries) != 2 or not all(re.fullmatch("[0-9a-f]{64}", b) for b in binaries):
        raise ValueError("Huellas incorrectas o repetidas")
    # La referencia Linux solo aporta las posiciones y cambios lógicos.
    reference = Path(__file__).parent / "phase76g/groups/code.json"
    expected = json.loads(reference.read_bytes())["steps"]
    for row in records:
        if row["steps"] != expected:
            raise ValueError("Cambió el cursor, el indicador o el archivo del proyecto")


def collect(job, annotations):
    data = {key: job[key] for key in FIELDS}
    data["records"] = sorted(
        (json.loads(a["message"].removeprefix("VRS groups ")) for a in annotations
         if a["annotation_level"] == "notice" and a["message"].startswith("VRS groups ")),
        key=lambda row: row["editor"],
    )
    if not data["records"]:
        raise ValueError("No hay constancia de P05")
    data["index"] = data["records"][0]["index"]
    package_notices(data, job, annotations)
    validate(data)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=int)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.job <= 0:
        parser.error("Identificador del trabajo inválido")
    try:
        job = api(f"actions/jobs/{args.job}")
        if job["id"] != args.job:
            raise ValueError("No corresponde al trabajo solicitado")
        data = collect(job, api(f"check-runs/{args.job}/annotations?per_page=100"))
        if args.receipt.exists():
            if json.loads(args.receipt.read_bytes()) != data:
                raise ValueError("Los datos no coinciden con las anotaciones")
        else:
            with args.receipt.open("x", encoding="utf8") as stream:
                json.dump(data, stream, indent=2)
                stream.write("\n")
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(f"P05 verificado en el trabajo {args.job}")
