"""Comprobaciones dentro de la imagen de ejecución desechable de Debian 13."""

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile

from check_recovery import unpack
from check_install import digest
from linux_candidate import PRODUCTS, verify, write_json
from native_recovery import rollback_info
from smoke_install import run as relocate


def runtime_packages(packages):
    forbidden = {
        name
        for name in packages
        if name.endswith("-dev")
        or name in {"cargo", "rustc", "cmake", "gcc", "g++", "qmake6"}
    }
    if forbidden:
        raise ValueError(f"Herramientas de desarrollo presentes · {sorted(forbidden)}")
    return {
        name: version
        for name, version in packages.items()
        if name.startswith(("libqt6", "qt6-", "fonts-", "libgl", "libegl"))
        or name in {"xvfb", "weston", "libwayland-client0", "libc6", "python3"}
    }


def inspect():
    if os.getuid() == 0 or platform.machine() != "x86_64":
        raise RuntimeError("Se requiere una cuenta sin privilegios en Debian x64")
    interfaces = sorted(name for _, name in socket.if_nameindex())
    if interfaces != ["lo"] or not os.statvfs("/").f_flag & os.ST_RDONLY:
        raise RuntimeError("Se requiere el contenedor sin red y con raíz de solo lectura")
    for tool in ("cargo", "rustc", "gcc", "g++", "cmake", "qmake6", "moc"):
        if shutil.which(tool):
            raise RuntimeError(f"Herramienta en PATH · {tool}")
    installed = subprocess.check_output(
        ["dpkg-query", "-W", "-f", r"${Package}\t${Version}\n"], text=True
    )
    packages = dict(line.split("\t") for line in installed.splitlines())
    return dict(
        debian=Path("/etc/debian_version").read_text().strip(),
        uid=os.getuid(),
        interfaces=interfaces,
        read_only_root=True,
        host=platform.machine(),
        packages=runtime_packages(packages),
    )


def validate_pair(manifests):
    versions = {(item["revision"], item["lock"]) for item in manifests.values()}
    if len(versions) != 1:
        raise ValueError("Los candidatos proceden de revisiones o dependencias distintas")


def load_pair(source, root):
    index = source / "packages.json"
    packages = json.loads(index.read_bytes())
    validate_pair(unpack(source, root, packages))
    return packages, digest(index)


def rollback(current, previous, dest, old_hash):
    """Seleccionar el Qt actual y el egui conservado sin modificar los dos índices."""
    qt = current["vrs-qt"]
    desktop = previous["vrs-desktop"]
    info = rollback_info(qt["revision"], desktop["revision"], current["vrs-desktop"]["binary"],
                         desktop["binary"], old_hash)
    selected = {"vrs-qt": qt, "vrs-desktop": desktop}
    dest.mkdir()
    for product, source in (("vrs-qt", Path.cwd()), ("vrs-desktop", Path("previous"))):
        shutil.copyfile(source / f"{product}.tar.gz", dest / f"{product}.tar.gz")
    write_json(dest / "packages.json", selected)
    info["selected_index_sha256"] = digest(dest / "packages.json")
    return selected, info


def profile(qpa, source, index, *, clipboard=False):
    output = Path(qpa).resolve()
    cmd = [sys.executable, "scripts/check_recovery.py", source, qpa, "--relocate"]
    if clipboard:
        cmd.append("--clipboard")
    if qpa == "wayland":
        cmd.extend(["--weston", "/usr/bin/weston"])
    try:
        subprocess.run(cmd, timeout=150, check=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        for log in sorted(output.rglob("*.log")):
            print(log.name, log.read_text(errors="replace")[-2000:], file=sys.stderr)
        raise
    for name in PRODUCTS:
        verify(output / name, index[name])
    smoke = json.loads((output / "relocation.json").read_text())
    if smoke["binary"] != index["vrs-qt"]["binary"] or smoke["qpa"] != qpa:
        raise ValueError("La instalación reubicada difiere del candidato")
    report = dict(
        relocation=smoke,
        recovery=json.loads((output / "recovery.json").read_text()),
    )
    if clipboard:
        report["clipboard"] = json.loads((output / "clipboard.json").read_text())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fallback", action="store_true")
    parser.add_argument("--clipboard", action="store_true")
    args = parser.parse_args()
    report = inspect()
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        source = Path.cwd()
        packages, report["index_sha256"] = load_pair(source, root / "current")
        if args.fallback:
            previous, old_hash = load_pair(Path("previous"), root / "previous")
            source = root / "selected"
            packages, report["rollback"] = rollback(packages, previous, source, old_hash)
        report["offscreen"] = relocate(root / "current/vrs-qt", "Linux", "offscreen")
        for qpa in ("xcb", "wayland"):
            report[qpa] = profile(qpa, source, packages, clipboard=args.clipboard)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
