"""Contraprueba de Qt con fragmentos Unicode distintos en cada fila."""

import argparse
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from fixture import digest
from sway_session import CONFIG, nested
from transition import configure, document, launch, measure, wait, window
from x11 import run as command, xd


def varied(width=65536, rows=160):
    def line(row):
        # Números de longitud fija. Cada segmento de 512 unidades contiene
        # varios pares fila/palabra y conserva la mezcla de escrituras.
        def piece(word):
            return f"{row:03}-{word:04} café e\u0301 東京 🌍 ".encode()

        count, tail = divmod(width - 2, len(piece(0)))
        return b"".join(piece(i) for i in range(count)) + b"." * tail + b"\r\n"

    return b"".join(line(i) for i in range(rows))


@contextmanager
def session(binary, wayland, *, theme="aurora"):
    with TemporaryDirectory() as tmp:
        out = Path(tmp) / "out"
        path, cmd, env = configure(out, "qt", binary.resolve(), theme, False)
        with (nested(out, Path(tmp), env) if wayland else nullcontext()) as screen:
            yield path, cmd, env, screen


def idle(cmd, env, path, data, screen):
    # Mantener la aplicación abierta incluso después de terminar el índice.
    path.write_bytes(data)
    samples = []
    with launch(cmd + [path], env) as (proc, tree):
        if screen:
            wait(proc, lambda: "a.txt" in screen.title(), "ventana Wayland", 0.01)
            if not screen.focused():
                raise ValueError("Sin foco en el cliente Wayland")
        else:
            w = wait(proc, window, "ventana", 0.01)
            xd("windowsize", w, 1280, 800, "windowmove", w, 0, 0, "windowfocus", w)
        for _ in range(35):
            samples.append(dict(cpu_pct=tree.idle(), rss_kib=tree.peak))
        if proc.poll() is not None or path.read_bytes() != data:
            raise RuntimeError("El editor se cerró o alteró el documento")
    return samples


def order():
    for n in range(1, 5):
        for label in (("before", "after") if n % 2 else ("after", "before")):
            yield n, label


def run(binary, output, control, wayland):
    from Xlib import display

    files = {"varied": varied()}
    binaries = {"after": binary}
    if control:
        files["repeat"] = document(65536, 10240)
        binaries["before"] = control
    rows = []
    final = {}
    server = display.Display()
    try:
        series = order() if control else [(n, "after") for n in range(1, 4)]
        for n, label in series:
            for case, data in files.items():
                with session(binaries[label], wayland) as (path, cmd, env, screen):
                    row = measure(server, cmd, env, path, data, "aurora", True, screen)
                    if control:
                        row.update(build=label, case=case)
                    rows.append(dict(round=n, **row))
                    print(rows[-1], flush=True)
        if control:
            for label, exe in binaries.items():
                with session(exe, wayland) as (path, cmd, env, screen):
                    final[label] = idle(cmd, env, path, files["varied"], screen)
    finally:
        server.close()
    metadata = dict(probe=digest(Path(__file__)), transition=digest(Path(__file__).with_name("transition.py")))
    metadata["metrics"] = digest(Path(__file__).with_name("process_metrics.py"))
    if wayland:
        metadata.update(compositor=command("sway", "-v"), config=CONFIG,
                        sway=digest(Path(__file__).with_name("sway_session.py")))
    result = dict(qt=digest(binary), rows=rows, metadata=metadata)
    if control:
        result.update(control=digest(control), idle=final)
    with output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--control",
        type=Path,
        help="Comparar los dos ejecutables Qt y observar 35 s sin entrada",
    )
    parser.add_argument("--wayland", action="store_true", help="Cliente nativo en Sway anidado")
    args = parser.parse_args()
    if os.environ.get("VRS_PRIVATE_XVFB") == "1" and os.environ.get("XAUTHORITY"):
        run(args.binary, args.output, args.control, args.wayland)
    else:
        subprocess.run(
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
