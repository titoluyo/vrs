"""P06 en Xvfb y Sway. Sangría, selección y portapapeles por teclado."""

import argparse
from functools import partial
import json
import os
from pathlib import Path
from time import monotonic, sleep

from PIL import Image

import paste
from fixture import digest, verify
from x11 import X11, xd

STATUS = "café 🌍  \r\nfin\t\r\n"
ORIGINAL = "uno é\r\n\tdos\r\n\r\n\t\ttres 🌍\r\nfin\r\n"
SPACES = "uno é\r\n  dos\r\n\r\n    tres 🌍\r\nfin\r\n"
STEPS = {
    "block": ["ctrl+Home", *(["shift+Down"] * 4), "Tab"],
    "undo": ["ctrl+z"],
    "redo": ["ctrl+y"],
    "outdent": ["shift+Tab"],
    "less": ["shift+Tab"],
    "restore": ["ctrl+z"],
    "line": ["ctrl+Home", "shift+End", "Tab"],
    "undo_line": ["ctrl+z"],
    "part": ["ctrl+Home", "Right", "shift+Right", "Tab"],
    "undo_part": ["ctrl+z"],
    "caret": ["ctrl+Home", "Down", "End", "shift+Tab"],
    "undo_caret": ["ctrl+z"],
}


MIXED = "uno é\r\n\tdos\t🌍\r\n\t\ttres\r\n \tmixta\r\n      seis\r\n\t \t\r\nfin\r\n"

ENTER = "inicio\r\n    café 🌍 fin\r\n\t\tdos\r\n  \tmixta\r\n      seis\r\n    \r\nfin\r\n"

INSERT_LINES = "  inicio\r\n    café 🌍 fin\r\n\t\tdos\r\n  \tmixta\r\n    \r\nfin"
LINE_CASES = {
    "above_first": ["Right", "ctrl+shift+Return"],
    "above_spaces": ["Down", "End", "ctrl+shift+Return"],
    "below_start": ["Down", "ctrl+Return"],
    "below_middle": ["Down", "End", "Left", "ctrl+Return"],
    "below_mixed": ["Down", "Down", "Down", "ctrl+Return"],
    "above_blank": ["ctrl+End", "Up", "ctrl+shift+Return"],
    "below_last": ["ctrl+End", "ctrl+Return"],
    "forward": ["Down", "shift+Down", "shift+End", "ctrl+Return"],
    "reverse": ["Down", "Down", "End", "shift+Up", "ctrl+shift+Return"],
    "forward_above": ["Down", "shift+Down", "shift+End", "ctrl+shift+Return"],
    "reverse_below": ["Down", "Down", "End", "shift+Up", "ctrl+Return"],
}

CUT = "café 🌍\r\n0123\r\n\r\nfin"
COPY_LINES = "🌏x\r\n\r\nfin"
COPY_STEPS = {
    "first": ["ctrl+Home", "Right"],
    "empty": ["Home", "Down"],
    "last": ["ctrl+End"],
}


def setup(root, *, content):
    (root / "a.txt").write_bytes(content.encode())


def check_document(screen, name):
    deadline = monotonic() + 3
    while True:
        focused = screen.focused()
        title = screen.title()
        if focused and (title == "a.txt" or title.startswith("a.txt ")):
            return
        # El título puede conservar la marca de cambios tras escribir en disco.
        pending = title.startswith(("● a.txt ", "* a.txt — vrs")) or title == "● a.txt"
        if not focused or not pending or monotonic() >= deadline:
            raise ValueError(f"Documento inesperado en {name}, foco={focused}, título={title!r}")
        sleep(0.05)


