"""Compara en Xvfb el contraste de una selección al cambiar de grupo."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import sleep

from PIL import ImageGrab

from fixture import LOCK, digest, files, verify
from transition import configure, launch, wait, window
from two_windows import focus, keys, reader
from x11 import xd

THEME = Path(__file__).resolve().with_name("contrast")
LINE = "Texto seleccionado café 123"


def trial(args, base):
    app = args.app
    binary = args.binary.resolve()
    path, cmd, env = configure(base / "sample", app, binary, "base", args.container)
    if app == "code":
        shutil.copytree(THEME, base / "sample/addons/vrs.contrast-1.0.0")
        (base / "sample/profile/User/settings.json").write_text(
            json.dumps({**LOCK["settings"], "workbench.colorTheme": "VRS Contrast"}),
            "utf8",
        )
    else:
        cmd += ["--extension", THEME]
    path.write_bytes((LINE + "\r\nOtra línea\r\n").encode())
    before = digest(path)
    with launch(cmd + [path], env) as (proc, _tree):
        win = wait(proc, window, "ventana", 0.05)
        xd("windowsize", win, 1280, 800, "windowmove", win, 0, 0, "mousemove", 640, 320)
        focus(win)
        sleep(3 if app == "code" else 0.4)
        keys("ctrl+Home")
        for step, sequence in [
            ("line", ()),
            ("active", ("shift+End",)),
            ("split", ("ctrl+backslash", "ctrl+Home", "Down")),
            ("restored", ("ctrl+1",)),
        ]:
            if sequence:
                keys(*sequence)
            sleep(0.45)
            if xd("getwindowfocus") != win:
                raise RuntimeError("Foco fuera de la ventana")
            ImageGrab.grab(
                bbox=(50, 86, 1150, 150), xdisplay=os.environ["DISPLAY"]
            ).save(args.output / (step + ".png"))
        keys("ctrl+c")
        selection = reader("clipboard")
        if selection != LINE or digest(path) != before:
            raise ValueError("Cambió la selección o el archivo")
        return dict(
            app=app,
            binary=digest(binary),
            theme=files(THEME),
            text=selection,
            file=before,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("code", "qt"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--container", action="store_true", help="Solo dentro de un contenedor aislado"
    )
    args = parser.parse_args()
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        with TemporaryDirectory() as tmp:
            report = trial(args, Path(tmp))
        (args.output / "run.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", "utf8"
        )
        return
    if args.app == "code" and verify(
        args.binary.parent / "resources/app"
    ) != json.loads(Path(__file__).with_name("builtin-linux.json").read_text("utf8")):
        raise ValueError("Versión de referencia distinta")
    args.output.mkdir(parents=True, exist_ok=False)
    sp.run(
        [
            "xvfb-run",
            "-a",
            "-s",
            "-screen 0 1440x960x24 -dpi 96",
            sys.executable,
            *sys.argv,
        ],
        env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
        timeout=90,
        check=True,
    )


if __name__ == "__main__":
    main()
