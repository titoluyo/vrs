"""Repetir el empaquetado interno y probar Qt desde los archivos recuperados."""

import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import traceback

from cargo_notices import ROOT
from check_install import digest
import ci_session
import macos_candidate as mac
from packaged_recovery import extracted
from restore_desktop import restore
import smoke_install
import windows_candidate as windows
from windows_desktop import runner_desktop


QT = "6.8.2"
SOFTWARE_GL = "b04de4541863bc7d8879040a78889c4849c1b1da2784c4630f734c146c2998ce"
LICENSES = ROOT / "packaging/qtbase" / QT


def prepare_egui(work, egui, graphics):
    if graphics:
        # No colocar bibliotecas auxiliares en la instalación verificada.
        copy = work / "software" / egui.name
        copy.parent.mkdir()
        shutil.copyfile(egui, copy)
        shutil.copyfile(graphics, copy.parent / "opengl32.dll")
        egui = copy
    return egui


def native_target(system, arch):
    if system == "Windows" and arch == "x86_64":
        return windows.MSVC
    if system == "Darwin" and arch in mac.TARGETS:
        return mac.TARGETS[arch]
    raise ValueError(f"Sin par nativo para {system} {arch}")


def verify_pair(prefix, desktop, work, system, arch, *, windows_arm=False):
    target = native_target(system, arch)
    qpa = "windows" if system == "Windows" else "cocoa"
    binary = digest(desktop)

    def package(name):
        output = work / name
        if system == "Windows":
            windows.build(prefix, desktop, LICENSES, output, target)
        else:
            mac.build(prefix, desktop, LICENSES, output, arch, False)
        return output / "packages.json"

    with extracted(package("first"), work / "control", target) as (original, control):
        if original["packages"]["vrs-desktop"]["binary"] != binary:
            raise ValueError("El paquete de recuperación no contiene el egui compilado")
    root = work / "edición 東京"
    with extracted(package("second"), root, target) as (data, checksum):
        if control != checksum:
            raise ValueError("Los índices de los dos pares de paquetes difieren")
        result = smoke_install.run(root / "vrs-qt", system, qpa, arch, windows_arm=windows_arm)
        if result["binary"] != data["packages"]["vrs-qt"]["binary"]:
            raise ValueError("Qt se ejecutó con otro binario")
        runtime = result["runtime"]
        if runtime["qt"] != QT or runtime["qt_build"] != QT:
            raise ValueError(f"Los textos de Qt {QT} no corresponden al SDK o al runtime")
    rollback = restore(work / "second/packages.json", control, target, work / "respaldo")
    if digest(rollback) != binary:
        raise ValueError("El egui restaurado por separado no coincide con el compilado")
    return dict(index=checksum, inventory=data, smoke=result)


