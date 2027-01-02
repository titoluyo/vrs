"""Cotejar los guardados o la serie de memoria con las anotaciones del trabajo de Actions."""

import argparse
import json
from pathlib import Path
import subprocess

from save_report import report
from memory_report import report as memory_report
from growth_report import report as growth_report
from memory_notices import series

FIELDS = ("run_id", "id", "head_sha", "labels", "started_at", "completed_at", "conclusion")
INPUT = "Entrada del sistema correcta · words, tabs, mouse, clipboard, recovery"


def package_notices(saved, job, annotations):
    if any(saved[key] != job[key] for key in FIELDS):
        raise ValueError("La identificación del trabajo difiere del informe")
    notices = [a["message"] for a in annotations if a["annotation_level"] == "notice"]
    if notices.count(INPUT) != 1:
        raise ValueError("Falta el recorrido de entrada y recuperación")
    packages = [m for m in notices if m.startswith("Dos pares idénticos y arranque de Qt 6.8.2 · ")]
    if len(packages) != 1 or not packages[0].endswith("SHA-256 de packages.json " + saved["index"]):
        raise ValueError("El índice del informe difiere del par recuperado")
    return notices


def verify(saved, job, annotations):
    notices = package_notices(saved, job, annotations)
    if saved.get("qpa") == "cocoa" or (saved.get("qpa") == "windows" and "documents" in saved):
        validate = growth_report if "documents" in saved else memory_report
        list(validate(saved))
        if series(notices) != {key: value for key, value in saved.items() if key not in FIELDS}:
            raise ValueError("La serie de memoria difiere de la anotación")
        return
    list(report(saved))
    records = [json.loads(m.removeprefix("VRS save ")) for m in notices if m.startswith("VRS save ")]
    if len(records) != 3 or any(record not in records for record in saved["records"]):
        raise ValueError("Las mediciones difieren de las anotaciones")


def api(route):
    return json.loads(subprocess.check_output(["gh", "api", f"repos/titoluyo/vrs/{route}"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--memory-job", type=int, help="Recuperar un informe nuevo desde el trabajo de memoria")
    args = parser.parse_args()
    try:
        if args.memory_job is None:
            saved = json.loads(args.receipt.read_bytes())
            job_id = saved["id"]
        else:
            job_id = args.memory_job
        if type(job_id) is not int or job_id <= 0:
            raise ValueError("Identificador del trabajo inválido")
        job = api(f"actions/jobs/{job_id}")
        annotations = api(f"check-runs/{job_id}/annotations?per_page=100")
        if job["id"] != job_id:
            raise ValueError("Trabajo distinto del solicitado")
        if args.memory_job is not None:
            messages = [a["message"] for a in annotations if a["annotation_level"] == "notice"]
            saved = series(messages) | {k: job[k] for k in FIELDS}
        verify(saved, job, annotations)
        if args.memory_job is not None:
            with args.receipt.open("x", encoding="utf8") as stream:
                json.dump(saved, stream, indent=2)
                stream.write("\n")
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(f"Trabajo {job_id} verificado")
