"""Repetir el piloto de Qt en Linux y observar el hilo principal sin recompilar."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic_ns

from fixture import digest, files
from sway_session import CONFIG
from transition import AURORA, CASES, document, measure
from varied import session
from x11 import run as command


class Observer:
    """El primer contador de schedstat es tiempo de ejecución, el segundo espera en cola."""

    def __init__(self):
        self.samples = []

    def counters(self):
        runtime, queued, _ = self.path.read_text("ascii").split()
        return int(runtime), int(queued)

    def begin(self, pid):
        self.path = Path("/proc") / str(pid) / "schedstat"
        self.runtime, self.queued = self.counters()
        self.previous = monotonic_ns()
        self.gap = self.count = 0

    def poll(self):
        now = monotonic_ns()
        self.gap = max(self.gap, now - self.previous)
        self.previous = now
        self.count += 1

    def finish(self):
        runtime, queued = self.counters()
        self.samples.append(dict(thread_ns=runtime - self.runtime, queued_ns=queued - self.queued,
                                 max_gap_ns=self.gap, polls=self.count))


def scenario(base):
    if base is None:
        return "aurora", 65536, 10240
    width, kib = base
    if (width, kib) not in CASES or kib * 1024 // width <= 40:
        raise ValueError("Elegir una carga de la matriz con avance de página")
    return "base", width, kib


def run(binary, output, wayland, base):
    from Xlib import display

    theme, width, kib = scenario(base)
    data = document(width, kib)
    sources = ("transition_pauses", "transition", "varied", "process_metrics", "x11")
    meta = dict(qt=digest(binary), theme=theme, width=width, kib=kib,
                probes={name: digest(Path(__file__).with_name(name + ".py")) for name in sources})
    if theme == "aurora":
        meta["aurora"] = files(AURORA)
    if wayland:
        meta.update(compositor=command("sway", "-v"), config=CONFIG,
                    sway=digest(Path(__file__).with_name("sway_session.py")))
    rows = []
    server = display.Display()
    try:
        for n in range(1, 4):
            with session(binary, wayland, theme=theme) as (path, cmd, env, screen):
                for profile in ("new", "reuse"):
                    observer = Observer()
                    row = measure(server, cmd, env, path, data, theme, True, screen, observer=observer)
                    rows.append(dict(round=n, profile=profile, trace=observer.samples, **row))
                    print(n, profile, max(row["samples_ms"]), flush=True)
    finally:
        server.close()
    with output.open("x", encoding="utf8") as stream:
        json.dump(dict(metadata=meta, rows=rows), stream)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--base", nargs=2, type=int, metavar=("WIDTH", "KIB"),
                        help="Usar el tema base y un documento de la matriz con AvPág")
    args = parser.parse_args()
    try:
        scenario(args.base)
    except ValueError as error:
        parser.error(str(error))
    if args.output.exists():
        parser.error("Usar una ruta de salida nueva")
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        run(args.binary, args.output, args.wayland, args.base)
    else:
        subprocess.run(
            ["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96", sys.executable, *sys.argv],
            env=dict(os.environ, VRS_PRIVATE_XVFB="1"), check=True,
        )
