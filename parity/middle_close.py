"""P02 y P03. Cierre de pestañas con el botón central en un escritorio privado."""

import argparse
from functools import partial
import json
import os
from pathlib import Path
from time import monotonic, sleep

import tab_clip
from fixture import digest, files, verify
from x11 import X11, xd


EXPECTED = [
    ("a", "a.txt", None),
    ("b", "b.txt", None),
    ("c", "c.txt", None),
    ("pressed", "c.txt", None),
    ("background", "c.txt", "tercero"),
    ("recent", "a.txt", "001 café e\u0301 🌍"),
    ("active", "c.txt", "tercero"),
    ("last", "c.txt", "tercero"),
]


def setup(root):
    (root / "src/c.txt").write_text("tercero", "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def exercise(code, window, pid, out, *, egui):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    first, second = (382, 466) if egui else (403, 492)
    results = []

    def record(step, copy=False):
        # El título de Code puede actualizarse después de cambiar el editor.
        if step in ("a", "b", "c", "recent", "active"):
            document = EXPECTED[len(results)][1]
            deadline = monotonic() + 5
            while not screen.title().startswith(document + " ") and monotonic() < deadline:
                sleep(0.1)
        sleep(0.1 if step == "pressed" else 0.55)
        screen.capture(out / f"{step}.png")
        state = dict(step=step, title=screen.title(), focus=screen.focused())
        if copy:
            screen.seed(b"BASE")
            sleep(0.2)
            xd("key", "--delay", 100, "ctrl+Home", "shift+End", "ctrl+c")
            sleep(0.4)
            state["clipboard"] = screen.clipboard()
        results.append(state)

    def open_tab(row, label):
        xd("mousemove", 94, row, "click", "--repeat", 2, "--delay", 85, 1)
        record(label)

    open_tab(129, "a")
    open_tab(151, "b")
    xd("mousemove", 92, 107, "click", 1)
    sleep(0.6)
    xd("mousemove", 120, 129, "click", "--repeat", 2, "--delay", 85, 1)
    record("c")
    xd("mousemove", second, 53, "mousedown", 2)
    try:
        record("pressed")
    finally:
        xd("mouseup", 2)
    record("background", True)
    xd("key", "--delay", 100, "ctrl+Tab")
    record("recent", True)
    xd("mousemove", first, 53, "click", 2)
    record("active", True)
    xd("key", "--delay", 100, "ctrl+Tab")
    record("last", True)
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(results, indent=2) + "\n", "utf8")


def validate(states):
    for state, (step, document, text) in zip(states, EXPECTED, strict=True):
        if (state["step"] != step or not state["focus"]
                or not state["title"].startswith(document + " ")
                or state.get("clipboard") != text):
            raise ValueError(f"Se esperaba {document} en {step}. Se obtuvo {state}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("code", "qt", "vrs"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--container", action="store_true", help="Solo en un contenedor aislado")
    parser.add_argument("--release", choices=tab_clip.RELEASE,
                        help="Probar el borde de la barra de pestañas de Qt")
    args = parser.parse_args()
    if args.release and args.app != "qt":
        parser.error("El ensayo de las flechas de la barra requiere Qt")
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
    if args.release:
        capture(args, tab_clip.setup, partial(tab_clip.exercise, release=args.release))
        check = partial(tab_clip.validate, release=args.release)
    else:
        capture(args, setup, partial(exercise, egui=args.app == "vrs"))
        check = validate
    states = json.loads((args.output / "states.json").read_bytes())
    check(states)
    print(digest(args.binary), [state["title"] for state in states])


if __name__ == "__main__":
    main()
