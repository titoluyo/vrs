"""Opciones y confirmaciones de la terminal para los recorridos de recuperación."""

import sys


def recovery_options(parser):
    parser.add_argument("--full-input", action="store_true",
                        help="Probar palabras, pestañas y ratón antes de recuperar con egui")
    parser.add_argument("--clipboard", action="store_true",
                        help="Probar foco, corte, deshacer y pegado. Reemplaza el portapapeles.")
    parser.add_argument("--ime", action="store_true",
                        help="Probar composición, cancelación y recuperación. Requiere un IME para 日 y terminal.")
    parser.add_argument("--conflict", action="store_true",
                        help="Probar un conflicto con egui durante la recuperación. Requiere terminal.")


def repeat(step):
    """Ofrecer otro intento si el archivo sigue intacto. Sin terminal, el paso falla."""
    if not sys.stdin.isatty():
        return False
    print(f"El archivo del paso {step} sigue igual que al empezar. Alguna tecla no llegó al editor, "
          "se cerró sin guardar o falló el guardado.")
    try:
        response = input("¿Repetir solo este paso? El informe anotará el intento. [s/N] ")
    except EOFError:
        return False
    return response.strip().lower() == "s"


def confirm(prompt):
    try:
        response = input(f"{prompt} [s/N] ")
    except EOFError as error:
        raise ValueError("El ensayo necesita una respuesta en la terminal") from error
    if response.strip().lower() != "s":
        raise ValueError("No se confirmó el paso. Se conserva el directorio de prueba.")
