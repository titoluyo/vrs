"""Ensayo estático desde Linux. No ejecuta el código de las imágenes Mach-O."""

import argparse
import filecmp
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

CHECK = Path(__file__).resolve().parents[3] / "scripts/check_install.py"


def output(*command):
    return subprocess.check_output(command, text=True).strip()


def run(*command):
    subprocess.run(command, check=True)


def package_trial(prefix, desktop, licenses, evidence, arch):
    # Las dos rondas parten de los mismos binarios. Conservar solo los índices.
    command = [sys.executable, CHECK.with_name("macos_candidate.py"), "--probe", "--arch", arch]
    with tempfile.TemporaryDirectory() as work:
        base = Path(work)
        first, second = base / "first", base / "second"
        for dest in (first, second):
            run(*command, "build", prefix, desktop, licenses, dest)
        for path in first.iterdir():
            if not filecmp.cmp(path, second / path.name, shallow=False):
                raise ValueError(f"Resultados distintos · {path.name}")
        dest = base / "VRS edición 東京"
        index = first / "packages.json"
        run(*command, "unpack", index, dest)
        run(*command, "verify", index, dest)
        run(sys.executable, CHECK, dest / "vrs-qt", "--macos-cross", arch)
        shutil.copyfile(index, evidence / f"{arch}.json")


def probe(qt, root, licenses=None, evidence=None):
    host = next(line.split()[1] for line in output("rustc", "-vV").splitlines()
                if line.startswith("host:"))
    linker = Path(output("rustc", "--print", "sysroot")) / "lib/rustlib" / host / "bin/rust-lld"
    prefix = root / "VRS prueba 東京"
    app = prefix / "vrs-qt.app/Contents"
    binary = app / "MacOS/vrs-qt"
    cocoa = app / "PlugIns/platforms/libqcocoa.dylib"
    binary.parent.mkdir(parents=True)
    cocoa.parent.mkdir(parents=True)
    shutil.copyfile(qt / cocoa.name, cocoa)
    (app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": binary.name}))
    for name in ("QtGui", "QtCore", "QtWidgets", "QtDBus"):
        bundle = app / "Frameworks" / (name + ".framework")
        (bundle / "Versions/A").mkdir(parents=True)
        shutil.copyfile(qt / name, bundle / "Versions/A" / name)
        (bundle / "Versions/Current").symlink_to("A")
        (bundle / name).symlink_to("Versions/Current/" + name)

    # La sonda enlaza QtWidgets por su nombre de instalación. Carece de SDK y de interfaz.
    src = root / "probe.rs"
    src.write_text("#![no_std]\npub fn probe() -> i32 { 0 }\n")
    arches = {"arm64": "aarch64", "x86_64": "x86_64"}
    sdk = "/Users/build/Qt/6.8.2/macos/lib/QtWidgets.framework/Versions/A/QtWidgets"
    for arch, target in arches.items():
        obj = root / (arch + ".o")
        run("rustc", "--target", target + "-apple-darwin", "--crate-type", "lib",
            "--emit=obj", "-Copt-level=2", "-Clink-dead-code=yes", src, "-o", obj)
        entry = next(line.split()[2] for line in output("llvm-nm", obj).splitlines() if " T " in line)
        link = [linker, "-flavor", "darwin", "-arch", arch, "-platform_version", "macos", "12.0", "14.0"]
        if evidence:
            # Cabecera de la arquitectura de Cargo, sin dependencias de Qt.
            recovery = root / ("recovery-" + arch)
            recovery.mkdir()
            run(*link, "-e", entry, obj, "-o", recovery / "vrs-desktop")
        invalid = root / (arch + ".dylib")
        run(*link, "-dylib", "-install_name", sdk, obj, "-o", invalid)
        run(*link, "-e", entry, obj, "-needed_library", qt / "QtWidgets",
            "-o", root / ("no-rpath-" + arch))
        for lib, dest in ((qt / "QtWidgets", arch), (invalid, "sdk-" + arch)):
            run(*link, "-rpath", "@executable_path/../Frameworks", "-e", entry, obj,
                "-needed_library", lib, "-o", root / dest)

    def install(stem):
        run("llvm-lipo", "-create", *(root / (stem + a) for a in arches), "-output", binary)

    def verify(arch, error=None):
        result = subprocess.run([sys.executable, CHECK, prefix, "--macos-cross", arch],
                                capture_output=True, text=True)
        if error:
            if not result.returncode or error not in result.stderr:
                raise ValueError((error, result))
            print(arch, "rechazado", error)
        else:
            result.check_returncode()
            if len(result.stdout.splitlines()) != 6 or "QtDBus" not in result.stdout:
                raise ValueError(result.stdout)
            print(arch, "6 imágenes")

    # Reproducir el paquete con los módulos presentes pero sin LC_RPATH en el editor.
    install("no-rpath-")
    for arch in arches:
        verify(arch, "Dependencia ausente de vrs-qt · @rpath/QtWidgets.framework/Versions/A/QtWidgets")
    install("")
    for arch in arches:
        verify(arch)
        if evidence:
            desktop = root / ("recovery-" + arch) / "vrs-desktop"
            package_trial(prefix, desktop, licenses, evidence, arch)
    dbus = app / "Frameworks/QtDBus.framework/Versions/A/QtDBus"
    dbus.rename(root / "dbus")
    for arch in arches:
        verify(arch, "Dependencia ausente de QtGui")
    run("llvm-lipo", root / "dbus", "-thin", "x86_64", "-output", dbus)
    verify("x86_64")
    verify("arm64", "Fallo de arquitectura arm64 en QtDBus")
    (root / "dbus").replace(dbus)
    cocoa.rename(root / "cocoa")
    run("llvm-lipo", root / "cocoa", "-thin", "arm64", "-output", cocoa)
    verify("arm64")
    verify("x86_64", "Fallo de arquitectura x86_64 en libqcocoa.dylib")
    (root / "cocoa").replace(cocoa)
    install("sdk-")
    for arch in arches:
        verify(arch, sdk)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qt", type=Path)
    parser.add_argument("--packages", nargs=2, type=Path, metavar=("LICENSES", "EVIDENCE"))
    args = parser.parse_args()
    licenses, evidence = args.packages or (None, None)
    if evidence:
        evidence.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as work:
        probe(args.qt.resolve(strict=True), Path(work), licenses, evidence)
