"""Ensayar instalación, actualización, retorno y retirada de paquetes locales de VRS con pacman."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile
import tempfile

from check_install import digest
from compare_arch import BINARY, REQUIRED, checked_digest, inspect
from smoke_install import run as smoke


NAME = "vrs-qt-preview"
DEPS = ("qt6-base", "gcc-libs", "glibc")
NOTICES = f"usr/share/licenses/{NAME}/"


@dataclass(frozen=True)
class Package:
    path: Path
    version: str
    files: dict
    checksum: str


def payload(entries):
    files = {}
    for name, (directory, mode, _, _, _, checksum) in entries.items():
        if name in (".BUILDINFO", ".MTREE", ".PKGINFO"):
            continue
        if not (name.startswith(NOTICES) or name in REQUIRED or directory and
                (NOTICES.startswith(name + "/") or name in ("usr/bin", "usr/share/applications"))):
            raise ValueError(f"Ruta ajena a VRS en el paquete · {name}")
        if mode & 0o7000 or (name == BINARY and not mode & 0o100):
            raise ValueError(f"Permisos inesperados · {name}")
        if not directory:
            files[name] = (mode, checksum)
    return files


def inventory(root):
    files = {}
    for path in root.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("Entrada inesperada en la raíz de prueba")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = (path.stat().st_mode & 0o7777, digest(path))
    return files


class Transaction:
    """Pacman usa su propia raíz, base, configuración sin repositorios y registro."""

    def __init__(self, work):
        self.root = work / "root"
        self.root.mkdir()
        config = work / "pacman.conf"
        config.write_text("[options]\nArchitecture = auto\n", encoding="utf8")
        self.command = ["fakeroot", "--", "pacman", "--noconfirm", "--config", config,
                        "--root", self.root, "--logfile", work / "pacman.log"]
        for option in ("dbpath", "cachedir", "hookdir"):
            directory = work / option
            directory.mkdir()
            self.command.extend(["--" + option, directory])
        self.owner_warnings = 0

    def run(self, *args, rejected=False):
        result = subprocess.run([*self.command, *args], env=dict(os.environ, LC_ALL="C"),
                                capture_output=True, text=True, timeout=60)
        if result.returncode != int(rejected):
            raise ValueError(f"Resultado inesperado de pacman · {result.returncode} · "
                             f"{result.stdout[-500:]} {result.stderr[-500:]}")
        if not rejected:
            for line in result.stderr.splitlines():
                if "Can't set user=0/group=0" in line:
                    self.owner_warnings += 1
                elif line.strip() and not line.startswith(f"warning: downgrading package {NAME} "):
                    raise ValueError(line)
        return result

    def stage(self, source, directory):
        checksum = checked_digest(source)
        directory.mkdir()
        package = shutil.copyfile(source, directory / source.name)
        if digest(package) != checksum:
            raise ValueError("La copia del paquete no coincide")
        files = payload(inspect(package)[0])
        name, version = self.run("-Qp", package).stdout.split()
        if name != NAME:
            raise ValueError("Se esperaba el paquete de VRS")
        return Package(package, version, files, checksum)

    def verify(self, package, kept, qpa):
        if self.run("-Q", NAME).stdout.strip() != f"{NAME} {package.version}":
            raise ValueError("Versión instalada inesperada")
        self.run("-Qkk", NAME)
        if inventory(self.root) != kept | package.files:
            raise ValueError("Contenido instalado inesperado")
        diagnostic = smoke(self.root / "usr", "Linux", qpa, "x86_64")
        if diagnostic["binary"] != package.files[BINARY][1]:
            raise ValueError("El diagnóstico corresponde a otro ejecutable")
        return diagnostic

    def exercise(self, current, previous, qpa):
        if previous and int(subprocess.check_output(["vercmp", previous.version, current.version])) >= 0:
            raise ValueError("El paquete anterior debe tener una versión menor")
        # La raíz vacía debe rechazar el paquete sin las dependencias de la receta.
        missing = self.run("-U", "--noscriptlet", current.path, rejected=True)
        if not all(dep in missing.stderr + missing.stdout for dep in DEPS) or inventory(self.root):
            raise ValueError("La prueba de dependencias no produjo el rechazo esperado")
        virtual = [arg for dep in DEPS for arg in ("--assume-installed", dep)]
        install = ["-U", "--noscriptlet", *virtual]
        # Un archivo sin dueño que ocupa la ruta del editor debe sobrevivir al conflicto.
        foreign = self.root / BINARY
        foreign.parent.mkdir(parents=True, exist_ok=True)
        # Directorios compartidos del sistema, independientemente de la umask.
        foreign.parent.parent.chmod(0o755)
        foreign.parent.chmod(0o755)
        foreign.write_bytes(b"documento ajeno\r\n")
        before = inventory(self.root)
        conflict = self.run(*install, current.path, rejected=True)
        if BINARY not in conflict.stderr + conflict.stdout or inventory(self.root) != before:
            raise ValueError("Falló la protección del archivo ajeno")
        foreign.rename(foreign.with_name("ajeno.txt"))
        kept = inventory(self.root)
        steps = [("install", current)] if previous is None else [
            ("install", previous), ("upgrade", current), ("rollback", previous)]
        results = []
        for action, package in steps:
            self.run(*install, package.path)
            diagnostic = self.verify(package, kept, qpa)
            results.append(dict(action=action, version=package.version, archive=package.checksum,
                                installed_files=len(package.files), diagnostic=diagnostic))
        self.run("-R", "--noscriptlet", NAME)
        absent = self.run("-Q", NAME, rejected=True)
        if inventory(self.root) != kept or NAME not in absent.stderr:
            raise ValueError("La retirada dejó residuos o alteró el archivo ajeno")
        return dict(steps=results, removed=True, conflict_rejected=True, missing_rejected=True,
                    owner_warnings=self.owner_warnings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--previous", type=Path, help="Paquete anterior para probar la vuelta atrás")
    parser.add_argument("--linux", choices=("offscreen", "xcb", "wayland"), default="offscreen")
    parser.add_argument("--simulate-deps", action="store_true",
                        help="Laboratorio sin base de Arch. Omitir la consulta al sistema con pacman -T")
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64" or os.geteuid() == 0:
        parser.error("Se requiere una cuenta sin privilegios en Linux x86_64")
    if args.linux == "xcb" and not os.environ.get("DISPLAY"):
        parser.error("Falta DISPLAY para probar xcb")
    if args.linux == "wayland" and not all(os.environ.get(key) for key in
                                           ("WAYLAND_DISPLAY", "XDG_RUNTIME_DIR")):
        parser.error("Se requiere una sesión Wayland")
    try:
        if not args.simulate_deps:
            subprocess.run(["pacman", "-T", *DEPS], check=True)
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            trial = Transaction(work)
            current = trial.stage(args.package.resolve(strict=True), work / "current")
            previous = (trial.stage(args.previous.resolve(strict=True), work / "previous")
                        if args.previous else None)
            report = trial.exercise(current, previous, args.linux)
    except (OSError, ValueError, EOFError, tarfile.TarError, subprocess.SubprocessError) as error:
        parser.error(str(error))
    report.update(host_deps_checked=not args.simulate_deps, virtual_dependencies=DEPS)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
