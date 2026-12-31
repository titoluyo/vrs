"""P01, P02 y P04 en Linux. Alternar la vista lateral mediante iconos, atajos o paleta."""

import argparse
import json
import os
from pathlib import Path

from fixture import digest, verify
from probe import replay, report
from x11 import X11


def click(y):
    return ("mousemove", 26, y, "click", 1, "mousemove", 1250, 775)


TOGGLE = ("key", "ctrl+b")
STEPS = {
    "open": ("mousemove", 100, 129, "click", 1, "mousemove", 1250, 775),
    "hide-files": click(57),
    "show-files": click(57),
    "search": click(101),
    "type": ("key", "--delay", 80, "t", "e", "x"),
    "key-hide-search": TOGGLE,
    "key-show-search": TOGGLE,
    "hide-search": click(101),
    "show-search": click(101),
    "extensions": click(233),
    "key-hide-extensions": TOGGLE,
    "key-show-extensions": TOGGLE,
    "hide-extensions": click(233),
    "show-extensions": click(233),
    "files": click(57),
    "hide": TOGGLE,
    "restore": TOGGLE,
}


SHOW_FILES = ("key", "ctrl+shift+e")
EXPLORER_STEPS = {
    "open": STEPS["open"],
    "editor": ("mousemove", 510, 145, "click", 1, "mousemove", 1250, 775),
    "files": SHOW_FILES,
    "repeat": SHOW_FILES,
    "hidden": TOGGLE,
    "reveal": SHOW_FILES,
    "search": STEPS["search"],
    "from-search": SHOW_FILES,
    "extensions": ("key", "ctrl+shift+x"),
    "from-extensions": SHOW_FILES,
    "back": SHOW_FILES,
}


PALETTE = ("key", "ctrl+shift+p")
PALETTE_STEPS = {
    "open": STEPS["open"],
    "editor": EXPLORER_STEPS["editor"],
    "palette": PALETTE,
    "initials": ("key", "--delay", 80, "t", "p", "s", "b", "v"),
    "hide": ("key", "Return"),
    "escape": ("key", "Escape"),
    "recent": PALETTE,
    "restore": ("key", "Return"),
}


def check_document(image, title):
    if image.size != (1280, 800) or not title.startswith(("a.txt — ", "a.txt - ")):
        raise ValueError(f"Ventana o archivo inesperado · {image.size} · {title}")


def observe_palette(image, title):
    check_document(image, title)
    field = image.getpixel((537, 23))[:3]
    # Al abrir, VS Code puede mostrar el tema de arranque antes del configurado.
    # Reconocerlo solo con el archivo seleccionado y el árbol en su posición.
    if (field == (69, 69, 69) and image.getpixel((181, 65))[:3] == (37, 37, 38)
            and image.getpixel((93, 129))[:3] == (4, 57, 94)):
        return dict(visible=True, palette=False)
    if field not in ((24, 24, 24), (35, 35, 35), (49, 49, 49)):
        raise ValueError(f"Campo de paleta indeterminado · {field}")
    return dict(visible=sidebar_state(image)["visible"], palette=field == (49, 49, 49))


def observe(image, title):
    check_document(image, title)
    return sidebar_state(image)


def sidebar_state(image):
    # El fondo de cada botón y la barra de pestañas se miden por separado.
    positions = {"files": 46, "search": 89, "extensions": 221}
    active = []
    for name, y in positions.items():
        color = image.getpixel((13, y))[:3]
        if color in ((51, 51, 51), (53, 53, 53)):
            active.append(name)
        elif color != (24, 24, 24):
            raise ValueError(f"Color inesperado en {name} · {color}")
    tabs = image.getpixel((181, 65))[:3]
    if tabs not in ((43, 43, 43), (24, 24, 24), (0, 120, 212), (73, 73, 73)):
        raise ValueError(f"Posición de las pestañas indeterminada · {tabs}")
    return dict(active=active, visible=tabs != (43, 43, 43),
                tree_focus=image.getpixel((93, 129))[:3] == (4, 57, 94))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=["code", "qt"])
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--container", action="store_true", help="Solo en contenedores aislados")
    parser.add_argument("--wayland", action="store_true")
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument("--palette", action="store_true", help="Buscar por iniciales y repetir con Enter")
    variant.add_argument("--explorer", action="store_true", help="Alternar el foco con Ctrl+Mayús+E")
    parser.add_argument("--settle-ms", type=int, choices=[650, 1500], default=650,
                        help="Tiempo entre la acción y la captura")
    args = parser.parse_args()
    steps = PALETTE_STEPS if args.palette else EXPLORER_STEPS if args.explorer else STEPS
    if os.getenv("VRS_PRIVATE_XVFB") != "1" or not os.getenv("XAUTHORITY"):
        parser.error("Se requiere un servidor Xvfb privado")
    if args.app == "code" and verify(args.binary.resolve().parent / "resources/app") != json.loads(
        Path(__file__).with_name("builtin-linux.json").read_bytes()
    ):
        parser.error("La referencia de Linux difiere")
    if args.wayland:
        from sway_flow import capture
    else:
        from x11 import capture

    def exercise(code, window, pid, out):
        replay(window if args.wayland else X11(window), out, steps, first_title="a.txt ",
               settle=args.settle_ms / 1000)

    capture(args, measure=exercise)
    result = report(args.output, digest(args.binary), steps, observe_palette if args.palette else observe)
    (args.output / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")


if __name__ == "__main__":
    main()
