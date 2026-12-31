"""Salida privada de Sway sobre Xvfb para pruebas y mediciones de clientes Wayland."""

from contextlib import contextmanager
import json
import re
import subprocess as sp

from x11 import process, run, wait, xd

CONFIG = """xwayland disable
default_border none
focus_follows_mouse no
input type:keyboard xkb_layout us
input type:keyboard xkb_options compose:ralt
output * mode 1280x800
"""


def surfaces(node):
    if node.get("shell") == "xdg_shell":
        yield node
    for field in ("nodes", "floating_nodes"):
        for child in node.get(field, []):
            yield from surfaces(child)


class Sway:
    def __init__(self, env, window):
        self.env = env
        self.window = window

    def clients(self):
        tree = json.loads(
            sp.check_output(["swaymsg", "-rt", "get_tree"], env=self.env, timeout=5)
        )
        return list(surfaces(tree))

    def current(self):
        windows = self.clients()
        if not windows:
            return None
        if len(windows) != 1:
            raise RuntimeError("Se esperaba un único cliente xdg_shell")
        return windows[0]

    def title(self):
        node = self.current()
        return (node["name"] or "") if node else ""

    def focused(self):
        return self.current()["focused"] and xd("getwindowfocus") == self.window

    def resize(self, width, height):
        sp.run(
            ["swaymsg", "-q", "output", "*", "mode", f"{width}x{height}"],
            env=self.env,
            check=True,
            timeout=5,
        )

    def capture(self, output):
        sp.run(["grim", output], env=self.env, check=True, timeout=5)

    def seed(self, value=b"BASE"):
        sp.run(["wl-copy"], input=value, env=self.env, check=True, timeout=5)

    def clipboard(self):
        return sp.check_output(
            ["wl-paste", "--no-newline"], env=self.env, timeout=5
        ).decode()


@contextmanager
def nested(out, runtime, env, compose=False):
    config = out / "sway.conf"
    config.write_text(CONFIG)
    env.update(XDG_RUNTIME_DIR=str(runtime))
    for key in ("WAYLAND_DISPLAY", "SWAYSOCK", "I3SOCK", "WINIT_UNIX_BACKEND"):
        env.pop(key, None)
    host = dict(env, WLR_BACKENDS="x11", WLR_RENDERER="pixman")
    with process(["sway", "-c", config], host, out / "sway.log") as sway:
        ipc = wait(
            sway, lambda: next(runtime.glob("sway-ipc*.sock"), None), "IPC", 0.05
        )
        socket = wait(
            sway,
            lambda: next((p for p in runtime.glob("wayland-*") if p.is_socket()), None),
            "Wayland",
            0.05,
        )

        def host_window():
            match = re.search(
                r"(0x[0-9a-f]+) .*1280x800\+0\+0", run("xwininfo", "-root", "-tree")
            )
            return str(int(match[1], 16)) if match else None

        window = wait(sway, host_window, "salida de Sway", 0.1)
        if compose:
            # Xvfb restablece el teclado al desconectar su último cliente.
            # Sway ya mantiene abierta la conexión. Exigir Alt derecho físico.
            run("setxkbmap", "us", "-option", "compose:ralt")
            if not re.search(
                r"^keycode +108 = Multi_key", run("xmodmap", "-pke"), re.M
            ):
                raise RuntimeError("Falta Compose en Alt derecho")
        xd("windowfocus", window, "mousemove", 1250, 775)
        for key in ("DISPLAY", "XAUTHORITY"):
            env.pop(key, None)
        env.update(
            WAYLAND_DISPLAY=socket.name,
            XDG_SESSION_TYPE="wayland",
            QT_QPA_PLATFORM="wayland",
        )
        yield Sway(dict(env, SWAYSOCK=str(ipc)), window)
