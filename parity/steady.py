"""Laboratorio Qt de escritorio. Medir seis documentos con y sin Aurora."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

from fixture import digest, files
from process_metrics import Tree, document
from steady_report import PLATFORMS, check, report, schedule


AURORA = Path(__file__).resolve().parents[1] / "examples/aurora"


def read_marker(process, executor, expected):
    line = executor.submit(process.stdout.readline).result(timeout=55)
    if line.rstrip() != expected:
        raise ValueError(f"La sonda no alcanzó {expected!r}, recibió {line[:80]!r}")


def observe(cmd, env, receipt):
    with ThreadPoolExecutor(max_workers=2) as executor:
        start = monotonic()
        with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as process:
            try:
                tree = Tree(process.pid, executor)
                try:
                    read_marker(process, executor, b"first")
                    first = round(1000 * (monotonic() - start), 3)
                    read_marker(process, executor, b"idle")
                finally:
                    tree.stop()
                cpu = tree.idle()
                if process.poll() is not None:
                    raise ValueError("La sonda terminó antes de completar el muestreo de CPU")
                receipt.touch(exist_ok=False)
                output, _ = process.communicate(timeout=15)
                if process.returncode:
                    raise subprocess.CalledProcessError(process.returncode, cmd)
                result = json.loads(output)
                return dict(result, first_ms=first, cpu_pct=cpu, rss_kib=tree.peak,
                            rss_samples=tree.count, max_gap_ms=round(1000 * tree.max_gap, 3))
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()


def measure(binary, qpa, width, kib, aurora):
    env = dict(os.environ, QT_QPA_PLATFORM=qpa)
    if qpa == "wayland":
        env.pop("DISPLAY", None)
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "medición 東京.txt"
        content = document(width, kib)
        path.write_bytes(content)
        cmd = [binary, path, *([AURORA] if aurora else [])]
        row = observe(cmd, env, path.with_suffix(".txt.done"))
        if path.read_bytes() != content or row["document"] != hashlib.sha256(content).hexdigest():
            raise ValueError("El texto en memoria o el archivo de prueba cambió")
    if row["qpa"] != qpa or row["aurora"] is not aurora:
        raise ValueError("La plataforma o el tema difieren de los solicitados")
    return row


def metadata(binary, qpa):
    import psutil

    return dict(system=platform.system(), os_version=platform.release(), machine=platform.machine(),
                psutil=psutil.__version__, qpa=qpa, binary=digest(binary), aurora=files(AURORA),
                probe=digest(Path(__file__)), metrics=digest(Path(__file__).with_name("process_metrics.py")))


def run(binary, qpa, output):
    info = metadata(binary, qpa)
    rows = []
    for n, width, kib, aurora in schedule():
        print(n, kib, width, "Aurora" if aurora else "base", flush=True)
        row = measure(binary, qpa, width, kib, aurora)
        rows.append(dict(row, line_bytes=width, kib=kib, round=n))
    if metadata(binary, qpa) != info:
        raise ValueError("El entorno o los binarios cambiaron durante la serie")
    data = dict(metadata=info, rows=rows)
    check(data)
    with output.open("x", encoding="utf8") as stream:
        json.dump(data, stream)
        stream.write("\n")
    print(*report(rows), sep="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("qpa", choices=PLATFORMS.get(platform.system(), ()))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Indica un archivo nuevo")
    run(args.binary.resolve(strict=True), args.qpa, args.output)
