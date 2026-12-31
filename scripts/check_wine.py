"""Ensayo aislado de ejecutables propios de confianza con Wine x64 sobre Xvfb."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
from time import monotonic, sleep

from check_install import check_mingw, check_windows, digest, qt_modules
from check_recovery import (
    close_saved,
    edit_and_save,
    focus,
    running,
    wait,
    xd,
)
from cargo_notices import ROOT, write_json
from native_recovery import recovery_case
from smoke_install import read_report, relocate


# DirectWrite en Wine 10 proporciona métricas inválidas para Noto Color Emoji.
# Mantener el ajuste en el laboratorio. En Windows nativo Qt elige su motor.
PLATFORM = ("-platform", "windows:fontengine=freetype")


def windows_path(path):
    return "Z:" + str(path.resolve(strict=True)).replace("/", "\\")


def geometry(output, scale):
    # Wine puede filtrar las variables QT_* del entorno de Linux.
    # El comando solo usa una escala prefijada y nombres constantes.
    if scale not in (1, 1.25, 1.5, 2):
        raise ValueError(scale)
    result = output(
        "cmd", "/c", f"set QT_SCALE_FACTOR={scale}&&geometry-test.exe {' '.join(PLATFORM)}"
    )
    sample = json.loads(result)
    if sample["platform"] != "windows" or sample["scale"] != scale:
        raise ValueError(sample)
    return sample


def run_case(wine, root, apps, env, case):
    root.mkdir()
    path = root / "sesión 東京.txt"
    previous, steps = case
    path.write_bytes(previous.encode())
    records = []
    for index, (name, keys, result) in enumerate(steps):
        if path.read_bytes() != previous.encode():
            raise ValueError("Archivo modificado entre ventanas")
        before = digest(path)
        cmd = [wine, apps[name]]
        if name == "vrs-qt":
            cmd.extend(PLATFORM)
        cmd.append(windows_path(path))
        started = monotonic()
        with running(cmd, root, env, root / f"{index}.log") as child:
            focus(child, False, wait_for_paint=True)
            focus_ms = round((monotonic() - started) * 1000)
            if path.name not in xd("getwindowfocus", "getwindowname"):
                raise RuntimeError("El archivo de prueba no tiene el foco")
            edit_and_save(keys)
            wait(child, lambda: path.exists() and path.read_bytes() == result.encode())
            status = close_saved(child, path, result.encode())
        records.append(
            dict(
                product=name,
                before=before,
                after=digest(path),
                exit_code=status,
                bytes=path.stat().st_size,
                focus_ms=focus_ms,
            )
        )
        previous = result
        sleep(0.5)
    return records


def recover(wine, root, apps, env):
    records = run_case(wine, root, apps, env, recovery_case())
    if records[0]["after"] != records[-1]["after"]:
        raise ValueError("No se recuperó el archivo original de Qt")
    return records


def rust_tools(directory, env, run):
    tools = ("cargo", "rustc", "rust-analyzer")
    for tool in tools:
        check_windows(directory / f"{tool}.exe")
    env.update(
        WINEPATH=windows_path(directory),
        CARGO_NET_OFFLINE="true",
        VRS_RUST_ANALYZER=windows_path(directory / "rust-analyzer.exe"),
    )
    return {tool: run(f"{tool}.exe", "--version").strip() for tool in tools}


def environment(root):
    return dict(
        os.environ,
        WINEPREFIX=str(root / "prefix"),
        WINEARCH="win64",
        WINEDLLOVERRIDES="mscoree,mshtml,winemenubuilder.exe=d",
    )


def diagnose(wine, root, paths, apps, env):
    executable = apps["vrs-qt"]
    report = dict(
        wine=sp.check_output([wine, "--version"], env=env, text=True).strip(),
        platform=PLATFORM[1],
        modules=qt_modules(paths),
        binaries={name: digest(path) for name, path in apps.items()},
    )

    for attempt in range(3):
        home = root / f"installation-{attempt}"
        home.mkdir()
        sp.run(
            [wine, executable, *PLATFORM, "--check-install"],
            cwd=home, env=dict(env, VRS_INSTALL_REPORT="1"), check=True, timeout=130,
        )
        runtime = read_report(home, "windows")
        if runtime["abi"] != "mingw" or runtime["qt_arch"] != "x86_64":
            raise ValueError("Se esperaba el ensayo MinGW x64")
        if runtime != report.setdefault("runtime", runtime):
            raise ValueError("El diagnóstico de Wine difiere entre arranques")
    report["installations"] = 3
    return report


def exercise(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    env = environment(root)
    wine = args.wine
    package = root / "VRS edición 東京"
    check_mingw(args.package.resolve(strict=True))
    paths = relocate(args.package.resolve(strict=True), package, "Windows")
    executable = paths[0]
    binary = executable.parent
    apps = {"vrs-qt": executable, "vrs-desktop": root / "vrs-desktop.exe"}
    shutil.copyfile(args.desktop, apps["vrs-desktop"])
    report = diagnose(wine, root, paths, apps, env)

    def run(*cmd):
        try:
            return sp.check_output([wine, *cmd], env=env, cwd=binary, text=True, timeout=130)
        except sp.CalledProcessError as error:
            print(error.stdout, flush=True)
            raise

    shutil.copyfile(args.bridge, binary / "bridge.exe")
    report["binaries"]["bridge"] = digest(args.bridge)
    options = []
    if args.rust_bin:
        report["rust"] = rust_tools(args.rust_bin, env, run)
        options.append("--include-ignored")
    tests = run("bridge.exe", "--test-threads", "1", *options)
    report["bridge"] = next(
        line for line in tests.splitlines() if line.startswith("test result:")
    )
    if args.rust_bin and (
        "test interactions::real_server_in_qt_session ... ok" not in tests.splitlines()
        or "0 ignored" not in report["bridge"].split("; ")
    ):
        raise ValueError("No se ejecutó la integración del puente con rust-analyzer")
    report["tests"] = {}
    for name in (
        "geometry",
        "window",
        "drop",
        "layout",
        "editing",
        "navigation",
        "input",
        "search",
        "contrast",
        "extensions",
        *(["language"] if args.rust_bin else []),
    ):
        source = args.build / f"{name}-test.exe"
        shutil.copyfile(source, binary / source.name)
        if name == "geometry":
            report["geometry"] = [geometry(run, s) for s in (1, 1.25, 1.5, 2)]
        else:
            fixture = {
                "contrast": ROOT / "parity/contrast",
                "extensions": ROOT / "examples/aurora",
            }.get(name)
            run(source.name, *PLATFORM, *([windows_path(fixture)] if fixture else []))
        report["tests"][name] = digest(source)
    write_json(root / "tests.json", report)
    report["recovery"] = [
        recover(wine, root / f"session-{n}", apps, env) for n in range(3)
    ]
    if qt_modules(paths) != report["modules"] or any(
        digest(path) != report["binaries"][name] for name, path in apps.items()
    ):
        raise ValueError("Los módulos o los ejecutables cambiaron durante la prueba")
    write_json(root / "report.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "build", "bridge", "desktop", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--wine", default="wine64")
    parser.add_argument("--rust-bin", type=Path, help="Binarios de Rust x64 para Windows")
    if os.environ.get("VRS_PRIVATE_XVFB") != "1" or not os.environ.get("XAUTHORITY"):
        parser.error("Se requiere una pantalla Xvfb privada")
    exercise(parser.parse_args())
