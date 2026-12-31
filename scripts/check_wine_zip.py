"""Probar exclusivamente ZIP locales de confianza de MinGW en una pantalla privada."""

import argparse
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from cargo_notices import write_json
from check_install import layout
from check_wine import diagnose, environment, recover, run_case
from native_recovery import word_case
from packaged_recovery import editors
from windows_candidate import MINGW


def exercise(index, output, wine, fallback=None):
    root = output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    with editors(index, fallback, root, MINGW) as (qt, desktop, info), TemporaryDirectory(dir=root) as work:
        paths = layout(qt, "Windows")
        apps = {"vrs-qt": paths[0], "vrs-desktop": desktop}
        env = environment(Path(work))
        report = diagnose(wine, root, paths, apps, env)
        report.update(info)
        report["words"] = run_case(wine, root / "words", apps, env, word_case())
        report["recovery"] = [
            recover(wine, root / f"session-{n}", apps, env) for n in range(3)
        ]
    write_json(root / "report.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fallback", type=Path, help="Índice anterior de recuperación")
    parser.add_argument("--wine", default="wine64")
    if os.environ.get("VRS_PRIVATE_XVFB") != "1" or not os.environ.get("XAUTHORITY"):
        parser.error("Se requiere una pantalla Xvfb privada")
    args = parser.parse_args()
    exercise(args.index, args.output, args.wine, args.fallback)
