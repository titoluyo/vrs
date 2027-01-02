"""Repetir el piloto de guardado de los tres editores en Xvfb o Sway anidado."""

import argparse
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from fixture import prepare, verify
from process_metrics import Tree, document
from sway_session import nested
from x11 import xd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_install import digest
from native_input import X11, wait
from save_trial import pair


class PrivateX11(X11):
    def seed(self, value):
        subprocess.run(["xclip", "-selection", "clipboard"], input=value, check=True, timeout=5)


class Wayland(X11):
    def seed(self, value):
        self.screen.seed(value)

    def clipboard(self):
        return self.screen.clipboard()

    def __init__(self, screen):
        self.screen = screen

    def focused(self, pid):
        node = self.screen.current()
        return bool(node and node["pid"] == pid and node["focused"]
                    and xd("getwindowfocus") == self.screen.window)

    def focus(self, pid):
        wait(lambda: self.focused(pid), "Sway no enfocó el proceso esperado", 40)

    def title(self, pid):
        return self.screen.title()


def run(args):
    binaries = {key: getattr(args, key).resolve(strict=True) for key in ("egui", "code", "qt")}
    inventory = verify(binaries["code"].parent / "resources/app")
    if inventory != json.loads(Path(__file__).with_name("builtin-linux.json").read_bytes()):
        raise ValueError("Extensiones de referencia distintas")
    data = document(args.width, args.kib)
    names = list(binaries)
    if args.rotate:
        rounds = [session(args, binaries, data, names[i:] + names[:i]) for i in range(3)]
        records = dict(width=args.width, kib=args.kib, rounds=rounds)
    else:
        records = session(args, binaries, data, names)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(records, stream, indent=2)
        stream.write("\n")


@contextmanager
def linux_session(base, wayland):
    home = base / "home"
    tmp = str(base.parent)
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
               XDG_CACHE_HOME=str(home / ".cache"), XDG_RUNTIME_DIR=tmp,
               QT_QPA_PLATFORM="xcb", WINIT_UNIX_BACKEND="x11",
               LIBGL_ALWAYS_SOFTWARE="true", LP_NUM_THREADS="2")
    for var in ("WAYLAND_DISPLAY", "SWAYSOCK", "I3SOCK"):
        env.pop(var, None)
    with nested(base, Path(tmp), env) if wayland else nullcontext() as screen:
        driver = Wayland(screen) if screen else PrivateX11()
        yield driver, env


def session(args, binaries, data, names):
    records = []
    for name in names:
        binary = binaries[name]
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "case"
            prepare(base)
            home = base / "home"
            home.mkdir()
            with linux_session(base, args.wayland) as (driver, env):
                print(name, flush=True)
                rows = pair(driver, "Linux", None, name, binary, base, data, env, Tree,
                            container=args.container, confirm=args.confirm)
                records.append(dict(editor=name, binary=digest(binary), qpa=env["QT_QPA_PLATFORM"], rows=rows))
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("egui", "code", "qt", "output"):
        parser.add_argument(item, type=Path)
    parser.add_argument("--container", action="store_true", help="Solo en un contenedor desechable aislado")
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--confirm", action="store_true", help="Esperar el indicador de edición antes de guardar")
    parser.add_argument("--rotate", action="store_true", help="Tres rondas rotando el primer editor")
    parser.add_argument("--kib", type=int, choices=(100, 1024, 10240), default=100)
    parser.add_argument("--width", type=int, choices=(128, 65536), default=128)
    args = parser.parse_args()
    if not args.rotate and (args.width != 128 or args.kib != 100):
        parser.error("Usar --rotate para variar el documento")
    if args.output.exists():
        parser.error("Indicar una salida nueva")
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        run(args)
    else:
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96 -noreset",
                        "dbus-run-session", "--", sys.executable, *sys.argv], check=True,
                       env=dict(os.environ, VRS_PRIVATE_XVFB="1"))
