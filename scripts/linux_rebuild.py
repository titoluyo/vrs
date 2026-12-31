"""Reconstrucción independiente de candidatos internos desde el HEAD local de confianza."""

import argparse
import filecmp
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from build_paths import check_paths, remap
from cargo_notices import PRODUCTS, ROOT, run
from check_install import digest


def build_env(work, sysroot, epoch):
    env = os.environ.copy()
    for key in ("CARGO_BUILD_BUILD_DIR", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "CARGO_BUILD_RUSTC_WRAPPER", "CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER"):
        env.pop(key, None)
    for key in ("CFLAGS", "CXXFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTFLAGS"):
        env.pop(key, None)
    paths = remap(env, work, sysroot)
    env.update(
        CARGO_NET_OFFLINE="true",
        CARGO_INCREMENTAL="0",
        CARGO_TARGET_DIR=str(work / "build/cargo"),
        SOURCE_DATE_EPOCH=epoch,
    )
    return env, paths


def build(work, revision, destination):
    source = work / "source"
    subprocess.run(["git", "clone", "--quiet", "--no-checkout", ROOT, source], check=True)
    subprocess.run(["git", "checkout", "--quiet", "--detach", revision], cwd=source, check=True)
    epoch = run("git", "show", "-s", "--format=%ct", revision)
    env, paths = build_env(work, Path(run("rustc", "--print", "sysroot")), epoch)

    def execute(*args):
        subprocess.run(args, check=True, cwd=source, env=env)

    output = work / "build"
    prefix = work / "install"
    execute("cmake", "-S", "qt", "-B", output, "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=OFF")
    execute("cmake", "--build", output, "--parallel", env.get("CARGO_BUILD_JOBS", "2"))
    execute("cmake", "--install", output, "--prefix", prefix)
    execute(sys.executable, "scripts/check_install.py", prefix)
    check_paths(prefix / "bin/vrs-qt", paths)
    execute("cargo", "build", "--release", "--offline", "--locked", "-p", "vrs-desktop")
    desktop = output / "cargo/release/vrs-desktop"
    check_paths(desktop, paths)
    execute(sys.executable, "scripts/linux_candidate.py", prefix, desktop, destination)


def compare(first, second):
    expected = {"packages.json", *(name + ".tar.gz" for name in PRODUCTS)}
    for directory in (first, second):
        if {item.name for item in directory.iterdir()} != expected:
            raise ValueError("Se requieren los dos paquetes y su índice")
    for name in sorted(expected):
        if not filecmp.cmp(first / name, second / name, shallow=False):
            raise ValueError(f"Resultados distintos entre compilaciones · {name}")
    index = json.loads((first / "packages.json").read_text("utf8"))
    for name in PRODUCTS:
        if index[name]["archive"] != digest(first / (name + ".tar.gz")):
            raise ValueError(f"El índice no corresponde al paquete · {name}")
    return {name: index[name]["archive"] for name in PRODUCTS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        parser.error("Se requiere Linux x86_64")
    output = args.destination.resolve()
    output.mkdir(parents=True, exist_ok=False)
    revision = run("git", "rev-parse", "HEAD")
    for name in ("one", "two"):
        print(name, revision, flush=True)
        with tempfile.TemporaryDirectory(prefix="vrs-build-") as work:
            build(Path(work).resolve(), revision, output / name)
    print(compare(output / "one", output / "two"))


if __name__ == "__main__":
    main()
