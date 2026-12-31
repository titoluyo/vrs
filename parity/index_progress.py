"""Comparar la indexación con y sin entrada en Xvfb y Sway anidado."""

import argparse
import json
from pathlib import Path
import subprocess

from fixture import digest
from varied import order, session


def run(control, candidate, output, wayland):
    import resource

    binaries = {"before": control, "after": candidate}
    header = {name: digest(path) for name, path in binaries.items()}
    with output.open("x", encoding="utf8") as stream:
        print(json.dumps(header), file=stream, flush=True)
        for width in (128, 65536):
            for mode in ("idle", "edit"):
                for n, label in order():
                    binary = binaries[label].resolve()
                    with session(binary, wayland) as (_, _, env, _):
                        start = resource.getrusage(resource.RUSAGE_CHILDREN)
                        data = subprocess.check_output([binary, str(width), mode], env=env, timeout=45)
                        end = resource.getrusage(resource.RUSAGE_CHILDREN)
                    cpu = (end.ru_utime - start.ru_utime) + (end.ru_stime - start.ru_stime)
                    sample = json.loads(data)
                    if (sample["qpa"] != ("wayland" if wayland else "xcb")
                            or sample["width"] != width or sample["mode"] != mode):
                        raise ValueError("La sonda ejecutó un perfil distinto")
                    row = dict(round=n, build=label, cpu_ms=round(1000 * cpu, 2), **sample)
                    print(json.dumps(row), file=stream, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wayland", action="store_true")
    args = parser.parse_args()
    run(args.control, args.candidate, args.output, args.wayland)