def exercise(code, window, pid, out, *, args, content):
    del code, pid
    screen = window if args.wayland else X11(window)
    screen.seed()
    xd("mousemove", 94, 129, "click", 1)
    sleep(1)
    xd("mousemove", 508, 127, "click", 1, "mousemove", 110, 114)
    sleep(0.35)
    if args.paste_lines:
        return paste.exercise(screen, out)
    if args.status:
        return status_picker(screen, out, content, reference=args.app == "code")
    if args.shift_delete:
        return shift_delete(screen, out, content)
    if args.insert_lines or args.line_palette:
        commands = {}
        if args.line_palette:
            from palette_shortcut import INSERT_LINES as bindings
            # La paleta de recuperación admite ID y títulos en español.
            commands = {
                key.replace("enter", "Return"): command if args.app == "vrs" else title
                for title, command, key in bindings
            }
        return insert_and_mark(
            screen, out, content, LINE_CASES, commands=commands, rapid_save=args.rapid_save
        )
    if args.enter:
        return enter(screen, out, content)
    if args.convert:
        return convert(screen, out, content)
    states = {}
    steps = COPY_STEPS if args.copy_lines else STEPS
    for name, keys in steps.items():
        action = keys if args.copy_lines else [*keys, "ctrl+s"]
        xd("key", "--delay", 92, *action)
        sleep(0.4)
        xd("key", "ctrl+c")
        sleep(0.4)
        check_document(screen, name)
        text = (out / "project/a.txt").read_bytes().decode()
        states[name] = dict(text=text, clipboard=screen.clipboard())
    (out / "states.json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n", "utf8")
    if text != content:
        raise ValueError("El recorrido no conservó los bytes originales")


def save_changed(screen, path, name, *keys, delay=92):
    before = path.read_bytes()
    xd("key", "--delay", delay, *keys, "ctrl+s")
    # En estos recorridos todos los pasos cambian el archivo. El título
    # puede seguir limpio mientras Code espera el guardado.
    deadline = monotonic() + 4
    while monotonic() < deadline:
        if path.exists() and path.read_bytes() != before:
            break
        sleep(0.05)
    else:
        raise ValueError(f"El archivo no cambió en {name}")
    check_document(screen, name)
    return path.read_bytes().decode()


def validate_status(states):
    expected = {str(width): " " * width + STATUS for width in range(1, 9)}
    expected.update(tabs="\t" + STATUS, trim="café 🌍\r\nfin\r\n")
    if states != expected:
        raise ValueError("El selector de sangría produjo bytes inesperados")


def wait_status(screen, output, widths, *, wait_theme=False):
    # Perfil oscuro de P06, 1280 × 800. El segundo selector puede aparecer
    # varios cuadros después de cerrar el primero. Evitar teclear en el editor.
    deadline = monotonic() + 6
    while monotonic() < deadline:
        screen.capture(output)
        with Image.open(output) as image:
            if widths:
                # El octavo renglón solo existe en la lista de anchos.
                if image.crop((355, 206, 370, 221)).getextrema()[0][1] > 120:
                    return
            else:
                red, _, blue = image.getpixel((723, 54))[:3]
                # Al arrancar bajo carga, Code aún puede mostrar el tema
                # provisional. Solo la referencia fija el color del campo.
                ready = not wait_theme or image.getpixel((723, 18))[0] == 49
                if ready and blue - red > 60:
                    return
        sleep(0.1)
    raise ValueError(f"No apareció la lista de sangría en {output.name}")


def status_picker(screen, out, content, *, reference):
    path = out / "project/a.txt"
    states = {}

    def actions():
        xd("mousemove", 989, 785, "click", 1)
        sleep(0.55)
        wait_status(
            screen, out / ("current.png" if states else "actions.png"), False,
            wait_theme=reference and not states,
        )

    def choose(width_key, *keys):
        actions()
        xd("key", "--delay", 125, *keys, "Return")
        sleep(0.55)
        wait_status(screen, out / ("current.png" if states else "widths.png"), True)
        xd("key", "--delay", 125, width_key, "Return")
        sleep(0.4)

    def insert(name):
        states[name] = save_changed(screen, path, name, "ctrl+Home", "Tab")
        if save_changed(screen, path, name, "ctrl+z") != content:
            raise ValueError(f"Deshacer no recuperó el original en {name}")

    sleep(2)  # Esperar el tema de la referencia en un perfil recién creado.
    for width in (4, 1, 2, 3, 5, 6, 7, 8):
        choose("End" if width == 4 else str(width))
        insert(str(width))
    choose("3", "Down")
    insert("tabs")
    actions()
    xd("key", "--delay", 125, "Up", "Return")
    sleep(0.5)
    states["trim"] = save_changed(screen, path, "trim")
    validate_status(states)
    (out / "states.json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n", "utf8")
    if save_changed(screen, path, "trim", "ctrl+z") != content:
        raise ValueError("El recorte no se deshizo en un paso")


