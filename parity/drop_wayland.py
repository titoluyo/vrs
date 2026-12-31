"""Clientes Qt sin DISPLAY, con Weston anidado en el Xvfb privado de drop.py."""

from contextlib import contextmanager
import os
import re
import subprocess as sp
from time import sleep

from PIL import ImageGrab
from transition import configure, launch, wait
from x11 import xd


@contextmanager
def client(command, env, log):
    with log.open("xb") as stream, sp.Popen(
        command, env=env, stdout=stream, stderr=stream
    ) as proc:
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except sp.TimeoutExpired:
                    proc.kill()


def points():
    # Weston elige las posiciones. Buscar superficies interiores sin texto
    # en el tema Fusion y en el editor oscuro, fuera de las decoraciones.
    screen = ImageGrab.grab(xdisplay=os.environ["DISPLAY"])

    def inside(grey):
        for y in range(40, screen.height - 40, 16):
            for x in range(40, screen.width - 40, 16):
                if screen.getpixel((x, y)) == (grey,) * 3 and screen.crop(
                    (x - 40, y - 40, x + 40, y + 40)
                ).getcolors(1):
                    yield x, y

    start = next(inside(239), None)
    if start:
        end = max(
            inside(31),
            key=lambda p: abs(p[0] - start[0]) + abs(p[1] - start[1]),
            default=None,
        )
        if end:
            return start, end


def gesture(start, end):
    xd("mousemove", *start, "mousedown", 1)
    try:
        sleep(0.1)
        for i in range(1, 21):
            xd("mousemove", *(a + (b - a) * i // 20 for a, b in zip(start, end)))
            sleep(0.07)
        sleep(0.4)
    finally:
        xd("mouseup", 1)


def setup(args, stack, base):
    path, cmd, env = configure(base, "qt", args.binary.resolve(), "base", False)
    path = path.with_name("start.txt")
    path.write_bytes(b"123\r\n")
    runtime = base / "runtime"
    runtime.mkdir(mode=0o700)
    env["XDG_RUNTIME_DIR"] = str(runtime)
    config = base / "weston.ini"
    config.write_text(
        "[shell]\npanel-position=none\nlocking=false\nbackground-color=0xff395069\n"
        "animation=none\nstartup-animation=none\n[input-method]\npath=\n",
        "utf8",
    )
    server, _tree = stack.enter_context(
        launch(
            [
                args.weston,
                "--backend=x11",
                "--renderer=pixman",
                "--shell=desktop-shell.so",
                "--socket=vrs-drop",
                "--config=" + str(config),
                "--width=1440",
                "--height=960",
                "--idle-time=0",
            ],
            env,
        )
    )
    wait(server, (runtime / "vrs-drop").is_socket, "Weston", 0.05)
    for key in ("DISPLAY", "XAUTHORITY", "WINIT_UNIX_BACKEND"):
        env.pop(key, None)
    env.update(
        WAYLAND_DISPLAY="vrs-drop",
        WAYLAND_DEBUG="client",
        XDG_SESSION_TYPE="wayland",
        QT_QPA_PLATFORM="wayland",
        QT_STYLE_OVERRIDE="Fusion",
    )
    log = base / "editor.log"
    editor = stack.enter_context(client(cmd + [path], env, log))

    def title():
        titles = re.findall(
            r'xdg_toplevel#\d+\.set_title\("([^"]+)"\)',
            log.read_text("utf8", errors="replace"),
        )
        return titles[-1] if titles else None

    wait(editor, title, "Ventana", 0.05)
    sleep(0.6)
    xd("mousemove", 720, 400, "click", 1)

    def drop(index, items):
        sender = base / f"source-{index}.log"
        with client([args.source.resolve(), *items], env, sender) as proc:
            sleep(0.65)
            start, end = wait(proc, points, "Superficies", 0.08)
            gesture(start, end)
            if proc.wait(timeout=8):
                raise RuntimeError("Falló la transferencia Wayland")
        src = sender.read_text("utf8", errors="replace")
        dest = log.read_text("utf8", errors="replace")
        if (
            not all(
                event in src
                for event in (".action(1)", '.send("text/uri-list",', ".dnd_finished()")
            )
            or len(re.findall(r"wl_data_device#\d+\.drop\(\)", dest)) != index
        ):
            raise RuntimeError("Negociación incompleta")
        # Al cerrar el emisor, devolver el foco al editor como en X11.
        xd("mousemove", *end, "click", 1)
        sleep(0.35)
        return title()

    return path, drop
