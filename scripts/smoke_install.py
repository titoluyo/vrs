"""Ejecuta una copia reubicada de un paquete interno de confianza sin las rutas del SDK."""

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

from check_install import check_link, digest, layout, qt_modules


def environment(home, system, qpa):
    env = dict(
        HOME=str(home),
        TMPDIR=str(home),
        TMP=str(home),
        TEMP=str(home),
        QT_QPA_PLATFORM=qpa,
        VRS_INSTALL_REPORT="1",
        LANG="C.UTF-8",
    )
    if system == "Windows":
        root = Path(os.environ["SystemRoot"])
        env.update(
            SystemRoot=str(root),
            WINDIR=str(root),
            USERPROFILE=str(home),
            APPDATA=str(home),
            LOCALAPPDATA=str(home),
            PATH=os.pathsep.join(map(str, [root / "System32", root])),
        )
    else:
        env["PATH"] = "/usr/bin:/bin"
    if qpa == "xcb":
        env["DISPLAY"] = os.environ["DISPLAY"]
        if "XAUTHORITY" in os.environ:
            env["XAUTHORITY"] = os.environ["XAUTHORITY"]
    if qpa == "wayland":
        env["WAYLAND_DISPLAY"] = os.environ["WAYLAND_DISPLAY"]
        env["XDG_RUNTIME_DIR"] = os.environ["XDG_RUNTIME_DIR"]
    return env


def relocate(root, dest, system):
    if dest.is_relative_to(root):
        raise ValueError("El destino de prueba debe estar fuera del paquete")
    layout(root, system)
    # Los frameworks de macOS usan enlaces relativos a Versions/Current.
    for entry in root.rglob("*"):
        if entry.is_symlink():
            check_link(entry, root)
    shutil.copytree(root, dest, symlinks=True)
    return layout(dest, system)


def read_report(home, qpa):
    data = json.loads((home / "installation.json").read_text("utf8"))
    validate_runtime(data, qpa)
    return data


def validate_runtime(data, qpa):
    fields = ("qt", "qt_build", "qt_arch", "system_arch", "kernel", "product", "version")
    if (
        not isinstance(data, dict)
        or data.get("qpa") != qpa
        or not all(isinstance(data.get(k), str) and data[k] for k in fields)
        or not data["qt"].startswith("6.")
        or not data["qt_build"].startswith("6.")
    ):
        raise ValueError(f"Diagnóstico de Qt incompatible con {qpa}")
    if qpa == "cocoa" and not isinstance(data.get("translated"), bool):
        raise ValueError("Falta la comprobación de Rosetta en el propio editor")
    if qpa == "windows" and data.get("abi") not in ("msvc", "mingw"):
        raise ValueError("ABI de Windows desconocida")


def windows_host(version):
    # Windows 11 y Windows Server pueden comunicar el mismo número de compilación.
    major, minor, build = version.platform_version
    return dict(
        build=build,
        product_type=version.product_type,
        windows_11=version.product_type == 1 and (major, minor) == (10, 0) and build >= 22000,
    )


def check_abi(runtime, system, expected_arch=None):
    arch = runtime["qt_arch"]
    if arch != runtime["system_arch"]:
        raise ValueError(f"Qt {arch} en un sistema {runtime['system_arch']}")
    if expected_arch is not None and arch != expected_arch:
        raise ValueError(f"El trabajo requiere {expected_arch} y se ejecutó Qt {arch}")
    if system == "Windows":
        if runtime["abi"] != "msvc" or arch != "x86_64":
            raise ValueError("La instalación nativa de Windows requiere MSVC x64")
    if system == "Darwin":
        if runtime["translated"]:
            raise ValueError("El editor se ejecutó mediante Rosetta")
        if arch not in ("arm64", "x86_64"):
            raise ValueError("Se esperaba Qt para macOS Intel o Apple Silicon")


def check_native(runtime, system, expected_arch=None):
    check_abi(runtime, system, expected_arch)
    if system == "Windows":
        runtime["host_os"] = windows_host(sys.getwindowsversion())


def check_windows_arm(runtime, version, cpu):
    # Bajo emulación, el proceso puede ver AMD64 aunque el procesador sea ARM64.
    host = windows_host(version)
    if not host["windows_11"] or cpu != "12":  # Win32_Processor.Architecture
        raise ValueError("Se requiere Windows 11 cliente sobre ARM64")
    if (runtime["qpa"] != "windows" or runtime["abi"] != "msvc"
            or runtime["qt_arch"] != "x86_64" or runtime["system_arch"] not in ("arm64", "x86_64")):
        raise ValueError("Se requiere el paquete de Qt MSVC x64 bajo emulación")
    runtime["host_os"] = dict(host, architecture="arm64", emulation="x86_64")


def run(root, system, qpa, expected_arch=None, *, windows_arm=False):
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        home = work / "profile"
        home.mkdir()
        dest = work / "VRS edición 東京"
        paths = relocate(root, dest, system)
        binary = paths[0]
        initial = digest(binary)
        modules = qt_modules(paths)
        subprocess.run(
            [binary, "--check-install"],
            env=environment(home, system, qpa),
            cwd=home,
            timeout=30,
            check=True,
        )
        runtime = read_report(home, qpa)
        if windows_arm:
            if system != "Windows" or expected_arch not in (None, "x86_64"):
                raise ValueError("Destino incompatible con la sesión de Windows 11 ARM")
            cpu = subprocess.check_output([
                "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                "Get-CimInstance Win32_Processor | Select-Object -ExpandProperty Architecture -Unique",
            ], text=True, timeout=30).strip()
            check_windows_arm(runtime, sys.getwindowsversion(), cpu)
        else:
            check_native(runtime, system, expected_arch)
        if digest(binary) != initial or qt_modules(paths) != modules:
            raise ValueError("La instalación cambió durante la prueba")
        return dict(
            system=system, host=platform.machine(), qpa=qpa, binary=initial,
            runtime=runtime, exit_code=0, modules=modules,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("--linux", choices=("offscreen", "xcb", "wayland"))
    parser.add_argument("--expected-arch", choices=("arm64", "x86_64"))
    args = parser.parse_args()
    system = platform.system()
    if system != "Linux" and args.linux:
        parser.error("--linux requiere Linux")
    qpa = {"Linux": args.linux or "offscreen", "Darwin": "cocoa", "Windows": "windows"}[
        system
    ]
    result = run(args.prefix.resolve(strict=True), system, qpa, args.expected_arch)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
