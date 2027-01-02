"""Comprobar las seis observaciones de P03 en el escritorio aislado de Windows 11."""

import argparse
import json
from pathlib import Path
import re

from reference_archive import ARCHIVES
from save_receipt import FIELDS, api

FOLDER = Path(__file__).parent / "phase76g/switch"
PREFIX = "VRS reference "


def collect(job, notes):
    if job["labels"] != ["windows-11-arm"] or job["conclusion"] != "success":
        raise ValueError("Se requiere un trabajo completo de Windows 11 ARM64")
    records = [json.loads(note["message"][len(PREFIX):]) for note in notes
               if note["annotation_level"] == "notice" and note["message"].startswith(PREFIX)]
    names = {kind + str(n) for kind in ("escape", "up") for n in range(1, 4)}
    if len(records) != len(names) or {row["trial"] for row in records} != names:
        raise ValueError("Se requieren tres repeticiones por gesto")
    archive = ARCHIVES["win32-x64-archive"]["sha256"]
    binary = records[0]["binary"]
    if not re.fullmatch("[0-9a-f]{64}", binary):
        raise ValueError("Falta la huella de Code")
    baseline = json.loads((FOLDER / "xcb/code.json").read_bytes())["steps"]
    reference = {key: job[key] for key in FIELDS}
    reference.update(binary=binary, archive=archive)
    for row in records:
        if row["archive"] != archive or row["binary"] != binary or row["qpa"] != "windows":
            raise ValueError("Se mezclaron referencias o plataformas")
        kind = "escape" if row["trial"].startswith("escape") else "up"
        step = "escape" if kind == "escape" else "return-row"
        observed = row["steps"]
        if len(observed) != 8 or observed[:6] != baseline[:6]:
            raise ValueError("No se preparó el mismo orden reciente")
        filename = observed[6]["file"]
        if filename not in ("a.txt", "b.txt") or observed[6:] != [
                dict(step=step, file=filename), dict(step="undo", file=filename)]:
            raise ValueError("Documento inesperado tras el gesto o al deshacer")
        if reference.setdefault(kind, observed) != observed:
            raise ValueError("Las repeticiones no coinciden")
    return reference


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=int)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    job = api(f"actions/jobs/{args.job}")
    if job["id"] != args.job:
        parser.error("Identificador de trabajo distinto")
    result = collect(job, api(f"check-runs/{args.job}/annotations?per_page=100"))
    if args.output.exists():
        if json.loads(args.output.read_bytes()) != result:
            parser.error("El registro local difiere de las anotaciones")
    else:
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    print("Se verificaron tres repeticiones por gesto en Windows 11")
