"""Probar teclado y ratón sin instalar VRS ni simular la entrada del usuario."""

import argparse
from pathlib import Path
import platform

from native_recovery import backend, guided, word_case, write_report


def tab_case():
    # A es el archivo. Con tres vistas A B C se distingue avanzar de retroceder.
    initial = "café e\u0301 👩🏽‍💻\r\n"
    return initial, [
        ("vrs-qt", ["ctrl+n", "ctrl+n", "ctrl+Next", "x"], "x" + initial),
        ("vrs-qt", ["ctrl+n", "ctrl+n", "ctrl+Tab", "ctrl+Prior", "y"], "yx" + initial),
    ]


def mouse_case():
    # Sustituir la selección permite distinguir el triple clic de Ctrl+C sin selección.
    first = "uno  café.foo_bar\r\n"
    second = "dos  café.foo_bar\r\n"
    third = "tres café.foo_bar\r\n"
    last = "cuatro  e\u0301lan  👩🏽‍💻  fin\r\n"
    initial = first + second + third + last
    first_after = "uno  café.x\r\n"
    second_after = "dos  y\r\n"
    third_after = "tres z\r\n"
    last_after = "cuatro  e\u0301lan  w  fin\r\n"
    return initial, [
        ("vrs-qt", ["Fila 1 · doble clic en foo_bar", "x"], first_after + second + third + last),
        ("vrs-qt", ["Fila 2 · doble clic en café y arrastra hasta el centro de foo_bar", "y"],
         first_after + second_after + third + last),
        ("vrs-qt", ["Fila 3 · doble clic en foo_bar y arrastra hasta el centro de café", "z"],
         first_after + second_after + third_after + last),
        ("vrs-qt", ["Fila 4 · doble clic en 👩🏽‍💻", "w"], first_after + second_after + third_after + last_after),
        ("vrs-qt", ["Fila 2 · triple clic en dos", "Delete"], first_after + third_after + last_after),
    ]


def exercise(source, output, system, qpa, *, tabs=False, mouse=False):
    if tabs and mouse:
        raise ValueError("Elige un solo recorrido por informe")
    if mouse:
        cases = {"mouse": mouse_case()}
        print("En los arrastres mantén pulsado el segundo clic y suelta antes de escribir. "
              "Usa minúsculas. Si falla un gesto, cierra sin corregir el texto.")
    elif tabs:
        cases = {"tabs": tab_case()}
        print("Antes de escribir x o y comprueba que está activo sesión 東京.txt. "
              "Si sigues en un archivo sin nombre, cierra la ventana sin escribir ni guardar.")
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
