"""Paquetes internos para comparar instalación y recuperación en Debian x64."""

import argparse
import gzip
import json
from pathlib import Path
import re
import shutil
import tarfile
import tempfile

from cargo_notices import PRODUCTS, ROOT, document, metadata_for, pending, run, write_json
from check_install import contents, digest

TRIPLE = "x86_64-unknown-linux-gnu"


def verify(root, entry=None):
    manifest = root / "manifest.json"
    if manifest.is_symlink():
        raise ValueError("Enlace en el manifiesto")
    if entry is not None and digest(manifest) != entry["manifest"]:
        raise ValueError(f"Manifiesto alterado · {root.name}")
    data = json.loads(manifest.read_text("utf8"))
    product = data["product"]
    if (product not in PRODUCTS or product != root.name or data["target"] != TRIPLE
            or data["internal_only"] is not True or data["files"] != contents(root)):
        raise ValueError("Identidad o contenido incorrectos")
    if entry is not None and (data["revision"] != entry["revision"]
                              or data["files"]["bin/" + product] != entry["binary"]):
        raise ValueError(f"Índice incompatible con el manifiesto de {product}")
    if not (root / "bin" / product).stat().st_mode & 0o111:
        raise ValueError("Falta permiso de ejecución")
    return data


def archive(root, destination):
    # Fechas, propietarios y permisos independientes de la cuenta de compilación.
    with destination.open("xb") as raw, gzip.GzipFile(
        filename="", mode="wb", fileobj=raw, mtime=0
    ) as compressed, tarfile.open(fileobj=compressed, mode="w|") as output:
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(root)
            info = tarfile.TarInfo((Path(root.name) / relative).as_posix())
            info.mode = 0o755 if relative.parts[0] == "bin" else 0o644
            info.size = path.stat().st_size
            with path.open("rb") as source:
                output.addfile(info, source)


def package(binary, destination, metadata):
    name = binary.name
    dynamic = run("readelf", "-d", binary)
    if "(RPATH)" in dynamic or "(RUNPATH)" in dynamic:
        raise ValueError("El binario contiene rutas de carga privadas")
    libraries = sorted(re.findall(r"\(NEEDED\).*?\[(.+?)\]", dynamic))
    if ("libQt6Widgets.so.6" in libraries) != (name == "vrs-qt"):
        raise ValueError("Dependencias de Qt inesperadas")
    if "x86-64" not in run("file", "-b", binary):
        raise ValueError(TRIPLE)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / name
        (root / "bin").mkdir(parents=True)
        shutil.copyfile(binary, root / "bin" / name).chmod(0o755)
        docs = root / "share" / "doc" / name
        rust = document(name, TRIPLE, metadata, docs)
        shutil.copyfile(ROOT / "qt" / "DISTRIBUCION.md", docs / "DISTRIBUCION.md")
        if name == "vrs-qt":
            for license_name in ("GPL-3", "LGPL-3"):
                shutil.copyfile(
                    Path("/usr/share/common-licenses") / license_name,
                    docs / license_name,
                )
            for module in ("libqt6core6t64", "libqt6waylandclient6"):
                shutil.copyfile(
                    Path("/usr/share/doc") / module / "copyright",
                    docs / (module + ".txt"),
                )
        manifest = dict(
            product=name,
            target=TRIPLE,
            libraries=libraries,
            internal_only=True,
            revision=run("git", "rev-parse", "HEAD"),
            lock=digest(ROOT / "Cargo.lock"),
            files=contents(root),
            unconfirmed=pending(rust),
        )
        write_json(root / "manifest.json", manifest)
        verify(root)
        output = destination / (name + ".tar.gz")
        archive(root, output)
        return dict(
            archive=digest(output),
            binary=digest(binary),
            bytes=output.stat().st_size,
            notices=len(rust),
            missing=manifest["unconfirmed"],
            libraries=libraries,
            manifest=digest(root / "manifest.json"),
            revision=manifest["revision"],
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("qt_prefix", type=Path)
    parser.add_argument("egui", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.egui.name != "vrs-desktop":
        parser.error("Se espera el binario de recuperación vrs-desktop")
    args.destination.mkdir(parents=True, exist_ok=False)
    metadata = metadata_for(TRIPLE)
    result = {
        p.name: package(p.resolve(), args.destination, metadata)
        for p in (args.qt_prefix / "bin/vrs-qt", args.egui)
    }
    write_json(args.destination / "packages.json", result)


if __name__ == "__main__":
    main()
