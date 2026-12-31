"""Sustitución y restauración de bibliotecas Qt en paquetes propios de confianza."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform

from check_install import MODULES, digest, layout, qt_modules
from compare_recovery import fingerprint
from native_cases import clipboard_case, recovery_case
from qt_runtime import module_names, platform_names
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
    for path, reference in zip(roots, expected, strict=True):
        sample = run(path, system, qpa)
        if (sample["binary"], sample["modules"]) != reference:
            raise ValueError("La copia reubicada difiere del paquete")
        results.append(sample)
    return compare(*results)


def recovery_steps(*, sizes=False, clipboard=False):
    initial, steps = clipboard_case() if clipboard else recovery_case()
    expected = []
    before = sha256(initial.encode()).hexdigest()
    for name, _, text in steps:
        data = text.encode()
        after = sha256(data).hexdigest()
        step = dict(product=name, before=before, after=after, exit_code=0)
        if sizes:
            step["bytes"] = len(data)
        expected.append(step)
        before = after
    return expected


def linux_sample(records, *, clipboard=False):
    """Validar la traza de check_recovery.py sin abrir los paquetes."""
    expected = recovery_steps(sizes=True, clipboard=clipboard)
    if not isinstance(records, list) or len(records) != len(expected):
        raise ValueError("Recorrido incompleto")
    for row, step in zip(records, expected, strict=True):
        if (
            not isinstance(row, dict)
            or type(row.get("exit_code")) is not int
            or type(row.get("bytes")) is not int
            or any(row.get(k) != v for k, v in step.items())
        ):
            raise ValueError("El archivo, el orden o el cierre difieren del recorrido de control")
        fingerprint(row.get("binary"))
        hashes = row.get("library_sha256")
        if not isinstance(hashes, dict) or sorted(hashes) != row.get("libraries"):
            raise ValueError("El inventario no coincide con las huellas de las bibliotecas")
        for value in hashes.values():
            fingerprint(value)

    first, desktop, last = records
    libraries = first["library_sha256"]
    if first["binary"] != last["binary"] or libraries != last["library_sha256"]:
        raise ValueError("Cambió la instalación entre ventanas de Qt")
    names = module_names(libraries)
    plugins = set(libraries) & (platform_names(False) | platform_names(True))
    if len(plugins) != 1:
        raise ValueError("Se requiere un complemento de plataforma")
    plugin = plugins.pop()
    wayland = plugin in platform_names(True)
    if (
        desktop["binary"] == first["binary"]
        or any(name.startswith("libQt6") for name in desktop["libraries"])
        or any(name.startswith("libwayland-client") for name in desktop["libraries"]) != wayland
    ):
        raise ValueError("El entorno de egui no corresponde al perfil")
    return dict(
        binary=first["binary"], desktop=desktop["binary"],
        qpa="wayland" if wayland else "xcb", plugin=plugin,
        modules={key: libraries[name] for key, name in names.items()},
    )


def linux_swap(control, modified, restored, *, clipboard=False):
    before = linux_sample(control, clipboard=clipboard)
    after = linux_sample(modified, clipboard=clipboard)
    if linux_sample(restored, clipboard=clipboard) != before or control != restored:
        raise ValueError("La restauración difiere del control")
    if before["binary"] != after["binary"] or control[1] != modified[1]:
        raise ValueError("Cambió el ejecutable de VRS o la recuperación con egui")
    if before["qpa"] != after["qpa"]:
        raise ValueError("Cambió la plataforma de Qt")
    changed = [name for name in MODULES if before["modules"][name] != after["modules"][name]]
    if not changed:
        raise ValueError("No cambió ningún módulo de Qt")
    return dict(control=before, modified=after, changed=changed, restored=True)


def linux_pair(recoveries, clipboards):
    """Contrastar los dos recorridos de las mismas tres instalaciones."""
    result = linux_swap(*recoveries)
    linux_swap(*clipboards, clipboard=True)
    for recovery, clipboard in zip(recoveries, clipboards, strict=True):
        for step, paste in zip(recovery, clipboard, strict=True):
            if any(step[key] != paste[key] for key in ("binary", "library_sha256")):
                raise ValueError("El portapapeles se probó con otra instalación")
    result["clipboard"] = True
    return result


def wine_sample(report):
    runtime = report["runtime"]
    if (
        report["installations"] != 3 or runtime["abi"] != "mingw"
        or runtime["qpa"] != "windows" or runtime["qt_arch"] != "x86_64"
    ):
        raise ValueError("Se requieren tres arranques con MinGW x64")
    # Contrastar cada apertura con la secuencia original, incluso si los tres
    # informes reproducen la misma pérdida de datos.
    expected = recovery_steps()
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
    modes = parser.add_subparsers(required=True, dest="mode")
    local = modes.add_parser("native", help="Ejecutar en Windows MSVC o macOS")
    local.add_argument("original", type=Path)
    local.add_argument("modified", type=Path)
    wine = modes.add_parser("wine", help="Contrastar tres informes de check_wine.py")
    linux = modes.add_parser("linux", help="Contrastar tres archivos recovery.json de Linux")
    linux.add_argument("--clipboard", action="store_true",
                       help="Comprobar también el clipboard.json junto a cada recovery.json")
    for mode in (wine, linux):
        mode.add_argument("reports", nargs=3, type=Path, metavar="REPORT")
    args = parser.parse_args()
    if args.mode != "native":
        paired = args.mode == "linux" and args.clipboard
        paths = list(args.reports)
        if paired:
            paths.extend(path.with_name("clipboard.json") for path in args.reports)
        for path in paths:
            if not path.is_file():
                parser.error(f"Falta el informe · {path}")
        if any(path.samefile(other) for i, path in enumerate(paths) for other in paths[:i]):
            parser.error("Usar informes separados de control, sustitución y restauración")
        reports = [json.loads(p.read_text("utf8")) for p in paths]
        if paired:
            result = linux_pair(reports[:3], reports[3:])
        elif args.mode == "linux":
            result = linux_swap(*reports)
        else:
            result = compare(*(wine_sample(report) for report in reports))
    else:
        result = native(args.original, args.modified)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
