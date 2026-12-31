"""Arrastre de archivos desde otro proceso hacia un editor con cambios pendientes."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import sleep

from PIL import ImageGrab
from fixture import digest, files, verify
from two_windows import focus, keys, open_window
from x11 import xd


def drag(source, paths):
    with sp.Popen(
        [source, *paths], env=dict(os.environ, QT_QPA_PLATFORM="xcb")
    ) as process:
        try:
            xd("search", "--sync", "--onlyvisible", "--name", "^VRS drop source$")
            sleep(0.25)
            xd("mousemove", 1360, 345, "mousedown", 1)
            try:
                for x in (1340, 1320, 1280, 1240, 1040, 990, 920, 870, 780, 700, 685):
                    xd("mousemove", x, 350)
                    sleep(0.075)
                sleep(0.45)
            finally:
                xd("mouseup", 1)
            if process.wait(timeout=8) != 0:
                raise RuntimeError("El origen no confirmó la copia")
        finally:
            if process.poll() is None:
                process.terminate()


def trial(args):
    app = args.app
    report = dict(
        app=app, sha256=digest(args.binary), sender=digest(args.source), steps=[]
    )
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        if args.weston:
            import drop_wayland

            original, transfer = drop_wayland.setup(args, stack, Path(tmp) / "out")
            report["protocol"] = "wl_data_device"
        else:
            window, original = open_window(
                stack,
                Path(tmp) / "out",
                "start",
                app,
                args.binary.resolve(),
                args.container,
                b"123\r\n",
            )

            def transfer(index, items):
                drag(args.source.resolve(), items)
                focus(window)
                # Solo la franja de pestañas, fuera de las rutas temporales.
                ImageGrab.grab(
                    bbox=(0, 35, 980, 67), xdisplay=os.environ["DISPLAY"]
                ).save(args.output / f"{index}.png")
                return xd("getwindowname", window)

        paths = [
            original.with_name(name)
            for name in ("á Uno 東京.txt", "segundo.txt", "tercero.txt")
        ]
        for index, path in enumerate(paths):
            path.write_bytes(f"{index} uno\r\n".encode())
        report["initial"] = files(original.parent)
        keys("ctrl+Home", "z")
        for i, items in enumerate(([paths[0]], paths[1:], [original]), start=1):
            title = transfer(i, items)
            report["steps"].append(dict(paths=[p.name for p in items], title=title))
            if not title.startswith(("● " if i == 3 else "") + items[0].name):
                raise RuntimeError(title)
            if files(original.parent) != report["initial"]:
                raise RuntimeError("Cambios en disco antes de guardar")
        keys("ctrl+s")
        report["final"] = files(original.parent)
        if original.read_bytes() != b"z123\r\n" or report["final"] != {
            **report["initial"],
            original.name: digest(original),
        }:
            raise RuntimeError(
                f"Contenido distinto al guardar · {original.read_bytes()!r}"
            )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=["code", "qt"])
    parser.add_argument("binary", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--container", action="store_true", help="Solo dentro de un contenedor aislado"
    )
    parser.add_argument(
        "--weston", type=Path, help="Compositor para los dos clientes Qt Wayland"
    )
    args = parser.parse_args()
    if args.weston and args.app != "qt":
        parser.error("La sonda de Wayland requiere Qt")
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        args.output.mkdir(parents=True)
        report = trial(args)
        with (args.output / "result.json").open("x", encoding="utf8") as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
    else:
        if args.app == "code" and verify(
            args.binary.parent / "resources/app"
        ) != json.loads(
            Path(__file__).with_name("builtin-linux.json").read_text("utf8")
        ):
            raise ValueError("Extensiones de referencia distintas")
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
            check=True,
        )
