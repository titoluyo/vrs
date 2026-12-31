"""Inspección estructural de un paquete de Qt sin ejecutar sus binarios."""

import argparse
import configparser
import hashlib
from pathlib import Path
import platform
import subprocess


MODULES = ("Core", "Gui", "Widgets")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def contents(root):
    hashes = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or (platform.system() == "Windows" and path.is_junction()):
            raise ValueError(f"Enlace inesperado en {path}")
        if path.is_file() and path != root / "manifest.json":
            hashes[path.relative_to(root).as_posix()] = digest(path)
    return hashes


def qt_modules(paths):
    # layout enumera los cuatro módulos que valida el proceso con runtimeMatches.
    # En Linux se usan las bibliotecas del sistema y se inspecciona /proc aparte.
    if len(paths) == 1:
        return {}
    return {
        name: digest(path)
        for name, path in zip((*MODULES, "platform"), paths[1:], strict=True)
    }


def required(root, name):
    path = (root / name).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(name)
    return path


def check_macos_desktop(desktop, arch):
    # El binario de recuperación de Cargo es Mach-O de una arquitectura.
    # Se lee la cabecera sin requerir las herramientas de Xcode.
    with desktop.open("rb") as stream:
        header = stream.read(8)
    cpu = {"x86_64": 0x01000007, "arm64": 0x0100000C}[arch]
    if header != b"\xcf\xfa\xed\xfe" + cpu.to_bytes(4, "little"):
        raise ValueError("El ejecutable de Cargo debe coincidir con la arquitectura nativa de Qt")


def check_link(entry, root):
    if entry.readlink().is_absolute() or not entry.resolve(strict=True).is_relative_to(root):
        raise ValueError(f"Enlace no reubicable · {entry.relative_to(root)}")


def check_windows(path):
    with path.open("rb") as binary:
        if binary.read(2) != b"MZ":
            raise ValueError(path)
        binary.seek(0x3C)
        binary.seek(int.from_bytes(binary.read(4), "little"))
        if binary.read(6) != b"PE\0\0\x64\x86":
            raise ValueError(f"Se esperaba PE x64 · {path}")


def layout(prefix, system):
    if system == "Linux":
        return [required(prefix, "bin/vrs-qt")]
    if system == "Windows":
        files = [required(prefix, "bin/vrs-qt.exe")]
        for module in MODULES:
            files.append(required(prefix, f"bin/Qt6{module}.dll"))
        plugins = list(prefix.rglob("platforms/qwindows.dll"))
        # El diagnóstico del proceso admite también la disposición de windeployqt.
        allowed = {prefix / folder / "platforms/qwindows.dll" for folder in ("bin", "plugins")}
        if len(plugins) != 1 or plugins[0] not in allowed:
            raise ValueError("Se requiere un único qwindows en bin/platforms o plugins/platforms")
        return files + [required(prefix, plugins[0])]
    if system == "Darwin":
        contents = prefix / "vrs-qt.app/Contents"
        required(prefix, contents / "Info.plist")
        files = [required(prefix, contents / "MacOS/vrs-qt")]
        for module in MODULES:
            files.append(
                required(prefix, contents / f"Frameworks/Qt{module}.framework/Qt{module}")
            )
        return files + [
            required(prefix, contents / "PlugIns/platforms/libqcocoa.dylib")
        ]
    raise ValueError(system)


def windows_widgets(root):
    """El paquete actual resuelve sus complementos junto al ejecutable."""
    paths = layout(root, "Windows")
    if paths[-1] != root / "bin/platforms/qwindows.dll":
        raise ValueError("Se esperaba qwindows junto a la aplicación")
    if (root / "bin/qt6.conf").exists():
        raise ValueError("qt6.conf tiene prioridad sobre qt.conf")
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = str
    config.read_string(required(root, "bin/qt.conf").read_text("utf8"))
    for key in ("Prefix", "Plugins"):
        if config.get("Paths", key, fallback=None) != ".":
            raise ValueError(f"qt.conf debe resolver {key} en el directorio del ejecutable")
    return paths


def check_mingw(root):
    paths = windows_widgets(root)
    for name in ("libgcc_s_seh-1.dll", "libstdc++-6.dll", "libwinpthread-1.dll"):
        paths.append(required(root, "bin/" + name))
    for path in paths:
        check_windows(path)
    return paths


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("prefix", type=Path)
    cross = parser.add_mutually_exclusive_group()
    cross.add_argument(
        "--macos-cross", choices=("x86_64", "arm64"),
        help="Inspeccionar una arquitectura de macOS con llvm-lipo y llvm-otool",
    )
    cross.add_argument(
        "--mingw-cross",
        action="store_true",
        help="Inspeccionar el ensayo cruzado de Windows x64 con MinGW POSIX",
    )
    args = parser.parse_args()
    root = args.prefix.resolve(strict=True)
    if args.mingw_cross:
        for path in check_mingw(root):
            print("Windows x64 (MinGW cruzado)", path.relative_to(root))
        return
    system = "Darwin" if args.macos_cross else platform.system()
    machine = args.macos_cross or platform.machine()
    paths = windows_widgets(root) if system == "Windows" else layout(root, system)
    if system == "Darwin":
        from macos_install import check

        contents = root / "vrs-qt.app/Contents"
        paths = check(contents, paths, machine, cross=bool(args.macos_cross))
    for path in paths:
        print("Mach-O cruzado" if args.macos_cross else system, machine, path.relative_to(root))
        if system == "Windows":
            check_windows(path)
        elif system == "Linux":
            dynamic = subprocess.check_output(["readelf", "-d", path], text=True)
            if "libQt6Widgets.so.6" not in dynamic:
                raise ValueError(dynamic)


if __name__ == "__main__":
    main()
