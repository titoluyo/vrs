"""Paquetes internos de macOS. Un par de archivos tar.gz por arquitectura."""

import argparse
import gzip
import os
from pathlib import Path
import platform
import shutil
import tarfile
import unicodedata

import candidate_pair as pair
from cargo_notices import PRODUCTS, ROOT, document, metadata_for, pending, write_json
from check_install import check_link, check_macos_desktop, digest, layout
from macos_install import check

TARGETS = {"x86_64": "x86_64-apple-darwin", "arm64": "aarch64-apple-darwin"}
APP = "vrs-qt.app"
SUFFIX = "tar.gz"


def executable(root):
    if root.name == "vrs-qt":
        return root / APP / "Contents/MacOS/vrs-qt"
    return root / "bin/vrs-desktop"


def entries(root):
    # Finder y los sistemas de archivos pueden presentar el mismo nombre en NFC o NFD.
    root = root.resolve(strict=True)
    seen = set()
    app = root / APP
    for path in sorted(root.rglob("*")):
        name = unicodedata.normalize("NFC", path.relative_to(root).as_posix())
        if name.casefold() in seen:
            raise ValueError(f"Nombre ambiguo · {name}")
        seen.add(name.casefold())
        if path.is_symlink():
            if path == app or not path.is_relative_to(app):
                raise ValueError(f"Enlace fuera del bundle · {name}")
            check_link(path, app)
            entry = dict(link=os.readlink(path))
        elif path.is_dir():
            entry = dict(directory=True)
        elif path.is_file():
            entry = dict(sha256=digest(path), executable=bool(path.stat().st_mode & 0o100))
        else:
            raise ValueError(f"Archivo especial · {name}")
        if name != "manifest.json":
            yield name, entry


def contents(root):
    return dict(entries(root))


def archive(root, output, files):
    # Crear las entradas explícitamente evita convertir dos archivos en un enlace duro.
    with output.open("xb") as stream, gzip.GzipFile(
        filename="", mode="wb", fileobj=stream, mtime=0
    ) as compressed, tarfile.open(fileobj=compressed, mode="w|") as package:
        for path in sorted(root.rglob("*")):
            # Conservar la ortografía original para los enlaces a nombres descompuestos.
            name = path.relative_to(root).as_posix()
            entry = {} if name == "manifest.json" else files[unicodedata.normalize("NFC", name)]
            info = tarfile.TarInfo(f"{root.name}/{name}")
            if "link" in entry:
                info.type = tarfile.SYMTYPE
                info.linkname = entry["link"]
                info.mode = 0o777
            elif "directory" in entry:
                info.type = tarfile.DIRTYPE
                info.mode = 0o755
            else:
                info.mode = 0o755 if entry.get("executable") else 0o644
                info.size = path.stat().st_size
                with path.open("rb") as source:
                    package.addfile(info, source)
                continue
            package.addfile(info)


def build(prefix, desktop, licenses, output, arch, cross):
    target = TARGETS[arch]
    prefix = prefix.resolve(strict=True)
    app = prefix / APP
    if app.is_symlink() or output.resolve().is_relative_to(app):
        raise ValueError("La aplicación debe ser local y el destino debe estar fuera de ella")
    if desktop.name != "vrs-desktop" or desktop.is_symlink():
        raise ValueError("Se espera vrs-desktop")
    check_macos_desktop(desktop, arch)
    check(app / "Contents", layout(prefix, "Darwin"), arch, cross)
    metadata = metadata_for(target)
    with pair.preparing(output, target, SUFFIX) as (work, identity, packages):
        identity["static_probe"] = cross
        for product in PRODUCTS:
            root = work / product
            docs = root / "notices"
            rows = document(product, target, metadata, docs)
            review = pending(rows)
            if product == "vrs-qt":
                if review:
                    raise ValueError(f"Avisos de Qt pendientes · {review}")
                pair.copy_licenses(licenses, docs)
                shutil.copytree(app, root / APP, symlinks=True)
            else:
                (root / "bin").mkdir()
                shutil.copy2(desktop, executable(root))
            if not executable(root).stat().st_mode & 0o100:
                raise ValueError(f"Falta permiso de ejecución · {product}")
            shutil.copyfile(ROOT / "qt/macos/DISTRIBUCION.md", root / "DISTRIBUCION.md")
            files = contents(root)
            write_json(root / "manifest.json", dict(identity, product=product, files=files, review=review))
            path = work / f"{product}-{target}.{SUFFIX}"
            archive(root, path, files)
            packages[product] = dict(pair.record(path, root, executable(root), rows), review=review)


def extract(path, root, product):
    seen = set()
    with tarfile.open(path, "r:gz") as package:
        for item in package:
            parts = item.name.split("/")
            key = unicodedata.normalize("NFC", item.name).casefold()
            if (parts[0] != product or len(parts) < 2 or key in seen
                    or any(part in ("", ".", "..") for part in parts)
                    or not (item.isfile() or item.isdir() or item.issym())):
                raise ValueError(f"Entrada no permitida · {item.name}")
            seen.add(key)
        package.extractall(root, filter="data")


def verify_contents(data, root, cross):
    if data["static_probe"] is not cross:
        raise ValueError("El tipo de ensayo no coincide con el índice")
    pair.verify_contents(data, root, contents, executable)


def unpack(index, extracted, target, cross):
    with pair.restoring(index, extracted, target, SUFFIX) as (root, data, archives):
        for product, path in archives.items():
            extract(path, root, product)
        verify_contents(data, root, cross)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=TARGETS, required=True)
    parser.add_argument("--probe", action="store_true", help="Sonda estática con LLVM en Linux")
    pair.subcommands(parser)
    args = parser.parse_args()
    target = TARGETS[args.arch]
    if args.command == "build":
        if not args.probe and (platform.system() != "Darwin" or platform.machine() != args.arch):
            parser.error("Compilar en un Mac de la arquitectura solicitada")
        build(args.prefix, args.desktop, args.licenses, args.output, args.arch, args.probe)
        index = args.output / "packages.json"
    elif args.command == "unpack":
        index = args.index
        unpack(index, args.extracted, target, args.probe)
    else:
        index = args.index
        verify_contents(pair.read_index(index, target), args.extracted, args.probe)
    print(index)
    review = pair.read_index(index, target)["packages"]["vrs-desktop"]["review"]
    if review:
        print("Uso interno. Avisos de recuperación pendientes de revisión ·", ", ".join(review))


if __name__ == "__main__":
    main()
