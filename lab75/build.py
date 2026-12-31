"""Construir y verificar los prototipos con el toolchain nativo."""

import argparse
from pathlib import Path
import os
import shutil
import subprocess

LAB = Path(__file__).resolve().parent
OUT = LAB.parent / "target" / "lab75"


def run(*command, cwd=LAB):
    print(*command, flush=True)
    subprocess.run(command, check=True, cwd=cwd)


def build(app):
    crate = LAB / app
    run("cargo", "fmt", "--all", "--", "--check", cwd=crate)
    run("cargo", "build", "--release", "--locked", cwd=crate)
    run("cargo", "test", "--release", "--locked", cwd=crate)
    run(
        "cargo",
        "clippy",
        "--release",
        "--locked",
        "--all-targets",
        "--",
        "-D",
        "warnings",
        cwd=crate,
    )
    if app == "qt":
        cmake = OUT / "qt"
        dest = OUT / "release"
        run(
            "cmake",
            "-S",
            crate,
            "-B",
            cmake,
            "-DCMAKE_BUILD_TYPE=Release",
            f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY={dest}",
            f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY_RELEASE={dest}",
        )
        run("cmake", "--build", cmake, "--config", "Release")
        shutil.copyfile(crate / "Scene.qml", dest / "Scene.qml")


def main():
    parser = argparse.ArgumentParser()
    apps = ["egui", "gpui", "fast", "slint", "qt"]
    parser.add_argument("--apps", choices=apps, nargs="+", default=apps)
    args = parser.parse_args()
    os.environ["CARGO_TARGET_DIR"] = str(OUT)
    build("common")
    for app in args.apps:
        build(app)


if __name__ == "__main__":
    main()