def software_graphics(folder):
    """OpenGL por software de Qt para egui. Los runners de Windows solo ofrecen OpenGL 1.1."""
    subprocess.run([sys.executable, "-m", "aqt", "install-qt", "windows", "desktop", QT,
                    "win64_msvc2022_64", "--archives", "opengl32sw", "-O", folder], check=True)
    library, = folder.rglob("opengl32sw.dll")
    if digest(library) != SOFTWARE_GL:
        raise ValueError("La biblioteca de OpenGL no es la revisada")
    return library


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path)
    parser.add_argument("--arch", required=True, choices=("arm64", "x86_64"))
    parser.add_argument("--windows-11-arm", action="store_true",
                        help="Exigir Windows 11 ARM64 y probar el paquete x64 emulado")
    parser.add_argument("--compare", action="store_true", help="Comparar guardados con VS Code en el runner")
    parser.add_argument("--groups", action="store_true", help="Comprobar pestañas, filtros y grupos de P03 a P05")
    memory = parser.add_mutually_exclusive_group()
    memory.add_argument("--windows-growth", action="store_true", help="Medir RSS en el escritorio de Windows 11")
    memory.add_argument("--mac-growth", action="store_true", help="Medir el incremento del RSS en un Mac")
    memory.add_argument("--mac-memory", action="store_true", help="Medir RSS en un Mac desechable")
    args = parser.parse_args()
    system = platform.system()
    if args.windows_growth and not args.windows_11_arm:
        parser.error("El ensayo de memoria requiere el escritorio de Windows 11 ARM64")
    if args.windows_11_arm and system != "Windows":
        parser.error("El recorrido de Windows 11 requiere Windows")
    target = native_target(system, args.arch)
    prefix = args.prefix.resolve(strict=True)
    # El inventario de avisos usa los metadatos del workspace sin acceso a la red.
    subprocess.run(["cargo", "fetch", "--locked", "--target", target], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp).resolve()
        subprocess.run([
            "cargo", "build", "--release", "--locked", "-p", "vrs-desktop",
            "--target", target, "--target-dir", work / "cargo",
        ], cwd=ROOT, check=True)
        executable = "vrs-desktop.exe" if system == "Windows" else "vrs-desktop"
        desktop = work / "cargo" / target / "release" / executable
        result = verify_pair(prefix, desktop, work, system, args.arch, windows_arm=args.windows_11_arm)
        print(json.dumps(result, sort_keys=True))
        print(f"::notice::Dos pares idénticos y arranque de Qt {QT} · {target} · "
              f"SHA-256 de packages.json {result['index']}")
        recovered = work / "edición 東京"
        executable = (windows if system == "Windows" else mac).executable(work / "respaldo/vrs-desktop")
        qpa = "windows" if system == "Windows" else "cocoa"
        graphics = software_graphics(work / "gráficos") if system == "Windows" else None
        with runner_desktop() if args.windows_11_arm else nullcontext() as startup:
            session = ci_session.run(recovered / "vrs-qt", executable, work / "sesión", system, qpa,
                                     graphics=graphics, windows_arm=args.windows_11_arm, input_desktop=startup)
        if args.windows_11_arm:
            session.update(isolated_desktop=True, host="arm64", emulation="x86_64", index=result["index"],
                           revision=result["inventory"]["inventory_revision"])
        print("INFORME", json.dumps(session, ensure_ascii=False, sort_keys=True), flush=True)
        failed = [name for name, case in session["cases"].items() if not case["passed"]]
        for name in failed:
            print(f"::error::Recorrido {name} · {session['cases'][name]['error']}")
        if failed:
            raise RuntimeError("Recorridos con entrada del sistema sin completar")
        print(f"::notice::Entrada del sistema correcta · {', '.join(session['cases'])}")
        if args.groups or args.compare or args.windows_growth:
            executable = prepare_egui(work, executable, graphics)
            qt = (windows if system == "Windows" else mac).executable(recovered / "vrs-qt")
        if args.groups:
            print("Inicio de P03, P04 y P05", flush=True)
            sys.path.insert(0, str(ROOT / "parity"))
            import trial_session

            with runner_desktop() if args.windows_11_arm else nullcontext() as startup:
                trial_session.compare(work, system, args.arch, qt, executable, startup, result["index"])
        if args.mac_memory or args.mac_growth or args.windows_growth:
            print("Inicio del control de memoria", flush=True)
            sys.path.insert(0, str(ROOT / "parity"))
            from memory_notices import notices

            if args.windows_growth:
                from growth_windows import run

                with runner_desktop() as startup:
                    data = run(work, executable, qt, startup)
            else:
                if system != "Darwin":
                    raise ValueError("Se requiere macOS para el control de memoria de CI")
                if args.mac_growth:
                    from memory_growth import run
                else:
                    from memory_trial import run
                data = run(work, system, executable, mac.executable(recovered / "vrs-qt"))
            data.update(arch=args.arch, index=result["index"])
            for message in notices(data):
                print("::notice::" + message, flush=True)
        if args.compare:
            import ci_save

            with runner_desktop() if args.windows_11_arm else nullcontext() as startup:
                ci_save.run(work, system, args.arch, qt, executable, startup, result["index"])


def diagnostic(error):
    # Los registros completos pueden estar restringidos. Publicar solo el tipo,
    # el código y los puntos de llamada del repositorio, sin rutas ni argumentos.
    frames = [
        f"{Path(frame.filename).name}:{frame.lineno} ({frame.name})"
        for frame in traceback.extract_tb(error.__traceback__)
        if Path(frame.filename).parent in (ROOT / "scripts", ROOT / "parity")
    ]
    code = ""
    if isinstance(error, OSError):
        code = f" · errno {error.errno} · winerror {getattr(error, 'winerror', None)}"
    elif isinstance(error, subprocess.CalledProcessError):
        code = f" · salida {error.returncode}"
    return f"{type(error).__name__}{code} · " + " → ".join(frames[-6:])


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"::error::{diagnostic(error)}", flush=True)
        raise
