"""P05 y P06 en Xvfb privado. Posición, selección y salto desde el estado."""

import argparse
import json
import os
from pathlib import Path
from time import sleep

from PIL import ImageGrab

from fixture import digest, files, verify
from x11 import X11, capture, xd

CONTENT = "a\tb e\u0301 🌍月🧑‍💻\r\nabc\r\n"
MOVES = {
    "start": ["ctrl+Home"],
    "tab": ["Right", "Right"],
    "accent": ["Right", "Right", "shift+Right"],
    "emoji": ["Right", "Right", "shift+Right"],
    "end": ["End"],
    "line": ["Home", "shift+End"],
    "multi": ["shift+Right"],
    "all": ["ctrl+a"],
    "reverse": ["ctrl+End", "ctrl+shift+Home"],
}


def setup(root):
    (root / "a.txt").write_bytes(CONTENT.encode())


def check(result):
    expected = dict.fromkeys(MOVES, "BASE")
    expected.update(cancel="BASE", jump="abc")
    if result["clipboard"] != expected:
        raise ValueError("La cancelación o el salto modificó el portapapeles inesperadamente")
    if result["captures"].keys() != expected.keys():
        raise ValueError("Faltan capturas del recorrido")


def exercise(code, window, pid, out):
    del code, pid
    screen = X11(window)
    screen.seed()
    xd("mousemove", 94, 129, "click", 1)
    sleep(0.9)
    xd("mousemove", 508, 127, "click", 1, "mousemove", 110, 114)
    sleep(0.35)
    states = {}

    def key(*keys):
        xd("key", "--delay", 84, *keys)
        sleep(0.5)

    def snap(step):
        if not screen.focused() or not screen.title().startswith("a.txt"):
            raise ValueError(f"Foco o documento inesperado en {step}")
        ImageGrab.grab(bbox=(670, 768, 1280, 800), xdisplay=os.environ["DISPLAY"]).save(
            out / (step + ".png")
        )
        states[step] = screen.clipboard()

    def go():
        xd("mousemove", 920, 784, "click", 1, "mousemove", 111, 116)
        sleep(0.55)

    for name, keys in MOVES.items():
        key(*keys)
        snap(name)
    go()
    key("Escape")
    key("ctrl+c")
    snap("cancel")
    key("Return")
    key("2", "Return")
    key("shift+End", "ctrl+c")
    snap("jump")
    (out / "observed.json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n", "utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("code", "qt"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--container", action="store_true", help="Solo en contenedor aislado")
    args = parser.parse_args()
    if os.getenv("VRS_PRIVATE_XVFB") != "1" or not os.getenv("XAUTHORITY"):
        parser.error("Se requiere un servidor Xvfb privado")
    if args.app == "code" and verify(args.binary.resolve().parent / "resources/app") != json.loads(
        Path(__file__).with_name("builtin-linux.json").read_text("utf8")
    ):
        raise ValueError("Referencia de Linux distinta")
    capture(args, setup, exercise)
    out = args.output
    if (out / "project/a.txt").read_bytes() != CONTENT.encode():
        raise ValueError("El salto alteró el archivo")
    result = dict(
        binary=digest(args.binary),
        project=files(out / "project"),
        clipboard=json.loads((out / "observed.json").read_text("utf8")),
        captures={path.stem: digest(path) for path in sorted(out.glob("*.png"))},
    )
    (out / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
    check(result)


if __name__ == "__main__":
    main()
