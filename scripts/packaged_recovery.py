"""Prueba guiada desde los pares locales de Windows y macOS sin SDK."""

import argparse
from contextlib import contextmanager
from pathlib import Path
import platform

import candidate_pair
from check_install import digest
import macos_candidate as mac
from native_conflict import conflict_option
from native_recovery import backend, guided, recovery_cases, rollback_info, write_report
import windows_candidate as windows


@contextmanager
def extracted(index, directory, target):
    """Verificar el índice original y el contenido antes y después de la sesión."""
    checksum = digest(index)
    data = candidate_pair.read_index(index, target)
    if target in mac.TARGETS.values():
        mac.unpack(index, directory, target, False)
    elif target in (windows.MSVC, windows.MINGW):
        windows.unpack(index, directory, target)
    else:
        raise ValueError("Destino desconocido")
    if checksum != digest(index):
        raise ValueError("El índice cambió al extraer")
    yield data, checksum
    if checksum != digest(index):
        raise ValueError("El índice cambió durante la prueba")
    if target in mac.TARGETS.values():
        mac.verify_contents(data, directory, False)
    else:
        windows.verify(index, directory, target)


@contextmanager
def editors(index, fallback, root, target):
    """La prueba habitual conserva ambos productos de la misma revisión."""
    current = root / "VRS edición 東京"
    executable = mac.executable if target in mac.TARGETS.values() else windows.executable
    with extracted(index, current, target) as (data, checksum):
        report = dict(index=checksum, revision=data["inventory_revision"])
        qt = current / "vrs-qt"
        if fallback is None:
            yield qt, executable(current / "vrs-desktop"), report
            return
        prior = root / "VRS anterior"
        with extracted(fallback, prior, target) as (old, old_hash):
            report["rollback"] = rollback_info(
                data["inventory_revision"], old["inventory_revision"],
                data["packages"]["vrs-desktop"]["binary"],
                old["packages"]["vrs-desktop"]["binary"], old_hash,
            )
            yield qt, executable(prior / "vrs-desktop"), report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path, help="packages.json de la instalación actual")
    parser.add_argument("output", type=Path, help="Directorio nuevo de prueba")
    parser.add_argument("--fallback", type=Path, help="packages.json anterior para egui")
    parser.add_argument("--with-editing", action="store_true", help="Probar también los atajos por palabra")
    parser.add_argument("--full-input", action="store_true",
                        help="Probar palabras, pestañas y ratón antes de recuperar con egui")
    conflict_option(parser)
    args = parser.parse_args()
    system = platform.system()
    if system == "Windows":
        target = windows.MSVC
    elif system == "Darwin" and platform.machine() in mac.TARGETS:
        target = mac.TARGETS[platform.machine()]
    else:
        parser.error("Se requiere macOS Intel o Apple Silicon o Windows 11 x64")
    root = args.output.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    with editors(args.index, args.fallback, root, target) as (qt, desktop, info):
        cases = recovery_cases(args.with_editing, full_input=args.full_input)
        report = guided(qt, root / "session", system, backend(system, None), cases,
                        desktop=desktop, conflict=args.conflict)
    write_report(root, dict(report, **info))
    print(root / "report.json")


if __name__ == "__main__":
    main()
