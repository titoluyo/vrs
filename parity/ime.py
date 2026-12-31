"""Ensayo de Cangjie 5 con IBus y perfiles privados de Xvfb."""

import argparse
import hashlib
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from time import sleep

from PIL import Image, ImageGrab

from compare import difference
from fixture import digest, verify
from scale import compositor
from transition import configure, launch, wait, window
from two_windows import focus, keys
from x11 import xd

ORIGINAL = "foo café 🌍\r\nsegunda\r\n"
ENGINE = "table:cangjie5"


def scrolled_metrics(output, app):
    # El panel de candidatos de IBus puede cubrir la primera línea de Code.
    # Comparar la numeración inferior, fuera de las dos posiciones del panel.
    def crop(name, rect=(70, 258, 103, 335)):
        with Image.open(output / f"{name}.png") as image:
            return image.convert("RGB").crop(rect)

    scrolled = crop("scrolled")
    committed = crop("commit")
    metrics = {
        "scroll": difference(crop("selected"), scrolled),
        "candidate": difference(crop("candidates"), committed),
        "cancel": difference(scrolled, crop("cancel")),
        "again": difference(crop("again"), committed),
    }
    if app == "qt":
        suffix = (141, 92, 231, 107)
        metrics["suffix"] = difference(crop("candidates", suffix), crop("commit", suffix))
    return metrics


def verify_scrolled(report):
    metrics = report["difference_percent"]
    if not metrics["scroll"] or not metrics["again"]:
        raise ValueError("El ensayo no desplazó ambas selecciones")
    if metrics["candidate"]:
        raise ValueError("La fila de composición no coincide con la confirmada")
    if report["app"] == "qt" and metrics["suffix"]:
        raise ValueError("El texto posterior al candidato cambió de posición")
    if report["app"] == "qt" and metrics["cancel"]:
        raise ValueError("No se recuperó el desplazamiento al cancelar")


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
    original = ORIGINAL
    if args.scrolled:
        original += "".join(f"{i:03} texto\r\n" for i in range(3, 201))
    path.write_bytes(original.encode())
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
            if args.app == "code" and args.scrolled:
                # El perfil de referencia cambia el color del margen al cargar
                # el tema. Esperar al fondo definitivo antes de medir píxeles.
                def theme_loaded():
                    patch = ImageGrab.grab(xdisplay=os.environ["DISPLAY"], bbox=(400, 300, 405, 305))
                    return patch.getcolors() == [(25, (31, 31, 31))]

                wait(proc, theme_loaded, "tema de referencia", 0.2)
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

        def select_word(step):
            keys("ctrl+Home", "ctrl+shift+Right")
            if step == "scrolled":
                snap("selected")
            if args.scrolled:
                xd("mousemove", 380, 295, "click", "--repeat", 12, "--delay", 45, 5)
                sleep(0.6)
                snap(step)

        select_word("scrolled")
        keys("a")
        if args.scrolled:
            # El panel de IBus puede aparecer antes del repintado del editor.
            sleep(1.5)
        snap("candidates")
        keys("Escape")
        keys("ctrl+s")
        if args.app == "code" and args.scrolled:
            sleep(1.5)
        snap("cancel")
        removed = original.removeprefix("foo")
        canceled = report["steps"][-1]["file"]
        if canceled != original:
            if args.app != "code" or canceled != removed:
                raise ValueError("Cancelación inesperada")
            keys("ctrl+z")
            keys("ctrl+s")
            wait(proc, lambda: path.read_bytes() == original.encode(), "restauración", 0.1)
        select_word("again")
        keys("a")
        keys("2")
        keys("ctrl+s")
        wait(proc, lambda: path.read_bytes() == ("曰" + removed).encode(), "guardar", 0.1)
        snap("commit")
        keys("ctrl+z")
        keys("ctrl+s")
        wait(proc, lambda: path.read_bytes() == original.encode(), "deshacer", 0.1)
        snap("undo")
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
    parser.add_argument("--scrolled", action="store_true",
                        help="Ocultar la selección antes de componer")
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
        if args.scrolled:
            record["difference_percent"] = scrolled_metrics(args.output, args.app)
            record["files"] = {
                step["step"]: hashlib.sha256(step["file"].encode()).hexdigest()
                for step in record.pop("steps")
            }
        (args.output / "run.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", "utf8"
        )
        if args.scrolled:
            verify_scrolled(record)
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
        timeout=150 if args.scrolled and args.app == "code" else 90,
        check=True,
    )


if __name__ == "__main__":
    main()
