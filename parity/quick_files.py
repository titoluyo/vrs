"""P04. Abrir por abreviatura en un proyecto temporal y comprobar el contenido."""

import argparse
from functools import partial
import json
import os
from pathlib import Path
from time import monotonic, sleep

from fixture import digest, files, verify
from x11 import X11, xd

SAMPLES = {
    "src/quick_open.rs": "quick",
    "tools/QueryBitmapParser.rs": "parser",
    "docs/log-view.ts": "log",
    "src/cafe\u0301-loader.rs": "loader",
    "tools/scope.rs": "scope",
    "docs/aa-scope.rs": "prefixed",
}
QUERIES = {
    "qbp": "tools/QueryBitmapParser.rs",
    "qoprs": "src/quick_open.rs",
    "lvt": "docs/log-view.ts",
    "src/qo": "src/quick_open.rs",
    "cldr": "src/cafe\u0301-loader.rs",
    "scope.rs": "tools/scope.rs",
}


PATH_QUERIES = {
    "scope.rs": "src/quick_open.rs",
    "tqbp": "tools/QueryBitmapParser.rs",
    "dlvt": "docs/log-view.ts",
    "scldr": "src/cafe\u0301-loader.rs",
    "sqop": "src/quick_open.rs",
}


def validate(states, queries=QUERIES):
    for (query, path), state in zip(queries.items(), states, strict=True):
        if (state["query"] != query or not state["focus"]
                or not state["title"].startswith(Path(path).name + " ")
                or state["clipboard"] != SAMPLES[path]):
            raise ValueError(f"Se esperaba {path} al buscar {query}. Se obtuvo {state}")


