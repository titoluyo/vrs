"""Comprobar la sonda nativa sin pantalla ni umbrales de rendimiento."""

import argparse
from pathlib import Path
import sys

from steady import measure
from steady_report import check_resources


def smoke(build, arch):
    binary = build / ("Release/steady-bench.exe" if sys.platform == "win32" else "steady-bench")
    row = measure(binary.resolve(strict=True), "offscreen", 128, 100, False, isolated=True)
    check_resources(row, "process")
    if row["arch"] != arch or len(row["samples"]) != 42:
        raise ValueError(f"Arquitectura {row['arch']} o serie de edición inesperada")
    print(row["arch"], row["qt"], row["document"], row["process"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("arch", choices=("x86_64", "arm64"))
    args = parser.parse_args()
    smoke(args.build, args.arch)
