"""Opciones y confirmaciones de la terminal para los recorridos de recuperación."""


def recovery_options(parser):
    parser.add_argument("--full-input", action="store_true",
                        help="Probar palabras, pestañas y ratón antes de recuperar con egui")
    parser.add_argument("--clipboard", action="store_true",
                        help="Probar foco, corte, deshacer y pegado. Reemplaza el portapapeles.")
    parser.add_argument("--ime", action="store_true",
                        help="Probar composición, cancelación y recuperación. Requiere un IME para 日 y terminal.")
    parser.add_argument("--conflict", action="store_true",
                        help="Probar un conflicto con egui durante la recuperación. Requiere terminal.")


def confirm(prompt):
    try:
        response = input(f"{prompt} [s/N] ")
    except EOFError as error:
        raise ValueError("El ensayo necesita una respuesta en la terminal") from error
    if response.strip().lower() != "s":
        raise ValueError("No se confirmó el paso. Se conserva el directorio de prueba.")
