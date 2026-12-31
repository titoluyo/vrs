"""Comparar dos paquetes internos de Arch sin instalar ni ejecutar su contenido."""

import argparse
from contextlib import contextmanager
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import tempfile

from check_install import digest


BINARY = "usr/bin/vrs-qt"
REQUIRED = {BINARY, "usr/share/applications/vrs-qt-preview.desktop",
            "usr/share/licenses/vrs-qt-preview/dependencies.json", ".PKGINFO", ".MTREE", ".BUILDINFO"}


def inventory(archive):
    entries = {}
    raw = {}
    build_record = None
    for item in archive:
        name = item.name
        path = PurePosixPath(name)
        if name in entries or path.is_absolute() or ".." in path.parts or str(path) != name:
            raise ValueError(f"Ruta repetida o inválida en el paquete · {name}")
        if not (item.isfile() or item.isdir()) or (name in REQUIRED and not item.isfile()):
            raise ValueError(f"Tipo de entrada inesperado · {name}")
        data = archive.extractfile(item).read() if item.isfile() else b""
        if name == ".BUILDINFO":
            raw[name] = hashlib.sha256(data).hexdigest()
            # makepkg conserva el origen de cada compilación en el paquete original.
            build_size = len(data)
            data = re.sub(rb"^(builddir|startdir) = .*$", rb"\1 = <local>", data, flags=re.M)
        elif name == ".MTREE":
            raw[name] = hashlib.sha256(data).hexdigest()
            lines = gzip.decompress(data).splitlines(keepends=True)
            records = [line for line in lines if line.startswith(b"./.BUILDINFO ")]
            if len(records) != 1:
                raise ValueError("Se esperaba una entrada de .BUILDINFO en .MTREE")
            build_record = records[0]
            data = b"".join(lines).replace(build_record, re.sub(
                rb" (size|sha256digest)=[^\s]+", rb" \1=<local>", build_record))
        entries[name] = (item.isdir(), item.mode, item.uid, item.gid, item.mtime,
                         hashlib.sha256(data).hexdigest())
    if missing := REQUIRED.difference(entries):
        raise ValueError(f"Paquete incompleto · {sorted(missing)}")
    if (f"size={build_size}".encode() not in build_record.split()
            or f"sha256digest={raw['.BUILDINFO']}".encode() not in build_record.split()):
        raise ValueError("El índice .MTREE difiere de .BUILDINFO")
    return entries, raw


@contextmanager
def open_package(package):
    with tempfile.TemporaryFile() as stream:
        subprocess.run(["zstd", "-dc", "--", package], stdout=stream, check=True)
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:") as archive:
            yield archive


def checked_digest(package):
    checksum = digest(package)
    sidecar = package.with_name(package.name + ".sha256")
    if sidecar.read_text("utf8").splitlines() != [f"{checksum}  {package.name}"]:
        raise ValueError("La suma SHA-256 no corresponde al paquete")
    return checksum


def arch_binary(package, directory):
    """Extraer solo el ejecutable identificado por la receta local de Arch."""
    checksum = checked_digest(package)
    binary = directory / BINARY
    with open_package(package) as archive:
        entries, _metadata = inventory(archive)
        if not entries[BINARY][1] & 0o100:
            raise ValueError("El paquete no concede permiso de ejecución")
        binary.parent.mkdir(parents=True)
        with archive.extractfile(BINARY) as source, binary.open("xb") as target:
            target.write(source.read())
    if digest(binary) != entries[BINARY][-1] or digest(package) != checksum:
        raise ValueError("El paquete cambió durante la extracción")
    binary.chmod(0o700)
    return checksum


def inspect(package):
    with open_package(package) as archive:
        return inventory(archive)


def compare(first, second):
    left, original = first
    right, repeated = second
    changed = sorted(k for k in left.keys() | right.keys() if left.get(k) != right.get(k))
    if changed:
        raise ValueError(f"Diferencias entre compilaciones · {changed}")
    return dict(binary=left[BINARY][-1],
                installed_files=sum(k.startswith("usr/") and not v[0] for k, v in left.items()),
                metadata_changed=sorted(k for k in original if original[k] != repeated[k]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packages", type=Path, nargs=2)
    args = parser.parse_args()
    first, second = args.packages
    if first.samefile(second):
        parser.error("Usa dos compilaciones independientes")
    report = compare(inspect(first), inspect(second))
    report["archives"] = [digest(first), digest(second)]
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
