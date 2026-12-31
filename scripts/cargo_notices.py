"""Inventario sin conexión de avisos de Rust por producto y destino de Cargo."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tomllib

from check_install import digest

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS = {"vrs-qt": "vrs-qt-bridge", "vrs-desktop": "vrs-desktop"}
NOTICE = re.compile(r"^(licen[cs]e|notice|copying|copyright|ofl|ufl)([._-]|$)", re.I)


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", "utf8")


def metadata_for(target):
    return json.loads(run(
        "cargo", "metadata", "--format-version", "1", "--offline", "--locked",
        "--filter-platform", target,
    ))


def inventory(crate, metadata, target):
    tree = run(
        "cargo",
        "tree",
        "--offline",
        "--locked",
        "--target",
        target,
        "-e",
        "normal",
        "--prefix",
        "none",
        "--format",
        "{p}",
        "-p",
        crate,
    )
    # Las versiones distintas de una misma biblioteca requieren avisos propios.
    keys = {tuple(line.split()[:2]) for line in tree.splitlines()}
    packages = {}
    for package in metadata["packages"]:
        key = (package["name"], "v" + package["version"])
        if key in keys:
            if key in packages:
                raise ValueError(f"Origen ambiguo para {key}")
            packages[key] = package
    if packages.keys() != keys:
        raise ValueError(f"Faltan metadatos de {keys - packages.keys()}")
    return [packages[k] for k in sorted(keys) if packages[k]["source"]]


def is_notice(path, fonts=False):
    if path.is_symlink() or not path.is_file():
        return False
    # NSCopying incluye código en src/copying.rs. Algunos paquetes
    # publican un enlace como texto plano, por ejemplo ../LICENSE-MIT.
    if path.suffix.lower() in {".rs", ".h", ".c", ".cpp", ".py"}:
        return False
    if not NOTICE.match(path.name) and not (fonts and path.suffix == ".txt"):
        return False
    with path.open("rb") as stream:
        prefix = stream.read(512).strip()
    return bool(prefix) and not prefix.startswith((b"../", b"./", b"..\\", b".\\"))


def legacy_revision(package, tag):
    """Solo sustituir datos de origen ausentes tras cotejar la descarga publicada."""
    recovery = ROOT / "packaging/recovery"
    record = json.loads((recovery / "legacy.json").read_text("utf8")).get(tag)
    if not record or any(package.get(k) != record[k] for k in ("repository", "source")):
        return None
    with (ROOT / "Cargo.lock").open("rb") as stream:
        locked = tomllib.load(stream)["package"]
    matches = [p for p in locked if all(p.get(k) == package[k] for k in ("name", "version", "source"))]
    if len(matches) != 1 or matches[0].get("checksum") != record["checksum"]:
        return None
    revision = record["revision"]
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError(f"Revisión inválida de {tag}")
    hashes = {p.name: digest(p) for p in (recovery / revision).glob("LICENSE*") if is_notice(p)}
    if not hashes or hashes != record["notices"]:
        raise ValueError(f"Avisos incompletos o modificados de {tag}")
    return revision


def notices(packages, dest):
    rows = []
    for package in packages:
        name = package["name"]
        tag = f"{name}-{package['version']}"
        root = Path(package["manifest_path"]).parent
        copies = []
        for path in sorted(root.rglob("*")):
            if not is_notice(path, name == "epaint_default_fonts"):
                continue
            relative = path.relative_to(root)
            target = dest / tag / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            copies.append(relative.as_posix())
        revision = None
        vcs = root / ".cargo_vcs_info.json"
        if not copies:
            if vcs.is_file():
                revision = json.loads(vcs.read_text("utf8")).get("git", {}).get("sha1")
            else:
                revision = legacy_revision(package, tag)
            if revision and re.fullmatch("[a-f0-9]{40}", revision):
                for text in sorted(
                    (ROOT / "packaging/recovery" / revision).glob("LICENSE*")
                ):
                    if is_notice(text):
                        target = dest / tag / text.name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(text, target)
                        copies.append(text.name)
        rows.append(
            dict(
                name=name,
                version=package["version"],
                repository=package["repository"],
                upstream=revision,
                license=package["license"],
                files=copies,
                references_only=(
                    package["repository"] == "https://github.com/madsmtm/objc2"
                    and copies == ["LICENSE.md"]
                ),
            )
        )
    return rows


def pending(rows):
    return [row["name"] + "-" + row["version"] for row in rows
            if not row["files"] or not row["license"] or row["references_only"]]


def document(product, target, metadata, destination):
    packages = inventory(PRODUCTS[product], metadata, target)
    destination.mkdir(parents=True, exist_ok=False)
    rows = notices(packages, destination / "rust")
    write_json(destination / "dependencies.json", rows)
    return rows


def audit(target, destination):
    metadata = metadata_for(target)
    result = {}
    for product in PRODUCTS:
        root = destination / target / product
        rows = document(product, target, metadata, root)
        hashes = {path.relative_to(root).as_posix(): digest(path)
                  for path in sorted(root.rglob("*")) if path.is_file()}
        write_json(root / "hashes.json", hashes)
        result[product] = dict(
            packages=len(rows),
            missing=[row["name"] for row in rows if not row["files"]],
            review=pending(rows),
            hashes=digest(root / "hashes.json"),
        )
    return result


def main():
    from check_architecture import TARGETS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    targets = (*TARGETS, "x86_64-pc-windows-gnu")
    parser.add_argument("--target", choices=targets, action="append")
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=False)
    summary = dict(lock=digest(ROOT / "Cargo.lock"), targets={})
    for target in dict.fromkeys(args.target or TARGETS):
        summary["targets"][target] = audit(target, args.destination)
    write_json(args.destination / "summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
