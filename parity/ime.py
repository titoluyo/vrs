"""Ensayo de Cangjie 5 con IBus y perfiles privados de Xvfb."""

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

from fixture import digest, verify
from scale import compositor
from transition import configure, launch, wait, window
from two_windows import focus, keys
from x11 import xd

ORIGINAL = "foo café 🌍\r\nsegunda\r\n"
ENGINE = "table:cangjie5"


def start_ibus(stack, env, runtime):
    address = runtime / "ibus-address"
    env["IBUS_ADDRESS_FILE"] = str(address)
    env.pop("IBUS_ADDRESS", None)
    env.pop("WAYLAND_DISPLAY", None)
    daemon, _ = stack.enter_context(
        launch(
            [
                "ibus-daemon",
                "--cache=none",
                "--config=disable",
                "--emoji-extension=disable",
                "--address=unix:path=" + str(runtime / "input"),
            ],
            env,
        )
    )
    wait(daemon, lambda: address.exists() and address.stat().st_size, "IBus", 0.05)
    actual = sp.check_output(["ibus", "address"], env=env, text=True, timeout=5).strip()
    if not actual.startswith("unix:path=" + str(runtime / "input") + ","):
        raise RuntimeError("IBus fuera de la sesión de prueba")
    env.update(IBUS_ADDRESS=actual, QT_IM_MODULE="ibus", GTK_IM_MODULE="ibus")
    return daemon


def run(args, base):
    path, cmd, env = configure(
        base / "work", args.app, args.binary.resolve(), "base", args.container
    )
    path.write_bytes(ORIGINAL.encode())
    runtime = base / "runtime"
    runtime.mkdir(mode=0o700)
    env.update(
        XDG_RUNTIME_DIR=str(runtime),
        XDG_DATA_HOME=str(base / "data"),
        GSETTINGS_BACKEND="memory",
    )
    report = dict(
        app=args.app,
        binary=digest(args.binary),
        profile="wayland" if args.weston else "x11",
        engine=ENGINE,
        steps=[],
    )
    with ExitStack() as stack:
        daemon = start_ibus(stack, env, runtime)
        stack.enter_context(compositor(args.weston, runtime, 1280, 800))
        client = env.copy()
        if args.weston:
            for var in ("DISPLAY", "XAUTHORITY"):
                client.pop(var, None)
            client.update(
                WAYLAND_DISPLAY="vrs-scale",
                XDG_SESSION_TYPE="wayland",
                QT_QPA_PLATFORM="wayland",
                WAYLAND_DEBUG="client",
            )
            from drop_wayland import client as wayland_client

            log = base / "protocol.log"
            proc = stack.enter_context(wayland_client(cmd + [path], client, log))
            wait(
                proc,
                lambda: "set_title" in log.read_text("utf8", errors="replace"),
                "ventana",
                0.1,
            )
            sleep(0.6)
            xd("mousemove", 640, 400, "click", 1)
        else:
            proc, _ = stack.enter_context(launch(cmd + [path], client))
            w = wait(proc, window, "ventana", 0.05)
            xd("windowsize", w, 1280, 800, "windowmove", w, 0, 0, "mousemove", 640, 400)
            focus(w)
            sleep(3 if args.app == "code" else 0.5)
        sp.run(["ibus", "engine", ENGINE], env=env, check=True, timeout=8)
        sleep(0.6)
        if (
            sp.check_output(["ibus", "engine"], env=env, text=True, timeout=5).strip()
            != ENGINE
        ):
            raise RuntimeError("El motor de IBus no se activó")

        def snap(step):
            if proc.poll() is not None or daemon.poll() is not None:
                raise RuntimeError("Terminó el editor o el método de entrada")
            frame = ImageGrab.grab(
                xdisplay=os.environ["DISPLAY"], bbox=(0, 0, 500, 360)
            )
            frame.save(args.output / (step + ".png"))
            report["steps"].append(
                dict(step=step, file=path.read_bytes().decode("utf8"))
            )

        keys("ctrl+Home", "ctrl+shift+Right")
        snap("selected")
        keys("a")
        snap("candidates")
        keys("Escape")
        keys("ctrl+s")
        snap("cancel")
        removed = ORIGINAL.removeprefix("foo")
        canceled = report["steps"][-1]["file"]
        if canceled != ORIGINAL:
            if args.app != "code" or canceled != removed:
                raise ValueError("Cancelación inesperada")
            keys("ctrl+z")
            keys("ctrl+s")
        if path.read_bytes() != ORIGINAL.encode():
            raise ValueError("No se pudo restaurar la selección original")
        keys("ctrl+Home", "ctrl+shift+Right")
        keys("a")
        keys("2")
        keys("ctrl+s")
        snap("commit")
        if path.read_bytes() != ("曰" + removed).encode():
            raise ValueError("No se guardó el segundo candidato")
        keys("ctrl+z")
        keys("ctrl+s")
        snap("undo")
        if path.read_bytes() != ORIGINAL.encode():
            raise ValueError("Deshacer no restauró los bytes")
        if args.weston:
            if "wl_keyboard" not in log.read_text("utf8", errors="replace"):
                raise ValueError("Sin entrada de Wayland")
        sp.run(["ibus", "exit"], env=env, check=True, timeout=5)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("code", "qt"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--weston", type=Path)
    parser.add_argument(
        "--container", action="store_true", help="Solo dentro de un contenedor aislado"
    )
    args = parser.parse_args()
    if args.app == "code" and args.weston:
        parser.error("La referencia de este ensayo se ejecuta en X11")
    if (
        os.environ.get("VRS_PRIVATE_IME") == "1"
        and os.environ.get("XAUTHORITY")
        and os.environ.get("DBUS_SESSION_BUS_ADDRESS")
    ):
        with TemporaryDirectory() as tmp:
            record = run(args, Path(tmp))
        (args.output / "run.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf8"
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
            "dbus-run-session",
            "--",
            sys.executable,
            *sys.argv,
        ],
        env=dict(os.environ, VRS_PRIVATE_IME="1"),
        timeout=90,
        check=True,
    )


if __name__ == "__main__":
    main()
