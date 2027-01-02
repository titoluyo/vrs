"""Recuperación guiada con copias locales de confianza, sin SDK ni inyección de teclas."""

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

from check_install import check_macos_desktop, check_windows, digest, qt_modules
from compare_arch import arch_binary, checked_digest
from native_cases import GUIDES, IME_CHECKS, instructions, recovery_case, recovery_cases, spoken, word_case
from native_conflict import run_conflict
from native_ime import linux_input
from native_prompts import confirm, recovery_options, repeat
from smoke_install import environment, relocate, run as smoke


def rollback_info(current, previous, current_binary, previous_binary, previous_index):
    if current == previous or current_binary == previous_binary:
        raise ValueError("Se requiere otra revisión y otro ejecutable de egui")
    return dict(previous_index_sha256=previous_index,
                revisions={"vrs-qt": current, "vrs-desktop": previous})


def backend(system, linux):
    if system == "Linux":
        if linux not in ("xcb", "wayland"):
            raise ValueError("Indica --linux xcb o --linux wayland")
        return linux
    if linux is not None:
        raise ValueError("--linux requiere Linux")
    return {"Windows": "windows", "Darwin": "cocoa"}[system]


def validate_host(diagnostic, desktop):
    system = diagnostic["system"]
    runtime = diagnostic["runtime"]
    if system == "Windows":
        if desktop is not None:
            check_windows(desktop)
        if not runtime["host_os"]["windows_11"] or diagnostic["host"].lower() not in ("amd64", "x86_64"):
            raise ValueError("Se requiere Windows 11 cliente x64")
    elif system == "Darwin" and desktop is not None:
        check_macos_desktop(desktop, runtime["qt_arch"])


def guided(source, output, system, qpa, cases, *, desktop=None, conflict=False):
    if source.is_dir():
        return _guided(source, output, system, qpa, cases, desktop, conflict)
    if system != "Linux" or not source.is_file() or not source.name.endswith(".pkg.tar.zst"):
        raise ValueError("Se requiere el paquete local de Arch o una instalación de prueba")
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        checksum = arch_binary(source, work)
        report = _guided(work / "usr", output, system, qpa, cases, desktop, conflict)
        if checked_digest(source) != checksum:
            raise ValueError("El paquete cambió durante la prueba")
        report["archive"] = checksum
        return report


