"""Recuperar solo egui desde un índice interno de confianza sin ejecutar el editor."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tarfile
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

import candidate_pair as pair
from check_install import digest
import check_recovery as linux
import linux_candidate
import macos_candidate as mac
import windows_candidate as windows


PRODUCT = "vrs-desktop"
TARGETS = (linux_candidate.TRIPLE, windows.MSVC, *mac.TARGETS.values())


def restore(index, checksum, target, output):
    raw = index.read_bytes()
    if sha256(raw).hexdigest() != checksum:
        raise ValueError("La huella del índice difiere de la referencia")
    data = json.loads(raw)
    if target == linux_candidate.TRIPLE:
        if set(data) != set(pair.PRODUCTS):
            raise ValueError("Se requiere el índice original de Linux")
        record = data[PRODUCT]
        filename = PRODUCT + ".tar.gz"
        handler = linux
    else:
        if target not in TARGETS:
            raise ValueError("Destino de recuperación desconocido")
        pair.validate_index(data, target)
        record = data["packages"][PRODUCT]
        data["packages"] = {PRODUCT: record}
        handler = windows if target == windows.MSVC else mac
        suffix = "zip" if handler is windows else mac.SUFFIX
        filename = f"{PRODUCT}-{target}.{suffix}"

    archive = index.parent / filename
    if archive.is_symlink() or not archive.is_file() or archive.stat().st_size != record["bytes"]:
        raise ValueError("Archivo de recuperación ausente o de tamaño incorrecto")
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(dir=output) as tmp:
        work = Path(tmp)
        # Extraer exactamente los bytes cotejados, aunque se sustituya el original.
        local = work / filename
        shutil.copyfile(archive, local)
        if digest(local) != record["archive"]:
            raise ValueError("La huella del paquete de recuperación es incorrecta")
        handler.extract(local, work, PRODUCT)
        root = work / PRODUCT
        if handler is linux:
            linux_candidate.verify(root, record)
        elif handler is mac:
            mac.verify_contents(data, work, False)
        else:
            pair.verify_contents(data, work, windows.contents, windows.executable)
        root.rename(output / PRODUCT)
    return output / PRODUCT / "bin" / (PRODUCT + (".exe" if handler is windows else ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path, help="packages.json original")
    parser.add_argument("output", type=Path, help="Directorio nuevo")
    parser.add_argument("--target", required=True, choices=TARGETS)
    parser.add_argument("--sha256", required=True, help="Huella del índice obtenida por separado")
    args = parser.parse_args()
    try:
        print(restore(args.index, args.sha256, args.target, args.output))
    except (OSError, ValueError, TypeError, KeyError, tarfile.TarError, BadZipFile) as error:
        parser.error(str(error))