def focus_editor(screen):
    deadline = monotonic() + 8
    while screen.focused() and not screen.title().startswith("a.txt") and monotonic() < deadline:
        xd("mousemove", 94, 129, "click", 1)
        sleep(0.8)
    check_document(screen, "inicio")
    xd("mousemove", 508, 127, "click", 1, "mousemove", 110, 114)


def shift_delete(screen, out, content):
    focus_editor(screen)
    path = out / "project/a.txt"
    states = {}
    cases = {
        "first": ["Right"],
        "middle": ["Down", "Right"],
        "empty": ["Down", "Down"],
        "last": ["Down", "Down", "Down", "Right"],
        "selection": ["End", "shift+Left"],
        "multi": ["End", "shift+Right", "shift+Right"],
    }
    for name, keys in cases.items():
        screen.seed(b"BASE")
        sleep(0.3)
        cut = save_changed(screen, path, name, "ctrl+Home", *keys, "shift+Delete")
        sleep(0.3)
        value = screen.clipboard()
        undo = save_changed(screen, path, name, "ctrl+z")
        if undo != content or screen.clipboard() != value:
            raise ValueError(f"Deshacer no restauró el archivo o alteró el portapapeles en {name}")
        states[name] = dict(text=cut, clipboard=value)
    (out / "states.json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n", "utf8")


def enter(screen, out, content):
    cases = {
        "end": ["Down", "End"],
        "middle": ["Down", "End", *(["Left"] * 4)],
        "start": ["Down"],
        "prefix": ["Down", "Right", "Right"],
        "tabs": ["Down", "Down", "End"],
        "mixed": [*(["Down"] * 3), "End"],
        "partial": [*(["Down"] * 4), "End"],
        "blank": [*(["Down"] * 5), "End"],
        "selection": ["Down", "End", *(["shift+Left"] * 3)],
    }
    insert_and_mark(screen, out, content, {name: [*keys, "Return"] for name, keys in cases.items()})


def insert_and_mark(screen, out, content, cases, *, commands=None, rapid_save=False):
    focus_editor(screen)
    path = out / "project/a.txt"
    states = {}
    for name, keys in cases.items():
        # La marca distingue la sangría insertada del sufijo ya existente.
        if commands:
            xd("key", "--delay", 92, "ctrl+Home", *keys[:-1], "F1")
            sleep(0.5)
            xd("type", "--delay", 25, commands[keys[-1]])
            sleep(0.6)
            split = save_changed(screen, path, name, "Return", delay=1 if rapid_save else 92)
        else:
            split = save_changed(screen, path, name, "ctrl+Home", *keys)
        marked = save_changed(screen, path, name, "x")
        undo = save_changed(screen, path, name, "ctrl+z")
        restored = save_changed(screen, path, name, "ctrl+z")
        if undo != split or restored != content:
            raise ValueError(f"No se restauraron los dos estados en {name}")
        states[name] = dict(split=split, marked=marked)
    (out / "states.json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n", "utf8")


