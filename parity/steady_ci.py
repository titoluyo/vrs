"""Ejecutar la serie de escritorio de Qt y dejar un resumen verificable en Actions."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess

from steady import run
from steady_report import PLATFORMS, PlatformMismatch, check, report


def summary(raw, qpa, arch):
    data = json.loads(raw)
    check(data)
    info = data["metadata"]
    rows = data["rows"]
    first = rows[0]
    if (info["qpa"] != qpa or first["arch"] != arch or first["qt"] != "6.8.2"
            or info.get("scope") != "tree" or info.get("psutil") != "7.2.2"):
        raise ValueError("La plataforma o los contadores no corresponden al ensayo de CI")
    yield (f"VRS steady {qpa} {arch} Qt {first['qt']} "
           f"{first['width']}x{first['height']} escala {first['scale']} "
           f"binario {info['binary']} JSON {hashlib.sha256(raw).hexdigest()}")
    yield from report(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("arch", choices=("arm64", "x86_64"))
    parser.add_argument("qpa", choices=PLATFORMS.get(platform.system(), ()))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Indica una ruta de salida nueva")
    program = "Release/steady-bench.exe" if args.qpa == "windows" else "steady-bench"
    if args.qpa == "cocoa":
        os.environ["VRS_STEADY_COMPACT"] = "1"
    try:
        run((args.build / program).resolve(strict=True), args.qpa, args.output)
        lines = list(summary(args.output.read_bytes(), args.qpa, args.arch))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        # No incluir rutas del runner ni la línea de órdenes en la anotación.
        detail = type(error).__name__
        if isinstance(error, PlatformMismatch):
            detail = str(error).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        if isinstance(error, subprocess.CalledProcessError):
            detail += f" salida {error.returncode}"
        print(f"::error::Falló steady-bench en {args.qpa} {args.arch} · {detail}")
        raise
    # Una anotación permite leer el resumen aunque el registro completo haya caducado.
    message = "%0A".join(line.replace("%", "%25") for line in lines)
    print(f"::notice::{message}")


if __name__ == "__main__":
    main()
