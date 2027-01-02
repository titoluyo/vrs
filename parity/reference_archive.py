"""Identificar los ZIP de referencia sin extraer, instalar ni ejecutar VS Code."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

from fixture import LOCK, verify


ARCHIVES = json.loads(Path(__file__).with_name("reference_archives.json").read_bytes())


def url(target):
    return f"https://update.code.visualstudio.com/{LOCK['version']}/{target}/stable"


def inspect_archive(path, target):
    with path.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != ARCHIVES[target]["sha256"]:
            raise ValueError(f"SHA-256 distinto para {target}")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError("Entradas duplicadas en el ZIP")
            suffix = "resources/app" if target == "win32-x64-archive" else "Contents/Resources/app"
            roots = [PurePosixPath(name).parent for name in names
                     if PurePosixPath(name).match(f"{suffix}/product.json")]
            if len(roots) != 1:
                raise ValueError("Se esperaba una sola aplicación de referencia")
            resources = roots[0].as_posix()
            manifests = verify(zipfile.Path(archive) / resources)
            if not manifests:
                raise ValueError("No hay manifiestos de extensiones integradas")
    return dict(target=target, version=LOCK["version"], commit=LOCK["commit"],
                sha256=checksum, resources=resources, manifests=manifests)


def notice(result):
    baseline = json.loads(Path(__file__).with_name("builtin-linux.json").read_bytes())
    manifests = result["manifests"]
    # Publicar solo diferencias entre huellas, nunca los archivos del proveedor.
    delta = {name: manifests.get(name) for name in sorted(baseline.keys() | manifests.keys())
             if baseline.get(name) != manifests.get(name)}
    canonical = json.dumps(manifests, sort_keys=True).encode()
    summary = {key: value for key, value in result.items() if key != "manifests"}
    summary.update(count=len(manifests), manifest_sha256=hashlib.sha256(canonical).hexdigest(),
                   delta=delta)
    return json.dumps(summary, sort_keys=True, separators=(",", ":"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=ARCHIVES)
    parser.add_argument("archive", type=Path, nargs="?")
    parser.add_argument("--notice", action="store_true", help="Anotar las diferencias con Linux en CI")
    args = parser.parse_args()
    if args.notice and args.archive is None:
        parser.error("Indica un archivo para generar la anotación")
    if args.archive is None:
        print(url(args.target))
    else:
        try:
            result = inspect_archive(args.archive, args.target)
            if args.notice:
                print("::notice::VRS reference " + notice(result).replace("%", "%25"))
            else:
                print(json.dumps(result, indent=2))
        except (OSError, KeyError, ValueError, zipfile.BadZipFile) as error:
            if args.notice:
                print(f"::error::Referencia {args.target} inválida · {type(error).__name__}")
            parser.error(str(error))
