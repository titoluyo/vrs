"""Arrastre de texto, foco y selección primaria entre dos procesos en X11 o Wayland."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import sleep

from fixture import digest, verify
from sway_session import CONFIG, nested
from transition import configure, launch, wait
from x11 import run, xd


SOURCE = "abc café 東京 🌍\r\ndos\r\n".encode()
TARGET = b"destino\r\n"


def focus(w):
    xd("windowraise", w, "windowfocus", w)
    sleep(0.35)
    if xd("getwindowfocus") != w:
        raise RuntimeError("Foco externo a la ventana")


def reader(mode):
    return sp.check_output(["xclip", "-selection", mode, "-out"], timeout=4).decode()


def keys(*values):
    xd("key", "--delay", 55, *values)
    sleep(0.3)


class WaylandPair:
    """Un espacio por cliente para que ambos conserven la geometría de 1280 × 800."""

    def __init__(self, screen):
        self.screen = screen

    def workspace(self, number):
        sp.run(
            ["swaymsg", "-q", "workspace", "number", str(number)],
            env=self.screen.env, check=True, timeout=5,
        )

    def connect(self, env, cmd, app):
        for key in ("DISPLAY", "XAUTHORITY", "WINIT_UNIX_BACKEND", "I3SOCK", "SWAYSOCK"):
            env.pop(key, None)
        for key in ("XDG_RUNTIME_DIR", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE", "QT_QPA_PLATFORM"):
            env[key] = self.screen.env[key]
        if app == "code":
            cmd.append("--ozone-platform=wayland")

    def focused(self, name):
        clients = [w for w in self.screen.clients() if w["focused"]]
        if len(clients) != 1 or name + ".txt" not in (clients[0]["name"] or ""):
            return False
        rect = clients[0]["rect"]
        return (
            (rect["x"], rect["y"], rect["width"], rect["height"]) == (0, 0, 1280, 800)
            and xd("getwindowfocus") == self.screen.window
        )

    def focus(self, window):
        number, name = window
        self.workspace(number)
        sleep(0.35)
        if not self.focused(name):
            raise RuntimeError(f"Foco inesperado en el espacio {number}")

    def read(self, mode):
        flags = ["--primary"] if mode == "primary" else []
        return sp.check_output(
            ["wl-paste", "--no-newline", *flags], env=self.screen.env, timeout=4
        ).decode()


def open_window(stack, base, name, app, binary, container, content, pair=None):
    path, cmd, env = configure(base, app, binary, "base", container)
    path = path.with_name(name + ".txt")
    path.write_bytes(content)
    if pair:
        number = 1 if name == "source" else 2
        pair.workspace(number)
        pair.connect(env, cmd, app)
    proc, _tree = stack.enter_context(launch(cmd + [path], env))

    def visible():
        try:
            return xd(
                "search", "--onlyvisible", "--name", name + r"\.txt"
            ).splitlines()[-1]
        except sp.CalledProcessError:
            return None

    if pair:
        wait(proc, lambda: pair.focused(name), name, 0.05)
        win = number, name
    else:
        win = wait(proc, visible, name, 0.05)
        xd("windowsize", win, 1280, 800, "windowmove", win, 0, 0)
        focus(win)
    sleep(3 if app == "code" else 0.4)
    return win, path


def trial(args):
    app = args.app
    binary = args.binary.resolve()
    report = dict(app=app, sha256=digest(binary))
    with TemporaryDirectory() as temp, ExitStack() as stack:
        pair = None
        if args.wayland:
            root = Path(temp)
            runtime = root / "runtime"
            runtime.mkdir(mode=0o700)
            env = dict(os.environ, HOME=temp)
            pair = WaylandPair(stack.enter_context(nested(root, runtime, env)))
            report["wayland"] = dict(
                compositor=run("sway", "-v"), config=CONFIG, brief=args.brief
            )
        activate = pair.focus if pair else focus
        read = pair.read if pair else reader
        a, source = open_window(
            stack, Path(temp) / "first", "source", app, binary, args.container, SOURCE, pair
        )
        b, target = open_window(
            stack, Path(temp) / "second", "target", app, binary, args.container, TARGET, pair
        )
        # La selección de la segunda ventana deja un marcador distinto en CLIPBOARD.
        keys("ctrl+Home", "shift+End", "ctrl+c", "ctrl+Home")
        report["clipboard_initial"] = read("clipboard")
        activate(a)
        x = 123
        xd("mousemove", x + 1, 100, "mousedown", 1)
        for dx in (8, 16, 25):
            sleep(0.08)
            xd("mousemove", x + dx, 100)
        xd("mouseup", 1)
        sleep(0.4)
        try:
            report["primary"] = read("primary")
        except sp.CalledProcessError:
            report["primary"] = None
        report["clipboard_after_drag"] = read("clipboard")
        activate(b)
        xd("mousemove", x + 1, 100, "click", 2)
        sleep(0.4)
        keys("ctrl+s")
        report["middle_paste"] = target.read_bytes() == b"abc" + TARGET
        report["clipboard_after_middle"] = read("clipboard")
        activate(a)
        keys("ctrl+c")
        report["copy"] = read("clipboard")
        keys("ctrl+Home", "z", "ctrl+k")
        activate(b)
        # Code 1.151.1 sondea el foco cada 500 ms durante una secuencia.
        if not args.brief:
            sleep(0.75)
        activate(a)
        keys("ctrl+s")
        report["save_after_focus_change"] = source.read_bytes() == b"z" + SOURCE
        activate(b)
        keys("ctrl+Home", "ctrl+v", "ctrl+s")
        report["paste"] = target.read_bytes() == b"abcabc" + TARGET
        activate(a)
        keys("ctrl+Home", "shift+End")
        report["keyboard"] = read("primary")
        keys("ctrl+Home")
        report["collapsed"] = read("primary")
        report["clipboard_after_keyboard"] = read("clipboard")
        report["files"] = [digest(source), digest(target)]
    return report


def check(report):
    expected = {
        "clipboard_initial": "destino",
        "primary": "abc",
        "clipboard_after_drag": "destino",
        "middle_paste": True,
        "clipboard_after_middle": "destino",
        "copy": "abc",
        "save_after_focus_change": True,
        "paste": True,
        "keyboard": "zabc café 東京 🌍",
        "collapsed": "zabc café 東京 🌍",
        "clipboard_after_keyboard": "abc",
        "files": [
            sha256(b"z" + SOURCE).hexdigest(),
            sha256(b"abcabc" + TARGET).hexdigest(),
        ],
    }
    differences = [key for key, value in expected.items() if report.get(key) != value]
    if differences:
        raise ValueError(f"Diferencias de selección o foco {differences}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=["qt", "code"])
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--container", action="store_true", help="Solo en un contenedor aislado"
    )
    parser.add_argument(
        "--brief",
        action="store_true",
        help="Reducir el cambio de foco de 1100 a 350 ms",
    )
    parser.add_argument("--wayland", action="store_true", help="Usar Sway anidado sin XWayland")
    args = parser.parse_args()
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        report = trial(args)
        print(report)
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
        check(report)
    else:
        if args.app == "code":
            actual = verify(args.binary.parent / "resources/app")
            if actual != json.loads(
                Path(__file__).with_name("builtin-linux.json").read_text("utf8")
            ):
                raise ValueError("Extensiones de referencia distintas")
        args.output.parent.mkdir(parents=True, exist_ok=True)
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
