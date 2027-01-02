"""Índice y manifiestos de los dos paquetes internos de una misma revisión."""

from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import tempfile

from cargo_notices import PRODUCTS, ROOT, run, write_json
from check_install import digest, required

LICENSES = ("GPL-3.0-only.txt", "LGPL-3.0-only.txt")
IDENTITY = ("inventory_revision", "lock", "target", "internal_only")


def copy_licenses(licenses, docs):
    for name in LICENSES:
        source = required(licenses.resolve(strict=True), name)
        if not source.stat().st_size:
            raise ValueError(name)
        shutil.copyfile(source, docs / name)


@contextmanager
def preparing(output, target, suffix):
    identity = dict(target=target, inventory_revision=run("git", "rev-parse", "HEAD"),
                    lock=digest(ROOT / "Cargo.lock"), internal_only=True)
    packages = {}
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=output) as work:
        folder = Path(work)
        yield folder, identity, packages
        if set(packages) != set(PRODUCTS):
            raise ValueError("Par de paquetes incompleto")
        for product in PRODUCTS:
            name = f"{product}-{target}.{suffix}"
            (folder / name).rename(output / name)
    write_json(output / "packages.json", dict(identity, packages=packages))


def record(archive, root, binary, rows):
    return dict(archive=digest(archive), manifest=digest(root / "manifest.json"),
                binary=digest(binary), bytes=archive.stat().st_size, rust_packages=len(rows))


def read_index(index, target):
    return validate_index(json.loads(index.read_text("utf8")), target)


def validate_index(data, target):
    if (data["target"] != target or data["internal_only"] is not True
            or set(data["packages"]) != set(PRODUCTS)):
        raise ValueError("Destino o productos incorrectos")
    return data


@contextmanager
def restoring(index, extracted, target, suffix):
    """Verificar ambos archivos antes de extraer y conservar solo un par comprobado."""
    data = read_index(index, target)
    archives = {}
    for product, entry in data["packages"].items():
        archive = index.parent / f"{product}-{target}.{suffix}"
        if archive.stat().st_size != entry["bytes"] or digest(archive) != entry["archive"]:
            raise ValueError(f"{suffix.upper()} incorrecto · {product}")
        archives[product] = archive
    extracted.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=extracted) as folder:
        root = Path(folder)
        yield root, data, archives
        for product in PRODUCTS:
            (root / product).rename(extracted / product)


def verify_contents(data, extracted, files, executable):
    for product, entry in data["packages"].items():
        root = extracted / product
        manifest = root / "manifest.json"
        if (root.is_symlink() or root.is_junction() or manifest.is_symlink()
                or digest(manifest) != entry["manifest"]):
            raise ValueError(f"Manifiesto incorrecto · {product}")
        saved = json.loads(manifest.read_text("utf8"))
        if (saved["product"] != product or saved["files"] != files(root)
                or any(saved[k] != data[k] for k in IDENTITY)
                or saved.get("static_probe") != data.get("static_probe")
                or saved.get("review") != entry.get("review")
                or digest(executable(root)) != entry["binary"]):
            raise ValueError(f"Identidad o contenido incorrectos · {product}")


def subcommands(parser):
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("build")
    for path in ("prefix", "desktop", "licenses", "output"):
        create.add_argument(path, type=Path)
    for name in ("unpack", "verify"):
        check = commands.add_parser(name)
        check.add_argument("index", type=Path)
        check.add_argument("extracted", type=Path)