def session_context(system):
    """Indicios de la sesión de la terminal, sin rutas, nombres ni direcciones."""
    context = dict(ssh=bool(os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_TTY")))
    if system == "Linux":
        session = os.environ.get("XDG_SESSION_TYPE", "").lower()
        context.update(
            session_type=session if session in ("x11", "wayland", "tty") else "unknown",
            wayland_display=bool(os.environ.get("WAYLAND_DISPLAY")),
            x_display=bool(os.environ.get("DISPLAY")),
        )
    elif system == "Windows":
        name = os.environ.get("SESSIONNAME", "").upper()
        context["rdp"] = name.startswith("RDP-")
    return context


def _guided(prefix, output, system, qpa, cases, desktop, conflict, operate=None, *, windows_arm=False):
    """Comparte la verificación de copias y perfiles entre recorridos nativos."""
    if output.is_relative_to(prefix):
        raise ValueError("El destino de prueba debe estar fuera del paquete")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    paths = relocate(prefix, output / "VRS edición 東京", system)
    apps = {"vrs-qt": paths[0]}
    if desktop is not None:
        fallback = output / "egui" / ("vrs-desktop.exe" if system == "Windows" else "vrs-desktop")
        fallback.parent.mkdir()
        apps["vrs-desktop"] = shutil.copy2(desktop, fallback)
    binaries = {name: digest(path) for name, path in apps.items()}
    if binaries.get("vrs-desktop") == binaries["vrs-qt"]:
        raise ValueError("La recuperación requiere un ejecutable de egui distinto de Qt")
    diagnostic = smoke(prefix, system, qpa, windows_arm=windows_arm)
    # Una máquina de CI registra su sistema real sin acreditar un equipo de usuario.
    if operate is None:
        validate_host(diagnostic, apps.get("vrs-desktop"))

    def verify_installation():
        if (diagnostic["binary"] != binaries["vrs-qt"]
                or (desktop is not None and digest(desktop) != binaries["vrs-desktop"])
                or diagnostic["modules"] != qt_modules(paths)
                or any(digest(path) != binaries[name] for name, path in apps.items())):
            raise ValueError("La instalación difiere del diagnóstico inicial")

    report = dict(mode="automated" if operate else "guided", diagnostic=diagnostic, binaries=binaries, session=session_context(system))
    for name, case in cases.items():
        directory = output
        if len(cases) > 1:
            directory = output / name
            directory.mkdir()
        print(GUIDES[name] if operate is None else name, flush=True)
        report[name] = play_case(directory, system, qpa, case, apps, verify_installation,
                                 conflict=conflict and name == "recovery", ime=name == "ime", operate=operate)
    verify_installation()
    return report


def play_case(output, system, qpa, case, apps, verify_installation, *, conflict=False, ime=False,
              operate=None):
    path = output / "sesión 東京.txt"
    previous, steps = case
    with path.open("xb") as stream:
        stream.write(previous.encode())
    records = []
    for i, (name, keys, expected) in enumerate(steps, 1):
        verify_installation()
        if path.read_bytes() != previous.encode():
            raise ValueError("El archivo cambió entre procesos")
        before = digest(path)
        sequence = instructions(system, keys)
        attempt = None
        repeats = 0
        while True:
            home = output / (f"perfil-{i}-{repeats + 1}" if repeats else f"perfil-{i}")
            home.mkdir()
            env = environment(home, system, qpa)
            env.pop("VRS_INSTALL_REPORT")
            if ime and name == "vrs-qt" and system == "Linux":
                linux_input(env)
            if conflict and i == 1:
                attempt = run_conflict(path, system, qpa, apps, home, env, sequence, previous,
                                       verify_installation)
            elif operate is not None:
                operate([apps[name], path], home, env, keys)
            else:
                print(f"{i}/{len(steps)} · {name} · Pulsa en el editor de {path.name} y ejecuta", flush=True)
                print(spoken(sequence), flush=True)
                subprocess.run([apps[name], path], cwd=home, env=env, check=True)
            # Un archivo modificado nunca se repite. Podría ocultar una pérdida de datos.
            if attempt is not None or path.read_bytes() != previous.encode() or operate or not repeat(i):
                break
            repeats += 1
            verify_installation()
        actual = path.read_bytes()
        if actual != expected.encode():
            old = previous.encode()
            first = next((n for n, (a, b) in enumerate(zip(old, actual)) if a != b), min(len(old), len(actual)))
            line = old.count(b"\n", 0, first) + 1
            detail = "sin cambios" if actual == old else f"primer cambio en fila {line}"
            raise ValueError(f"El paso {i} no conservó los bytes esperados · {detail} · "
                             f"{len(actual)} bytes frente a {len(expected.encode())}")
        records.append(dict(product=name, before=before, after=digest(path), exit_code=0,
                            bytes=path.stat().st_size, instructions=sequence))
        if ime and name == "vrs-qt":
            prompt = IME_CHECKS[i - 1]
            confirm(prompt)
            records[-1]["observation"] = dict(prompt=prompt, terminal=sys.stdin.isatty(), confirmed=True)
        if attempt is not None:
            records[-1]["conflict"] = attempt
        if repeats:
            records[-1]["repeats"] = repeats
        previous = expected
    return records


def write_report(output, report):
    with (output / "report.json").open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def exercise(source, desktop, output, system, qpa, *, with_editing=False, full_input=False,
             ime=False, conflict=False, clipboard=False):
    cases = recovery_cases(with_editing, full_input=full_input, ime=ime, clipboard=clipboard)
    report = guided(source, output, system, qpa, cases, desktop=desktop, conflict=conflict)
    write_report(output, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Paquete Arch local o prefijo de prueba de CMake")
    parser.add_argument("desktop", type=Path, help="Ejecutable release de recuperación de egui")
    parser.add_argument("output", type=Path, help="Directorio nuevo para las copias y el informe")
    parser.add_argument("--linux", choices=("xcb", "wayland"))
    parser.add_argument("--with-editing", action="store_true", help="Probar también los atajos por palabra")
    recovery_options(parser)
    args = parser.parse_args()
    system = platform.system()
    if system not in ("Windows", "Darwin", "Linux"):
        parser.error("Sistema sin perfil de prueba")
    exercise(args.source.resolve(strict=True), args.desktop.resolve(strict=True),
             args.output.resolve(), system, backend(system, args.linux),
             with_editing=args.with_editing, full_input=args.full_input, ime=args.ime,
             conflict=args.conflict, clipboard=args.clipboard)
    print(args.output / "report.json")


if __name__ == "__main__":
    main()