def convert(screen, out, content):
    states = {}
    path = out / "project/a.txt"

    def copy_selection():
        screen.seed(b"sin copiar")
        xd("key", "ctrl+c")
        deadline = monotonic() + 3
        while True:
            sleep(0.1)
            value = screen.clipboard()
            if value != "sin copiar" or monotonic() >= deadline:
                return value

    def step(name, *keys):
        text = save_changed(screen, path, name, *keys)
        states[name] = dict(text=text, clipboard=copy_selection())

    def command(name):
        xd("key", "F1")
        sleep(0.4)
        xd("type", "--delay", 25, "Convert Indentation to " + name)
        sleep(0.6)
        step(name, "Return")

    # Al abrir el proyecto en frío el editor puede recibir el foco más tarde.
    # Verificar la selección de partida antes de mandar el primer comando.
    deadline = monotonic() + 8
    while monotonic() < deadline:
        if not screen.focused():
            raise ValueError("La ventana perdió el foco antes de seleccionar")
        if not screen.title().startswith("a.txt"):
            xd("mousemove", 94, 129, "click", 1)
            sleep(0.8)
        else:
            xd("mousemove", 508, 127, "click", 1, "mousemove", 110, 114)
            xd("key", "--delay", 92, "ctrl+Home", "Down", "End", *(["shift+Left"] * 5))
            if copy_selection() == "dos\t🌍":
                break
        sleep(0.2)
    else:
        raise ValueError("No se pudo preparar la selección inicial")
    command("Spaces")
    step("undo", "ctrl+z")
    step("redo", "ctrl+y")
    command("Tabs")
    step("spaces_again", "ctrl+z")
    step("restore", "ctrl+z")
    (out / "states.json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n", "utf8")
    if any(state["clipboard"] != "dos\t🌍" for state in states.values()):
        raise ValueError("Cambió la selección durante la conversión")
    if states["restore"]["text"] != content:
        raise ValueError("No se restauraron los bytes originales")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("code", "qt", "vrs"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--container", action="store_true", help="Solo en contenedor aislado")
    parser.add_argument("--wayland", action="store_true", help="Sway anidado sobre Xvfb")
    parser.add_argument("--rapid-save", action="store_true", help="Enviar Ctrl+S justo tras confirmar F1")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--shift-delete", action="store_true", help="Cortar con Mayús+Supr")
    mode.add_argument("--line-palette", action="store_true", help="Insertar líneas mediante la paleta")
    mode.add_argument("--insert-lines", action="store_true", help="Insertar línea encima o debajo")
    mode.add_argument("--enter", action="store_true", help="Continuar sangría al pulsar Intro")
    mode.add_argument("--convert", action="store_true", help="Convertir la sangría del archivo")
    mode.add_argument("--status", action="store_true", help="Elegir la sangría desde la barra de estado")
    mode.add_argument("--spaces", action="store_true", help="Sangría de dos espacios")
    mode.add_argument("--paste-lines", action="store_true", help="Cortar y pegar líneas")
    mode.add_argument("--copy-lines", action="store_true", help="Copiar sin selección")
    args = parser.parse_args()
    if args.rapid_save and not args.line_palette:
        parser.error("--rapid-save requiere --line-palette")
    if os.getenv("VRS_PRIVATE_XVFB") != "1" or not os.getenv("XAUTHORITY"):
        parser.error("Se requiere un servidor Xvfb privado")
    if args.app == "code" and verify(args.binary.resolve().parent / "resources/app") != json.loads(
        Path(__file__).with_name("builtin-linux.json").read_text("utf8")
    ):
        raise ValueError("Referencia de Linux distinta")
    if args.status and args.app == "vrs":
        parser.error("El selector de sangría requiere Code o Qt")
    content = COPY_LINES if args.copy_lines else ORIGINAL
    if args.status:
        content = STATUS
    if args.shift_delete:
        content = CUT
    if args.insert_lines or args.line_palette:
        content = INSERT_LINES
    if args.enter:
        content = ENTER
    if args.convert:
        content = MIXED
    if args.spaces:
        content = SPACES
    if args.paste_lines:
        content = paste.ORIGINAL
    if args.wayland:
        from sway_flow import capture
    else:
        from x11 import capture
    capture(
        args,
        partial(setup, content=content),
        partial(exercise, args=args, content=content),
    )
    print(args.app, digest(args.binary), digest(args.output / "states.json"))


if __name__ == "__main__":
    main()
