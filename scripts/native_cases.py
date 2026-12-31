"""Documentos, gestos y bytes esperados en las sesiones de edición y recuperación."""


def word_case():
    tail = " + e\u0301\r\n  fin 👩🏽‍💻\r\n"
    return "uno  café.foo_bar" + tail, [
        ("vrs-qt", ["ctrl+shift+Right", "ctrl+shift+Right", "ctrl+BackSpace"], ".foo_bar" + tail),
        ("vrs-qt", ["ctrl+Delete", "ctrl+z", "x", "ctrl+Delete"], "xfoo_bar" + tail),
        ("vrs-qt", ["Down", "End", "ctrl+shift+Left", "x"], "xfoo_bar + e\u0301\r\n  fin x\r\n"),
    ]


def recovery_case():
    initial = "👩🏽‍💻a\r\ne\u0301 café 🌍\r\n" * 200
    changed = "x" + initial.removeprefix("👩🏽‍💻")
    return initial, [
        ("vrs-qt", ["shift+Right", "x"], changed),
        ("vrs-desktop", ["r"], "r" + changed),
        ("vrs-qt", ["Delete"], changed),
    ]


def clipboard_case():
    # La copia se pega antes de cerrar Qt. En X11 puede desaparecer al salir
    # el propietario. Entre procesos se verifica la recuperación en disco.
    first = "👩🏽‍💻"
    initial = first + "a\r\ncafé e\u0301 東京\r\n"
    return initial, [
        ("vrs-qt", ["shift+Right", "ctrl+shift+x", "q", "ctrl+1", "ctrl+k", "Escape",
                    "ctrl+x", "ctrl+z", "ctrl+Home", "ctrl+v"], first + initial),
        ("vrs-desktop", ["Delete", "r"], "r" + initial),
        ("vrs-qt", ["Delete"], initial),
    ]


def ime_case():
    # Suprimir tras cancelar permite distinguir una selección restaurada de
    # una borrada o colapsada. Solo el segundo paso debe guardar 日.
    rest = " café e\u0301 🌍\r\n" + "".join(f"{i:03} texto\r\n" for i in range(2, 201))
    away = "Gira la rueda hasta ocultar la fila 1 sin hacer clic"
    return "foo" + rest, [
        ("vrs-qt", ["shift+Right"] * 3 + [away, "Empieza a componer 日",
                                         "Cancela la composición sin confirmar", "Delete"], rest),
        ("vrs-qt", [away, "Compón y confirma 日 al principio"], "日" + rest),
        ("vrs-desktop", ["Delete"], rest),
    ]


IME_CHECKS = (
    "¿Viste la composición en la primera fila y recuperaste la vista desplazada al cancelar?",
    "¿Viste la composición en la primera fila antes de confirmar 日 con el IME?",
)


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


def instructions(system, keys):
    mac = system == "Darwin"
    primary = "Cmd" if mac else "Ctrl"
    word = "Opción" if mac else "Ctrl"
    home = "Cmd+Arriba" if mac else "Ctrl+Inicio"
    edit = {
        "ctrl+Home": home,
        "ctrl+shift+x": f"{primary}+Mayús+X",
        "ctrl+1": f"{primary}+1",
        "ctrl+k": f"{primary}+K",
        "ctrl+x": f"{primary}+X",
        "ctrl+v": f"{primary}+V",
        "shift+Right": "Mayús+Derecha",
        "Delete": "Fn+Retroceso" if mac else "Supr",
        "ctrl+shift+Right": f"{word}+Mayús+Derecha",
        "ctrl+shift+Left": f"{word}+Mayús+Izquierda",
        "ctrl+Delete": "Opción+Fn+Retroceso" if mac else "Ctrl+Supr",
        "ctrl+BackSpace": f"{word}+Retroceso",
        "ctrl+z": f"{primary}+Z",
        "ctrl+n": f"{primary}+N",
        "ctrl+Next": "Cmd+Mayús+]" if mac else "Ctrl+Av Pág",
        "ctrl+Prior": "Cmd+Mayús+[" if mac else "Ctrl+Re Pág",
        "ctrl+Tab": "Ctrl+Tab (soltar Ctrl)",
        "Down": "Abajo",
        "End": "Cmd+Derecha" if mac else "Fin",
    }
    return [home,
            *(edit.get(key, key) for key in keys), f"{primary}+S", f"{primary}+Mayús+W"]


def spoken(sequence):
    """Una «y» suelta entre flechas se lee como conjunción. Nombrar las letras."""
    return " → ".join(f"escribe la letra {key}" if len(key) == 1 else key for key in sequence)


def recovery_cases(with_editing, *, full_input=False, ime=False, clipboard=False):
    cases = {}
    if with_editing or full_input:
        cases["words"] = word_case()
    if full_input:
        cases["tabs"] = tab_case()
        cases["mouse"] = mouse_case()
    if clipboard:
        cases["clipboard"] = clipboard_case()
    if ime:
        cases["ime"] = ime_case()
    cases["recovery"] = recovery_case()
    return cases


GUIDES = {
    "words": "Edición por palabras",
    "tabs": ("Recorrido de pestañas. Antes de escribir la letra comprueba que está activo "
             "sesión 東京.txt. En muchos portátiles Av Pág es Fn+Abajo y Re Pág es Fn+Arriba. "
             "Si sigues en un archivo sin nombre, cierra sin escribir ni guardar y repite el paso."),
    "mouse": ("Selección con el ratón. En los arrastres mantén pulsado el segundo clic y suelta "
              "antes de escribir. Usa minúsculas. Si falla un gesto, cierra sin corregir el texto."),
    "clipboard": ("Portapapeles. Guarda antes su contenido y copia solo texto de prueba. "
                  "En la primera ventana escribe q en Extensiones. Tras volver al editor, comprueba "
                  "que Cortar quita el primer emoji y Deshacer lo recupera. Si algo falla, "
                  "cierra sin pegar ni guardar. Tras pegar deben verse dos emojis seguidos."),
    "ime": ("Composición con IME. Usa un método que permita elegir 日, sin pegar. "
            "Comprueba la fila de escritura y la posición al cancelar antes de borrar. "
            "Tras cerrar cada ventana de Qt de esta sección, responde en la terminal."),
    "recovery": "Recuperación con egui",
}