def setup(root):
    for relative, label in SAMPLES.items():
        path = root / relative
        path.parent.mkdir(exist_ok=True)
        path.write_text(label, "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def exercise(code, window, pid, out, *, paths):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    queries = PATH_QUERIES if paths else QUERIES
    result = []
    for index, (query, path) in enumerate(queries.items()):
        screen.seed(query.encode())
        sleep(0.2)
        xd("key", "ctrl+p")
        sleep(0.5)
        xd("key", "ctrl+v")
        # Code puede conservar la lista de recientes mientras filtra en segundo plano.
        sleep(2.5 if code and paths else 0.95)
        screen.capture(out / f"filter-{index}.png")
        if paths and query == "scope.rs":
            xd("key", "--delay", 120, "Down", "Down")
            sleep(0.3)
            screen.capture(out / "third.png")
        xd("key", "Return")
        # El título de Electron puede cambiar después de mostrar el editor.
        deadline = monotonic() + 4
        while not screen.title().startswith(Path(path).name + " ") and monotonic() < deadline:
            sleep(0.1)
        sleep(0.3)
        xd("key", "Escape")
        sleep(0.25)
        xd("key", "--delay", 100, "ctrl+Home", "shift+End", "ctrl+c")
        sleep(0.4)
        result.append(dict(query=query, title=screen.title(), focus=screen.focused(),
                           clipboard=screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
    print([r["clipboard"] for r in result])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("code", "qt", "vrs"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--container", action="store_true", help="Solo en un contenedor aislado")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--forget", action="store_true", help="Quitar archivos de recientes")
    mode.add_argument("--cycle", action="store_true", help="Recorrer archivos recientes con Ctrl+P")
    mode.add_argument("--side", action="store_true", help="Abrir en otro grupo")
    mode.add_argument("--tab-hover", action="store_true", help="Comprobar el cierre al pasar el puntero")
    mode.add_argument("--tab-keys", action="store_true", help="Recorrer pestañas con el teclado")
    mode.add_argument("--tab-order", action="store_true", help="Abrir pestañas junto a la activa")
    mode.add_argument("--tabs", action="store_true", help="Distinguir pestañas con el mismo nombre")
    mode.add_argument("--primary", action="store_true", help="Mover, cerrar y enfocar la barra principal")
    mode.add_argument("--secondary", action="store_true", help="Alternar la barra secundaria")
    mode.add_argument("--paths", action="store_true", help="Combinar carpeta y nombre")
    mode.add_argument("--location", action="store_true", help="Abrir en una línea y columna")
    mode.add_argument("--palette-hover", action="store_true", help="Consultar el atajo bajo el puntero quieto")
    mode.add_argument("--line-bindings", action="store_true", help="Consultar los atajos de inserción de líneas")
    mode.add_argument("--palette", action="store_true", help="Consultar atajos desde la paleta")
    mode.add_argument("--words", action="store_true", help="Seleccionar y borrar por palabra")
    mode.add_argument("--drag-scroll", action="store_true", help="Arrastrar fuera del editor")
    mode.add_argument("--selected-spaces", action="store_true", help="Ver espacios y tabuladores seleccionados")
    mode.add_argument("--selection-focus", action="store_true", help="Conservar la selección al enfocar la barra lateral")
    mode.add_argument("--line-numbers", action="store_true", help="Seleccionar desde los números de línea")
    mode.add_argument("--mouse-words", action="store_true", help="Seleccionar palabras con el ratón")
    mode.add_argument("--split-scroll", action="store_true", help="Dividir con el cursor fuera de pantalla")
    mode.add_argument("--track", action="store_true", help="Saltar y arrastrar la barra del editor")
    mode.add_argument("--columns", action="store_true", help="Redimensionar las barras laterales")
    mode.add_argument("--shortcut-size", action="store_true", help="Maximizar y restaurar los atajos")
    mode.add_argument("--order", action="store_true", help="Ordenar y limpiar la búsqueda de atajos")
    mode.add_argument("--record", action="store_true", help="Capturar combinaciones en la tabla de atajos")
    args = parser.parse_args()
    if args.app == "vrs" and not (args.tab_order or args.tab_keys):
        parser.error("La interfaz de recuperación solo se mide con --tab-order o --tab-keys")
    if os.getenv("VRS_PRIVATE_XVFB") != "1" or not os.getenv("XAUTHORITY"):
        parser.error("Se requiere un servidor Xvfb privado")
    if args.app == "code" and verify(args.binary.resolve().parent / "resources/app") != json.loads(
        Path(__file__).with_name("builtin-linux.json").read_text("utf8")
    ):
        parser.error("Referencia de Linux distinta")
    if args.wayland:
        from sway_flow import capture
    else:
        from x11 import capture
    if args.forget:
        import quick_forget
        capture(args, quick_forget.setup, quick_forget.exercise)
        check = quick_forget.validate
    elif args.cycle:
        import quick_cycle
        capture(args, quick_cycle.setup, quick_cycle.exercise)
        check = quick_cycle.validate
    elif args.drag_scroll:
        import drag_scroll
        capture(args, drag_scroll.setup, drag_scroll.exercise)
        check = drag_scroll.validate
    elif args.selection_focus:
        import selection_focus
        import selected_spaces
        capture(args, selected_spaces.setup, selection_focus.exercise)
        selection_focus.validate_backgrounds({
            step: selection_focus.backgrounds(args.output / f"{step}.png")
            for step, _ in selection_focus.STEPS
        })
        check = selection_focus.validate
    elif args.selected_spaces:
        import selected_spaces
        capture(args, selected_spaces.setup, selected_spaces.exercise)
        selected_spaces.validate_marks(args.output)
        check = selected_spaces.validate
    elif args.line_numbers:
        import line_numbers
        capture(args, line_numbers.setup, line_numbers.exercise)
        check = line_numbers.validate
    elif args.mouse_words:
        import mouse_words
        capture(args, mouse_words.setup, mouse_words.exercise)
        check = mouse_words.validate
    elif args.words:
        import words
        capture(args, words.setup, words.exercise)
        check = words.validate
    elif args.track or args.split_scroll:
        import scroll_track
        capture(args, None, partial(scroll_track.exercise, split=args.split_scroll))
        check = scroll_track.validate_split if args.split_scroll else scroll_track.validate
    elif args.columns:
        import column_widths
        capture(args, None, column_widths.exercise)
        check = column_widths.validate
    elif args.shortcut_size:
        import palette_shortcut
        import shortcut_size
        capture(args, palette_shortcut.setup, shortcut_size.exercise)
        check = shortcut_size.validate
    elif args.order:
        import palette_shortcut
        import order_shortcut
        capture(args, palette_shortcut.setup, order_shortcut.exercise)
        check = partial(order_shortcut.validate, code=args.app == "code")
    elif args.record:
        import palette_shortcut
        import record_shortcut
        capture(args, palette_shortcut.setup, record_shortcut.exercise)
        check = record_shortcut.validate
    elif args.palette or args.palette_hover or args.line_bindings:
        import palette_shortcut
        cases = palette_shortcut.CASES
        if args.palette_hover:
            cases = palette_shortcut.STATIONARY
        if args.line_bindings:
            cases = palette_shortcut.INSERT_LINES
        run = partial(palette_shortcut.exercise, stationary=args.palette_hover, cases=cases)
        capture(args, palette_shortcut.setup, run)
        check = partial(palette_shortcut.validate, cases=cases)
    elif args.location:
        import quick_location
        capture(args, quick_location.setup, quick_location.exercise)
        check = quick_location.validate
    elif args.primary:
        import primary
        capture(args, None, primary.exercise)
        check = primary.validate
    elif args.secondary:
        import secondary
        capture(args, None, secondary.exercise)
        check = secondary.validate
    elif args.tab_hover:
        import tab_hover
        import tab_order
        capture(args, tab_order.setup, tab_hover.exercise)
        check = tab_hover.validate
    elif args.tab_order or args.tab_keys:
        import tab_keys
        import tab_order
        probe = tab_keys if args.tab_keys else tab_order
        capture(args, tab_order.setup, partial(probe.exercise, egui=args.app == "vrs"))
        check = probe.validate
    elif args.tabs:
        import tab_labels
        capture(args, tab_labels.setup, tab_labels.exercise)
        check = tab_labels.validate
    elif args.side:
        import quick_side
        capture(args, quick_side.setup, quick_side.exercise)
        check = quick_side.validate
    else:
        queries = PATH_QUERIES if args.paths else QUERIES
        capture(args, setup, partial(exercise, paths=args.paths))
        check = partial(validate, queries=queries)
    print(digest(args.binary), digest(args.output / "states.json"))
    check(json.loads((args.output / "states.json").read_text("utf8")))


if __name__ == "__main__":
    main()
