"""Cotejar un steady.json de Actions (o su ZIP) con el resumen del trabajo."""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

from steady_ci import summary


TARGETS = {
    "macos-15": ("cocoa", "arm64"),
    "macos-15-intel": ("cocoa", "x86_64"),
    "windows-latest": ("windows", "x86_64"),
    "windows-11-arm": ("windows", "x86_64"),
}


def read_sample(path):
    if not zipfile.is_zipfile(path):
        return path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        if archive.namelist() != ["steady.json"]:
            raise ValueError("Se esperaba únicamente steady.json")
        if archive.getinfo("steady.json").file_size > 2**20:
            raise ValueError("Tamaño de muestra inesperado")
        return archive.read("steady.json")


def verify(job, raw):
    if job["conclusion"] != "success":
        raise ValueError("La medición no terminó correctamente")
    runner, = job["labels"]
    qpa, arch = TARGETS[runner]
    notice = job["summary"]
    if not notice or not notice[0].endswith(" JSON " + hashlib.sha256(raw).hexdigest()):
        raise ValueError("La huella del JSON no coincide con el trabajo")
    if list(summary(raw, qpa, arch)) != notice:
        raise ValueError("El resumen del trabajo difiere de las muestras")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("sample", type=Path)
    args = parser.parse_args()
    try:
        job = json.loads(args.job.read_bytes())
        verify(job, read_sample(args.sample))
        print(*job["summary"], sep="\n")
    except (OSError, KeyError, TypeError, ValueError, zipfile.BadZipFile) as error:
        parser.error(str(error))
