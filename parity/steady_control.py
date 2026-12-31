"""Repetir el caso de 10 MiB con Aurora con y sin el muestreo externo de RSS en X11."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from process_metrics import document
from steady import AURORA, metadata, observe
from steady_report import latency


def repeat(binary):
    info = metadata(binary, "xcb")
    content = document(128, 10240)
    env = dict(os.environ, QT_QPA_PLATFORM="xcb")
    rows = []
    for monitor in (True, False, False, True) * 2:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "medición 東京.txt"
            path.write_bytes(content)
            data = observe([binary, path, AURORA], env, path.with_suffix(".txt.done"), monitor=monitor)
            if (path.read_bytes() != content or data["document"] != sha256(content).hexdigest()
                    or data["qpa"] != "xcb" or not data["aurora"] or len(data["samples"]) != 42):
                raise ValueError("La ejecución difiere del caso previsto")
            samples = data["samples"]
            print(monitor, latency(samples[2:22]), latency(samples[22:]), flush=True)
            rows.append(dict(data, monitor=monitor))
    if metadata(binary, "xcb") != info:
        raise ValueError("Cambió el entorno durante la contraprueba")
    return dict(metadata=info, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Indica un archivo nuevo")
    result = repeat(args.binary.resolve(strict=True))
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream)
        stream.write("\n")
