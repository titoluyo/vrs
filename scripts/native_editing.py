"""Probar teclado y ratón sin instalar VRS ni simular la entrada del usuario."""

import argparse
from pathlib import Path
import platform

from native_cases import mouse_case, tab_case, word_case
from native_recovery import backend, guided, write_report


def exercise(source, output, system, qpa, *, tabs=False, mouse=False):
    if tabs and mouse:
        raise ValueError("Elige un solo recorrido por informe")
    if mouse:
        cases = {"mouse": mouse_case()}
    elif tabs:
        cases = {"tabs": tab_case()}
    else:
        cases = {"words": word_case()}
    write_report(output, guided(source, output, system, qpa, cases))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Paquete Arch local o prefijo de prueba de CMake")
    parser.add_argument("output", type=Path, help="Directorio nuevo para la prueba y el informe")
    parser.add_argument("--linux", choices=("xcb", "wayland"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tabs", action="store_true", help="Recorrer pestañas")
    mode.add_argument("--mouse", action="store_true", help="Seleccionar palabras y líneas con el ratón")
    args = parser.parse_args()
    system = platform.system()
    if system not in ("Windows", "Darwin", "Linux"):
        parser.error("Sistema sin perfil de prueba")
    exercise(args.source.resolve(strict=True), args.output.resolve(), system,
             backend(system, args.linux), tabs=args.tabs, mouse=args.mouse)
    print(args.output / "report.json")


if __name__ == "__main__":
    main()
