"""Comparar el área de edición después de acortar la única fila y tras reabrirla."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from time import sleep

from PIL import Image, ImageChops

from compare import changed_pixels
from fixture import digest
from transition import window
from varied import session
from x11 import X11, process, wait, xd


def trial(binary, output, wayland):
    output.mkdir(parents=True)
    with session(binary, wayland) as (path, cmd, env, compositor):
        path.write_bytes("abc café e\u0301 東京 🌍 ".encode() * 620)
        for step in ("saved", "reopened"):
            with process([*cmd, path], env, output / f"{step}.log") as proc:
                screen = compositor
                if screen:
                    wait(proc, lambda: "a.txt" in screen.title(), "ventana Wayland", 0.05)
                else:
                    w = wait(proc, window, "ventana X11", 0.05)
                    xd("windowsize", w, 1280, 800, "windowmove", w, 0, 0, "windowfocus", w)
                    screen = X11(w)
                sleep(0.6)
                if not screen.focused():
                    raise ValueError("El editor perdió el foco")
                if step == "saved":
                    xd("key", "--delay", 150, "End", "ctrl+a", "x", "ctrl+s")
                    wait(proc, lambda: path.exists() and path.read_bytes() == b"x", "guardado", 0.05)
                xd("key", "ctrl+Home")
                sleep(0.8)
                screen.capture(output / f"{step}.png")
                xd("key", "ctrl+shift+w")
                if proc.wait(timeout=10) or path.read_bytes() != b"x":
                    raise ValueError("Cierre o contenido inesperado")
    return compare_frames(output, output / "diff.png")


def compare_frames(output, difference=None):
    with Image.open(output / "saved.png") as saved, Image.open(output / "reopened.png") as reopened:
        if saved.size != (1280, 800) or reopened.size != saved.size:
            raise ValueError("Tamaño de captura inesperado")
        diff = ImageChops.difference(saved.convert("RGB"), reopened.convert("RGB"))
        if difference:
            diff.save(difference)
        bounds = diff.getbbox()
        return {"bounds": list(bounds) if bounds else None, "different_pixels": changed_pixels(diff)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not (os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY")):
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96",
                        sys.executable, *sys.argv], env=dict(os.environ, VRS_PRIVATE_XVFB="1"), check=True)
        return
    args.output.mkdir(parents=True)
    results = {"binary": digest(args.binary)}
    for profile in ("x11", "wayland"):
        results[profile] = trial(args.binary, args.output / profile, profile == "wayland")
    (args.output / "report.json").write_text(json.dumps(results, indent=2) + "\n", "utf8")
    print(results)


if __name__ == "__main__":
    main()
