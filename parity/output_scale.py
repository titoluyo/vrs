"""Mueve un cliente Qt entre cuatro salidas virtuales de un Sway privado."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory
from time import sleep

from fixture import digest
from scale import SCALES
from transition import wait
from x11 import process, run

OUTPUTS = {f"HEADLESS-{i}": scale for i, scale in enumerate(SCALES, 1)}
ROUTE = list(OUTPUTS) + list(OUTPUTS)[-2::-1]


def config():
    lines = ["xwayland disable", "default_border none", "focus_follows_mouse no"]
    for i, (name, scale) in enumerate(OUTPUTS.items()):
        width, height = int(1280 * scale), int(800 * scale)
        lines.append(
            f"output {name} mode {width}x{height} pos {1280*i} 0 scale {scale}"
        )
    return "\n".join(lines) + "\n"


def measure(binary, root, *, monitors=False):
    env = dict(
        os.environ,
        HOME=str(root),
        XDG_RUNTIME_DIR=str(root),
        XDG_CONFIG_HOME=str(root / "config"),
        XDG_CACHE_HOME=str(root / "cache"),
    )
    for key in (
        "DISPLAY",
        "XAUTHORITY",
        "SWAYSOCK",
        "I3SOCK",
        "WAYLAND_DISPLAY",
        "QT_SCALE_FACTOR",
        "QT_SCREEN_SCALE_FACTORS",
        "QT_AUTO_SCREEN_SCALE_FACTOR",
        "QT_SCALE_FACTOR_ROUNDING_POLICY",
        "QT_ENABLE_HIGHDPI_SCALING",
    ):
        env.pop(key, None)
    host = dict(
        env,
        WLR_BACKENDS="headless",
        WLR_HEADLESS_OUTPUTS=str(len(OUTPUTS)),
        WLR_RENDERER="pixman",
    )
    conf = root / "sway.conf"
    conf.write_text(config())
    with process(["sway", "-c", conf], host, root / "sway.log") as sway:
        ipc = wait(
            sway, lambda: next(root.glob("sway-ipc*.sock"), None), "IPC de Sway", 0.05
        )
        socket = wait(
            sway,
            lambda: next((p for p in root.glob("wayland-*") if p.is_socket()), None),
            "Wayland",
            0.05,
        )

        def msg(*args):
            return json.loads(
                sp.check_output(["swaymsg", "-s", ipc, "-r", *args], env=env, timeout=5)
            )

        outputs = msg("-t", "get_outputs")
        actual = {row["name"]: row["scale"] for row in outputs if row["active"]}
        if actual != OUTPUTS or any(
            (r["rect"]["width"], r["rect"]["height"]) != (1280, 800) for r in outputs
        ):
            raise ValueError(actual)
        msg("focus", "output", ROUTE[0])
        env.update(
            WAYLAND_DISPLAY=socket.name,
            XDG_SESSION_TYPE="wayland",
            QT_QPA_PLATFORM="wayland",
            WAYLAND_DEBUG="client",
        )
        output = root / "samples"
        log = root / "protocol"
        route = [ROUTE[0], ROUTE[1], ROUTE[0]] if monitors else ROUTE
        labels = ["A", "B", "A"] if monitors else route
        targets = ["--monitors"] if monitors else [
            f"{name}={OUTPUTS[name]}" for name in route
        ]
        expected = [round(120 * OUTPUTS[name]) for name in route]
        with output.open("xb") as stdout, log.open("xb") as stderr, sp.Popen(
            [binary, *targets], env=env, stdout=stdout, stderr=stderr
        ) as app:
            try:
                for index, name in enumerate(route[1:], 1):
                    wait(
                        app,
                        lambda: output.read_bytes().count(b"\n") >= index,
                        "muestra",
                        0.03,
                    )
                    if monitors and index == 2:
                        # Una tercera pantalla no debe contar como regreso al origen.
                        other = ROUTE[2]
                        msg(f"[pid={app.pid}] move container to output {other}")
                        msg("focus", "output", other)
                        factor = round(120 * OUTPUTS[other])
                        expected.insert(index, factor)
                        wait(app, lambda: f"preferred_scale({factor})".encode() in log.read_bytes(),
                             "escala de la tercera pantalla", 0.03)
                        sleep(1.5)  # Supera los 750 ms de estabilidad del cliente.
                        if app.poll() is not None or output.read_bytes().count(b"\n") != index:
                            raise ValueError("El cliente aceptó un regreso a otra pantalla")
                    msg(f"[pid={app.pid}] move container to output {name}")
                    msg("focus", "output", name)
                status = app.wait(timeout=12)
            finally:
                if app.poll() is None:
                    app.kill()
        rows = [json.loads(line) for line in output.read_text().splitlines()]
        messages = log.read_text(errors="replace")
        scales = [
            int(x)
            for x in re.findall(
                r"wp_fractional_scale_v1#\d+\.preferred_scale\((\d+)\)", messages
            )
        ]
        if (
            status
            or scales != expected
            or [r["screen"] for r in rows] != labels
            or [r["scale"] for r in rows] != [OUTPUTS[name] for name in route]
        ):
            raise ValueError((status, scales, rows))
        return dict(samples=rows, preferred_scale=scales)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--monitors", action="store_true", help="Simular el traslado guiado A → B → A"
    )
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    checksum = digest(binary)
    args.output.mkdir(parents=True)
    for n in range(1, 4):
        with TemporaryDirectory() as tmp:
            data = measure(binary, Path(tmp).resolve(), monitors=args.monitors)
        if digest(binary) != checksum:
            raise ValueError("Cambió el ejecutable durante el recorrido")
        meta = dict(
            binary=checksum,
            compositor=run("sway", "-v"),
            config=config(),
            **data,
        )
        (args.output / f"run{n}.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
