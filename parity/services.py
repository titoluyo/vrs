"""Ejercita las dos ventanas con el mismo proyecto desechable y el tema Aurora."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from time import sleep

from PIL import ImageGrab
from fixture import digest, files
from x11 import capture, xd


def setup(root):
    (root / "src/main.rs").write_bytes(b"fn main() {\r\n    \r\n}\r\n")
    (root / "src/lib.rs").write_bytes("pub fn saludo() { /* 🌍 */ }\n".encode())
    (root.parent / "initial.json").write_text(json.dumps(files(root), indent=2), "utf8")


def scenario(qt, window, out):
    root = out / "project"
    initial = json.loads((out / "initial.json").read_text("utf8"))
    steps = []

    def key(*keys):
        xd("key", "--delay", 85, *keys)
        sleep(0.35)

    def snap(name):
        sleep(0.55)
        ImageGrab.grab(
            bbox=(0, 0, 1280, 800), xdisplay=os.environ["DISPLAY"]
        ).save(out / (name + ".png"))
        steps.append(dict(step=name, title=xd("getwindowname", window), files=files(root)))

    key("ctrl+p")
    key("m", "a", "i", "n", "period", "r", "s")
    key("Return")
    key("ctrl+Home", "Down", "End")
    key("h", "o", "l", "a", "Tab")
    snap("snippet")
    key("ctrl+s")
    expected = 'fn main() {\r\n    println!("Hola 🌍");\r\n}\r\n'.encode()
    main = root / "src/main.rs"
    if main.read_bytes() != expected:
        raise AssertionError(main.read_bytes())
    initial["src/main.rs"] = digest(main)
    key("ctrl+shift+f")
    key("s", "a", "l", "u", "d", "o")
    if not qt:
        key("Return")
    snap("search")
    if qt:
        key("Return")
    else:
        xd("mousemove", 115, 176, "click", 1)
    snap("result")
    key("ctrl+c")
    clipboard = subprocess.check_output(["xclip", "-selection", "clipboard", "-o"], timeout=5)
    if clipboard != b"saludo":
        raise AssertionError(clipboard)
    key("Escape")
    key("ctrl+shift+x")
    snap("extensions")
    if files(root) != initial:
        raise AssertionError("Cambios inesperados en el proyecto")
    (out / "steps.json").write_text(json.dumps(steps, indent=2, ensure_ascii=False), "utf8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("app", choices=["qt", "vrs"])
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--private", action="store_true")
    args = parser.parse_args()
    if args.private:
        if not os.environ.get("VRS_PRIVATE_XVFB") or not os.environ.get("XAUTHORITY"):
            parser.error("Se requiere la pantalla privada")
        theme = Path(__file__).resolve().parents[1] / "examples/aurora"
        capture(
            args,
            setup,
            lambda _, window, pid, out: scenario(args.app == "qt", window, out),
            arguments=("--extension", theme),
        )
    else:
        subprocess.run(
            ["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96",
             sys.executable, __file__, *sys.argv[1:], "--private"],
            check=True, env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
        )


if __name__ == "__main__":
    main()
