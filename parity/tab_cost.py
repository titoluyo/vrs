"""Comparar compilaciones de tab-bench en un Xvfb privado con AT-SPI activo."""

import argparse
import itertools
import json
import math
import os
from pathlib import Path
import platform
from statistics import median
import tempfile


def schedule(repeat):
    if repeat:
        for trial in range(1, 13):
            order = ("base", "seven") if trial % 2 else ("seven", "base")
            for version in order:
                yield trial, 16, version
    else:
        for trial, order in enumerate(itertools.permutations(("base", "three", "seven")), 1):
            for tabs in (2, 4, 8, 16):
                for version in order:
                    yield trial, tabs, version


def run(binary, tabs):
    # wait4 separa el pico de RSS de cada proceso del de los demás ensayos.
    with tempfile.TemporaryFile() as stream:
        pid = os.posix_spawn(binary, [binary, "-platform", "xcb", str(tabs)], os.environ,
                             file_actions=[(os.POSIX_SPAWN_DUP2, stream.fileno(), 1)])
        _, status, usage = os.wait4(pid, 0)
        if status:
            raise ValueError(f"Falló tab-bench · {os.waitstatus_to_exitcode(status)}")
        stream.seek(0)
        return dict(json.load(stream), rss_kib=usage.ru_maxrss)


def summarize(rows, repeat=False):
    groups = {}
    for (trial, tabs, version), row in zip(schedule(repeat), rows, strict=True):
        limit = {"base": 1, "three": 3, "seven": 7}[version]
        if ((row["trial"], row["tabs"], row["version"]) != (trial, tabs, version)
                or not row["reader"] or row["qt"] != rows[0]["qt"]
                or row["retained"] != min(tabs - 1, limit) or row["rss_kib"] <= 0
                or len(row["ns"]) != 48 or min(row["ns"]) <= 0):
            raise ValueError(f"Muestra incompleta o incompatible · {version}, {tabs}, {trial}")
        groups.setdefault((tabs, version), []).append(row)
    for key, samples in groups.items():
        times = sorted(t for row in samples for t in row["ns"])
        yield (*key, median(times) / 1e6, times[math.ceil(.95 * len(times)) - 1] / 1e6,
               median(row["rss_kib"] for row in samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--three", type=Path)
    parser.add_argument("--seven", type=Path)
    parser.add_argument("--repeat", action="store_true", help="Alternar dos versiones con 16 pestañas")
    args = parser.parse_args()
    if args.base or args.three or args.seven:
        if platform.system() != "Linux" or not args.base or not args.seven or not (args.repeat or args.three):
            parser.error("Se requiere Linux, --base, --seven y, salvo en la repetición, --three")
        with args.output.open("x", encoding="utf8") as stream:
            for trial, tabs, version in schedule(args.repeat):
                row = run(str(getattr(args, version).resolve(strict=True)), tabs)
                print(json.dumps(dict(row, trial=trial, version=version)), file=stream, flush=True)
    rows = [json.loads(line) for line in args.output.read_text("utf8").splitlines()]
    for tabs, version, p50, p95, rss in summarize(rows, args.repeat):
        print(f"{tabs} {version} · p50 {p50:.2f} ms · p95 {p95:.2f} ms · RSS {rss:g} KiB")


if __name__ == "__main__":
    main()
