"""Teclado español con eventos físicos simulados en un Xvfb privado."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from fixture import digest, verify
from sway_session import nested
from transition import APPS, configure, window
from two_windows import focus, keys
from x11 import process, run, wait, xd

ORIGINAL = "original é 🌍\r\nlinea 2\r\n"
SYMBOLS = "@€|#\\[]{}"
EDITED = "a" + SYMBOLS + "ñá" + ORIGINAL
# Códigos XKB de Xvfb. Ctrl y Alt izquierdos son distintos de Alt derecho.
CTRL, ALT, ALTGR, A, END = 37, 64, 108, 38, 115
STEPS = {
    "ascii": ([(A,)], "a" + ORIGINAL),
    "altgr": ([(ALTGR, k) for k in (11, 26, 10, 12, 49, 34, 35, 48, 51)],
              "a" + SYMBOLS + ORIGINAL),
    "acute": ([(47,), (48,), (A,)], EDITED),
    "replace": ([(CTRL, A), (ALTGR, 11)], "@"),
    "undo": ([(CTRL, 52)], EDITED),
    # Añadir una marca distinta por guardado detecta también la pérdida de foco.
    "alt": ([(CTRL, A), (ALT, 11), (CTRL, END), (A,)], EDITED + "a"),
    "ctrl_alt": ([(CTRL, A), (CTRL, ALT, 11), (CTRL, ALT, 26), (CTRL, END), (A,)],
                 EDITED + "aa"),
}


def check(report):
    errors = [name for name, (_, expected) in STEPS.items()
              if report["saved"].get(name) != expected]
    if errors or report["exit"] != 0:
        raise ValueError(f"Diferencias en {errors}, salida {report['exit']}")


def send(server, codes):
    from Xlib import X
    from Xlib.ext import xtest

    for event, sequence in ((X.KeyPress, codes), (X.KeyRelease, reversed(codes))):
        for code in sequence:
            xtest.fake_input(server, event, code)
            server.sync()
            sleep(0.032)
    sleep(0.07)


def saved(path, expected):
    # El guardado de Code es asíncrono. Cada paso pide bytes distintos del anterior.
    end = monotonic() + 5
    while True:
        data = path.read_bytes()
        if data == expected.encode() or monotonic() >= end:
            return data.decode()
        sleep(0.05)


def trial(args, out):
    from Xlib import display

    binary = args.binary.resolve(strict=True)
    path, cmd, env = configure(out, args.app, binary, "base", args.container)
    path.write_bytes(ORIGINAL.encode())
    run("setxkbmap", "-option", "", "-layout", "es")
    report = dict(app=args.app, profile=args.profile, sha256=digest(binary), saved={})
    with ExitStack() as stack:
        runtime = Path(stack.enter_context(TemporaryDirectory()))
        env.update(XDG_RUNTIME_DIR=str(runtime))
        env.pop("WAYLAND_DISPLAY", None)
        screen = None
        if args.profile == "sway":
            screen = stack.enter_context(nested(out, runtime, env))
            for option, value in (("xkb_options", "lv3:ralt_switch"), ("xkb_layout", "es")):
                sp.run(["swaymsg", "-q", "input", "type:keyboard", option, value],
                       env=screen.env, check=True, timeout=5)
            if args.app == "code":
                cmd.append("--ozone-platform=wayland")
        if args.profile == "wine":
            import resource

            # Limitar el espacio virtual del proceso y sus hijos en el laboratorio.
            soft, hard = resource.getrlimit(resource.RLIMIT_AS)
            limit = 16 * 1024**3
            if soft == resource.RLIM_INFINITY or soft > limit:
                resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
            env.update(WINEPREFIX=str(runtime / "prefix"), QT_QPA_PLATFORM="windows")
            stack.callback(sp.run, ["wineserver64", "-w"], env=env, check=True, timeout=25)
            cmd = ["wine64", binary]
            if args.app == "qt":
                cmd.extend(["-platform", "windows:fontengine=freetype"])
            cmd.append("Z:" + str(path).replace("/", "\\"))
        else:
            cmd.append(path)
        proc = stack.enter_context(process(cmd, env, out / "app.log"))
        if screen:
            wait(proc, lambda: "a.txt" in screen.title(), "Wayland", 0.1)
        else:
            handle = wait(proc, window, "ventana", 0.1)
            xd("windowsize", handle, 1280, 800, "windowmove", handle, 0, 0)
            focus(handle)
        sleep(4 if args.app == "code" else 1)
        xd("mousemove", 600, 300, "click", 1)
        keys("ctrl+Home")
        server = display.Display()
        stack.callback(server.close)
        for name, (sequence, expected) in STEPS.items():
            if not (screen.focused() if screen else xd("getwindowfocus") == handle):
                raise RuntimeError(f"Foco perdido antes de {name}")
            for codes in sequence:
                send(server, codes)
            keys("ctrl+s")
            report["saved"][name] = saved(path, expected)
        keys("ctrl+shift+w")
        report["exit"] = proc.wait(timeout=12)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=APPS)
    parser.add_argument("profile", choices=("x11", "sway", "wine"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--container", action="store_true", help="Solo en contenedor aislado")
    args = parser.parse_args()
    if args.app == "code":
        if args.profile == "wine":
            parser.error("Wine solo admite las compilaciones GNU de VRS")
        actual = verify(args.binary.parent / "resources/app")
        if actual != json.loads(Path(__file__).with_name("builtin-linux.json").read_text("utf8")):
            raise ValueError("Extensiones de referencia distintas")
    if os.environ.get("VRS_PRIVATE_ALTGR") == "1" and os.environ.get("XAUTHORITY"):
        with TemporaryDirectory() as tmp:
            report = trial(args, Path(tmp) / "data")
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        check(report)
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        sp.run(["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96 -noreset",
                sys.executable, *sys.argv], env=dict(os.environ, VRS_PRIVATE_ALTGR="1"),
               check=True, timeout=150)


if __name__ == "__main__":
    main()
