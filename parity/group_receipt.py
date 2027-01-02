"""Recuperar los controles de teclado P03–P05 de un trabajo de empaquetado público."""

import argparse
import json
from pathlib import Path
import re
import subprocess

from save_receipt import FIELDS, api, package_notices
from save_report import package_target


def validate(data, *, require_quick=False, require_switch=False):
    runner, _, _ = package_target(data)
    records = data["records"]
    if [r["editor"] for r in records] != ["egui", "qt"]:
        raise ValueError("Se requieren dos informes de grupos distintos, egui y Qt")
    binaries = {r["binary"] for r in records}
    if len(binaries) != 2 or not all(re.fullmatch("[0-9a-f]{64}", b) for b in binaries):
        raise ValueError("Huellas incorrectas o repetidas")
    # En el escritorio aislado, Ctrl+Esc se contrasta con Code de Windows.
    reference = Path(__file__).parent / "phase76g/groups/code.json"
    expected = json.loads(reference.read_bytes())["steps"]
    check_switch = require_switch or any("switch" in r or "up" in r for r in records)
    check_quick = check_switch or require_quick or any("quick" in r for r in records)
    for row in records:
        if row["steps"] != expected:
            raise ValueError("Cambió el cursor, el indicador o el archivo del proyecto")
        if check_switch:
            folder = reference.parents[1] / "switch"
            if runner == "windows-11-arm":
                native = json.loads((folder / "windows.json").read_bytes())
                switch = native["escape"]
                if row.get("up") != native["up"]:
                    raise ValueError("Falta P03 con flecha arriba o cambió el documento")
            else:
                switch = json.loads((folder / "xcb/code.json").read_bytes())["steps"]
                if "up" in row:
                    raise ValueError("P03 de Windows en otro perfil")
            if row.get("switch") != switch:
                raise ValueError("Falta P03 o cambió el orden de los documentos")
        if check_quick:
            path = reference.parents[1] / "quick/xcb" / (row["editor"] + ".json")
            if row.get("quick") != json.loads(path.read_bytes())["steps"]:
                raise ValueError("Falta P04 o cambió la consulta, el documento o el foco")


def collect(job, annotations, *, require_quick=False, require_switch=False):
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
    validate(data, require_quick=require_quick, require_switch=require_switch)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=int)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--quick", action="store_true", help="Exigir también las dos secuencias de P04")
    parser.add_argument("--switch", action="store_true", help="Exigir los tres recorridos P03–P05")
    args = parser.parse_args()
    if args.job <= 0:
        parser.error("Identificador del trabajo inválido")
    try:
        job = api(f"actions/jobs/{args.job}")
        if job["id"] != args.job:
            raise ValueError("No corresponde al trabajo solicitado")
        data = collect(job, api(f"check-runs/{args.job}/annotations?per_page=100"),
                       require_quick=args.quick, require_switch=args.switch)
        if args.receipt.exists():
            if json.loads(args.receipt.read_bytes()) != data:
                raise ValueError("Los datos no coinciden con las anotaciones")
        else:
            with args.receipt.open("x", encoding="utf8") as stream:
                json.dump(data, stream, indent=2)
                stream.write("\n")
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    cases = "P04 y P05" if "quick" in data["records"][0] else "P05"
    if "switch" in data["records"][0]:
        cases = "P03, P04 y P05"
    print(f"Verificación correcta de {cases} en el trabajo {args.job}")
