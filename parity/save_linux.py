"""Repetir el piloto de guardado de los tres editores en Xvfb o Sway anidado."""

import argparse
from contextlib import nullcontext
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


class Wayland(X11):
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
    data = document(128, 100)
    records = []
    for name, binary in binaries.items():
        with TemporaryDirectory() as tmp:
            base = Path(tmp) / "case"
            prepare(base)
            home = base / "home"
            home.mkdir()
            env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                       XDG_CACHE_HOME=str(home / ".cache"), XDG_RUNTIME_DIR=tmp,
                       QT_QPA_PLATFORM="xcb", WINIT_UNIX_BACKEND="x11",
                       LIBGL_ALWAYS_SOFTWARE="true", LP_NUM_THREADS="2")
            for var in ("WAYLAND_DISPLAY", "SWAYSOCK", "I3SOCK"):
                env.pop(var, None)
            with nested(base, Path(tmp), env) if args.wayland else nullcontext() as screen:
                driver = Wayland(screen) if screen else X11()
                print(name, flush=True)
                rows = pair(driver, "Linux", None, name, binary, base, data, env, Tree,
                            container=args.container)
                records.append(dict(editor=name, binary=digest(binary), qpa=env["QT_QPA_PLATFORM"], rows=rows))
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(records, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("egui", "code", "qt", "output"):
        parser.add_argument(item, type=Path)
    parser.add_argument("--container", action="store_true", help="Solo en un contenedor desechable aislado")
    parser.add_argument("--wayland", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Indicar una salida nueva")
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        run(args)
    else:
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96 -noreset",
                        "dbus-run-session", "--", sys.executable, *sys.argv], check=True,
                       env=dict(os.environ, VRS_PRIVATE_XVFB="1"))
