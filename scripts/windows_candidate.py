"""Crear y verificar un par de ZIP internos de VRS para Windows x64."""

import argparse
import ntpath
from pathlib import PureWindowsPath
import shutil
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import candidate_pair as pair
from cargo_notices import PRODUCTS, ROOT, document, metadata_for, pending, write_json
from check_install import check_mingw, check_windows, contents, required, windows_widgets

MSVC = "x86_64-pc-windows-msvc"
MINGW = "x86_64-pc-windows-gnu"


def installed(prefix, target):
    if target == MINGW:
        paths = check_mingw(prefix)
    elif target == MSVC:
        paths = windows_widgets(prefix)
        for path in paths:
            check_windows(path)
    else:
        raise ValueError(target)
    files = paths + [required(prefix, "bin/qt.conf")]
    # Una instalación reutilizada puede arrastrar DLL de otro compilador o SDK.
    paths = {path.relative_to(prefix) for path in files}
    actual = set()
    for path in prefix.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"Enlace inesperado · {path}")
        if path.is_file():
            actual.add(path.relative_to(prefix))
    if actual != paths:
        raise ValueError(f"Instalación inesperada · {actual ^ paths}")
    return paths


def reserved(part):
    # Aplicar las reglas de Windows también al preparar los ZIP desde Linux.
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(part)
    # Python 3.12 aún no incluye ntpath.isreserved.
    return PureWindowsPath(part).is_reserved()


def check_name(name, product, seen):
    parts = name.split("/")
    if parts[0] != product or len(parts) < 2 or any(part in ("", ".", "..") for part in parts):
        raise ValueError(f"Ruta fuera del paquete · {name}")
    if name.casefold() in seen or any(
        reserved(part) or part.endswith((" ", "."))
        or any(ch in '<>:"\\|?*' or ord(ch) < 32 for ch in part)
        for part in parts
    ):
        raise ValueError(f"Ruta incompatible con Windows · {name}")
    seen.add(name.casefold())


def archive(root, output):
    # La hora local, los permisos y el nombre del directorio temporal quedan fuera.
    seen = set()
    with ZipFile(output, "x") as result:
        for path in sorted(root.rglob("*"), key=lambda p: p.as_posix()):
            if not path.is_file():
                continue
            name = path.relative_to(root.parent).as_posix()
            check_name(name, root.name, seen)
            info = ZipInfo(name)
            info.create_system = 0
            info.external_attr = 0x20
            info.compress_type = ZIP_DEFLATED
            with path.open("rb") as source, result.open(info, "w") as dest:
                shutil.copyfileobj(source, dest)


def build(prefix, desktop, licenses, output, target):
    prefix = prefix.resolve(strict=True)
    paths = installed(prefix, target)
    if desktop.name != "vrs-desktop.exe" or desktop.is_symlink():
        raise ValueError("Se espera vrs-desktop.exe")
    check_windows(desktop)
    metadata = metadata_for(target)
    with pair.preparing(output, target, "zip") as (work, identity, packages):
        for product in PRODUCTS:
            root = work / product
            docs = root / "notices"
            rows = document(product, target, metadata, docs)
            if pending(rows):
                raise ValueError(f"Avisos de Rust pendientes · {pending(rows)}")
            shutil.copyfile(ROOT / "qt/windows/DISTRIBUCION.md", root / "DISTRIBUCION.md")
            binary = executable(root)
            binary.parent.mkdir()
            if product == "vrs-qt":
                pair.copy_licenses(licenses, docs)
                for relative in paths:
                    (root / relative).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(prefix / relative, root / relative)
            else:
                shutil.copyfile(desktop, binary)
            manifest = root / "manifest.json"
            write_json(manifest, dict(identity, product=product, files=contents(root)))
            zip_path = work / f"{product}-{target}.zip"
            archive(root, zip_path)
            packages[product] = pair.record(zip_path, root, binary, rows)


def executable(root):
    return root / "bin" / (root.name + ".exe")


def extract(archive, root, product):
    seen = set()
    with ZipFile(archive) as package:
        for info in package.infolist():
            check_name(info.orig_filename, product, seen)
            dest = root / info.orig_filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            with package.open(info) as source, dest.open("xb") as stream:
                shutil.copyfileobj(source, stream)


def unpack(index, extracted, target):
    """Usar solo con el índice original de confianza. Verificar ambos ZIP antes de extraer."""
    with pair.restoring(index, extracted, target, "zip") as (root, data, archives):
        for product, archive in archives.items():
            extract(archive, root, product)
        pair.verify_contents(data, root, contents, executable)


def verify(index, extracted, target):
    pair.verify_contents(pair.read_index(index, target), extracted, contents, executable)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mingw-cross", action="store_true", help="Ensayo cruzado con MinGW x64")
    pair.subcommands(parser)
    args = parser.parse_args()
    target = MINGW if args.mingw_cross else MSVC
    if args.command == "build":
        build(args.prefix, args.desktop, args.licenses, args.output, target)
        print(args.output / "packages.json")
    else:
        operation = unpack if args.command == "unpack" else verify
        operation(args.index, args.extracted, target)
        print(f"Contenido verificado · {target}")


if __name__ == "__main__":
    main()
