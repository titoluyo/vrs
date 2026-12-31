"""Probar Qt y recuperar con egui de la misma compilación o de una anterior en Arch."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import tempfile

from check_install import digest
from compare_arch import checked_digest
from native_prompts import recovery_options
from native_recovery import guided, recovery_cases, rollback_info, write_report


ROOT = Path(__file__).resolve().parents[1]
TARGET = "x86_64-unknown-linux-gnu"


def desktop_backend(requested):
    if requested is None:
        requested = "wayland" if os.environ.get("WAYLAND_DISPLAY") else "xcb"
    required = ("WAYLAND_DISPLAY", "XDG_RUNTIME_DIR") if requested == "wayland" else ("DISPLAY",)
    for key in required:
        if not os.environ.get(key):
            raise ValueError(f"Falta {key}. Ejecuta la prueba desde una terminal del escritorio.")
    return requested


def source_for(package, revision):
    # makepkg --clean deja el tar de git archive junto a la receta generada.
    archives = list(package.parent.glob("vrs-*.tar"))
    if len(archives) != 1:
        raise ValueError("Se esperaba un único archivo fuente de packaging/arch/build.sh")
    archive = archives[0]
    with archive.open("rb") as stream:
        commit = subprocess.check_output(["git", "get-tar-commit-id"], stdin=stream).decode().strip()
    if commit != revision:
        raise ValueError("Las fuentes de la compilación no corresponden a la revisión inicial")
    checksum = digest(archive)
    recipe = (package.parent / "PKGBUILD").read_text("utf8")
    if f"sha256sums=('{checksum}')" not in recipe.splitlines():
        raise ValueError("La suma de las fuentes difiere de la que comprobó makepkg")
    return archive, checksum


def build_desktop(archive, directory):
    subprocess.run(["bsdtar", "-xf", archive, "-C", directory], check=True)
    # Aislar los artefactos de Cargo de los de la copia de trabajo.
    target = directory / "target"
    subprocess.run(
        ["cargo", "build", "--release", "--locked", "-p", "vrs-desktop",
         "--target", TARGET, "--target-dir", target],
        cwd=directory / "vrs", check=True,
        env=dict(os.environ, CARGO_BUILD_JOBS=os.environ.get("CARGO_BUILD_JOBS") or "4"),
    )
    return target / TARGET / "release/vrs-desktop"


def prepare(package, revision):
    checksum = checked_digest(package)
    archive, source_hash = source_for(package, revision)
    fallback = package.parent / "vrs-desktop"
    with tempfile.TemporaryDirectory(dir=package.parent) as scratch:
        desktop = build_desktop(archive, Path(scratch))
        if digest(archive) != source_hash or checked_digest(package) != checksum:
            raise ValueError("Las fuentes o el paquete cambiaron durante la compilación")
        with desktop.open("rb") as source, fallback.open("xb") as target:
            shutil.copyfileobj(source, target)
        fallback.chmod(0o700)
    info = dict(revision=revision, archive=checksum, source_sha256=source_hash,
                desktop_sha256=digest(fallback))
    with (package.parent / "session.json").open("x", encoding="utf8") as output:
        json.dump(info, output, indent=2)


def verified_session(package):
    raw = (package.parent / "session.json").read_bytes()
    info = json.loads(raw)
    if (not isinstance(info, dict) or not isinstance(info.get("revision"), str)
            or not re.fullmatch("[0-9a-f]{40}", info["revision"])):
        raise ValueError("Revisión de sesión inválida")
    _, source_hash = source_for(package, info["revision"])
    if (source_hash != info.get("source_sha256") or checked_digest(package) != info.get("archive")
            or digest(package.parent / "vrs-desktop") != info.get("desktop_sha256")):
        raise ValueError("Los archivos del ensayo ya no coinciden con la compilación")
    return info, hashlib.sha256(raw).hexdigest()


def trial(package, qpa, fallback=None, *, full_input=False, ime=False, conflict=False, clipboard=False):
    info, index = verified_session(package)
    selected = info
    desktop = package.parent / "vrs-desktop"
    if fallback is not None:
        selected, previous_index = verified_session(fallback)
        rollback = rollback_info(
            info["revision"], selected["revision"], info["desktop_sha256"],
            selected["desktop_sha256"], previous_index,
        )
        rollback.update(previous_source_sha256=selected["source_sha256"],
                        previous_archive=selected["archive"])
        desktop = fallback.parent / "vrs-desktop"
    # Una repetición conserva incluso el directorio de un intento interrumpido.
    directory = Path(tempfile.mkdtemp(prefix="ensayo-", dir=package.parent))
    output = directory / "prueba"
    cases = recovery_cases(True, full_input=full_input, ime=ime, clipboard=clipboard)
    report = guided(package, output, "Linux", qpa, cases, desktop=desktop, conflict=conflict)
    if (report["archive"] != info["archive"]
            or report["binaries"]["vrs-desktop"] != selected["desktop_sha256"]):
        raise ValueError("Se probaron binarios distintos a los compilados")
    if verified_session(package)[1] != index:
        raise ValueError("El índice actual cambió durante el ensayo")
    if fallback is not None:
        if verified_session(fallback)[1] != previous_index:
            raise ValueError("El índice anterior cambió durante el ensayo")
        report["rollback"] = rollback
    report.update(revision=info["revision"], source_sha256=info["source_sha256"], index=index)
    write_report(output, report)
    return output / "report.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--linux", choices=("xcb", "wayland"), help="Por defecto se prefiere Wayland")
    parser.add_argument("--repeat", type=Path, metavar="PAQUETE",
                        help="Repetir con un paquete local de confianza de este lanzador")
    parser.add_argument("--fallback", type=Path, metavar="PAQUETE_ANTERIOR",
                        help="Usar el egui de otra compilación local de este lanzador")
    recovery_options(parser)
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64" or os.geteuid() == 0:
        parser.error("Ejecuta como usuario normal en Arch Linux x86_64")
    try:
        qpa = desktop_backend(args.linux)
    except ValueError as error:
        parser.error(str(error))
    fallback = args.fallback.resolve(strict=True) if args.fallback else None
    if args.repeat:
        package = args.repeat.resolve(strict=True)
    else:
        revision = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT).decode().strip()
        if fallback is not None and verified_session(fallback)[0]["revision"] == revision:
            parser.error("Se requiere otra revisión para egui")
        package = Path(subprocess.check_output(
            ["bash", "packaging/arch/build.sh"], cwd=ROOT, text=True
        ).strip()).resolve(strict=True)
        prepare(package, revision)
    print("Para repetir desde la raíz sin recompilar", flush=True)
    repeat = ["python3", "scripts/arch_session.py", "--linux", qpa, "--repeat", str(package)]
    if fallback is not None:
        repeat.extend(["--fallback", str(fallback)])
    if args.full_input:
        repeat.append("--full-input")
    if args.clipboard:
        repeat.append("--clipboard")
    if args.ime:
        repeat.append("--ime")
    if args.conflict:
        repeat.append("--conflict")
    print(shlex.join(repeat), flush=True)
    print(trial(package, qpa, fallback, full_input=args.full_input, ime=args.ime,
                conflict=args.conflict, clipboard=args.clipboard))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"No se completó el ensayo · {error}. "
                         "Sin un recorrido completo no se escribe report.json.") from error
