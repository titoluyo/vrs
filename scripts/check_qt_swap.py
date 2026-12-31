"""Sustitución y restauración de Qt Core en dos paquetes propios de confianza."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform

from check_install import MODULES, digest, layout, qt_modules
from native_recovery import recovery_case
from smoke_install import run


def identity(prefix, system):
    paths = layout(prefix, system)
    return digest(paths[0]), qt_modules(paths)


def check_pair(original, modified):
    binary, modules = original
    other, replacement = modified
    if binary != other:
        raise ValueError("El ejecutable de VRS cambió")
    if modules.keys() != replacement.keys() or set(modules) != {*MODULES, "platform"}:
        raise ValueError("Inventario de módulos incompleto")
    if {name for name in modules if modules[name] != replacement[name]} != {"Core"}:
        raise ValueError("El ensayo requiere cambiar únicamente Qt Core entre los módulos medidos")


def compare(control, modified, restored):
    if control != restored:
        raise ValueError("La restauración difiere del control")
    check_pair(
        (control["binary"], control["modules"]),
        (modified["binary"], modified["modules"]),
    )
    marked = {**control["runtime"], "qt": control["runtime"]["qt"] + "-vrs-lab"}
    if modified["runtime"] != marked:
        raise ValueError("Falta la marca de Qt Core o cambió el entorno de ejecución")
    if modified != {**control, "modules": modified["modules"], "runtime": marked}:
        raise ValueError("Cambiaron los datos de control")
    return dict(control=control, modified=modified, restored=restored)


def native(original, modified):
    system = platform.system()
    if system not in ("Darwin", "Windows"):
        raise ValueError("En Linux usar check_recovery.py con --qt-runtime")
    qpa = "cocoa" if system == "Darwin" else "windows"
    roots = [path.resolve(strict=True) for path in (original, modified, original)]
    expected = [identity(path, system) for path in roots]
    check_pair(*expected[:2])
    results = []
    for path, fingerprint in zip(roots, expected, strict=True):
        sample = run(path, system, qpa)
        if (sample["binary"], sample["modules"]) != fingerprint:
            raise ValueError("La copia reubicada difiere del paquete")
        results.append(sample)
    return compare(*results)


def wine_sample(report):
    runtime = report["runtime"]
    if (
        report["installations"] != 3 or runtime["abi"] != "mingw"
        or runtime["qpa"] != "windows" or runtime["qt_arch"] != "x86_64"
    ):
        raise ValueError("Se requieren tres arranques con MinGW x64")
    # Contrastar cada apertura con la secuencia original, incluso si los tres
    # informes reproducen la misma pérdida de datos.
    initial, steps = recovery_case()
    expected = []
    before = sha256(initial.encode()).hexdigest()
    for name, _, text in steps:
        after = sha256(text.encode()).hexdigest()
        expected.append(dict(product=name, before=before, after=after, exit_code=0))
        before = after
    if len(report["recovery"]) != 3:
        raise ValueError("Se requieren tres recuperaciones")
    for session in report["recovery"]:
        actual = [{key: row[key] for key in expected[0]} for row in session]
        if actual != expected:
            raise ValueError("Cambió el archivo, el orden de las ventanas o el código de cierre")
    return dict(
        wine=report["wine"], platform=report["platform"], runtime=runtime,
        binary=report["binaries"]["vrs-qt"], desktop=report["binaries"]["vrs-desktop"],
        modules=report["modules"], installations=3, recoveries=3,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(required=True)
    local = modes.add_parser("native", help="Ejecutar en Windows MSVC o macOS")
    local.add_argument("original", type=Path)
    local.add_argument("modified", type=Path)
    wine = modes.add_parser("wine", help="Contrastar tres informes de check_wine.py")
    wine.add_argument("reports", nargs=3, type=Path, metavar="REPORT")
    args = parser.parse_args()
    if hasattr(args, "reports"):
        if len({p.resolve(strict=True) for p in args.reports}) != 3:
            parser.error("Usar informes separados de control, sustitución y restauración")
        samples = [wine_sample(json.loads(p.read_text("utf8"))) for p in args.reports]
        result = compare(*samples)
    else:
        result = native(args.original, args.modified)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
