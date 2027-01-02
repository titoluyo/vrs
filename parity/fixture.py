"""Paquete de prueba reproducible. Solo escribe en un directorio nuevo."""

import argparse
import hashlib
import json
from pathlib import Path

LOCK = json.loads(Path(__file__).with_name("reference.json").read_text("utf8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files(root):
    return {
        p.relative_to(root).as_posix(): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def prepare(base):
    base.mkdir(parents=True, exist_ok=False)
    root = base / "project"
    (root / "src").mkdir(parents=True)
    lines = ["001 café e\u0301 🌍"] + [f"{i:03} texto" for i in range(2, 201)]
    (root / "a.txt").write_bytes("\r\n".join(lines).encode())
    (root / "b.txt").write_bytes(b"uno\ndos")
    (root / "src/c.txt").write_bytes(b"")
    profile = base / "profile/User"
    profile.mkdir(parents=True)
    (profile / "settings.json").write_text(json.dumps(LOCK["settings"]), "utf8")
    (base / "initial.json").write_text(json.dumps(files(root), indent=2), "utf8")
    return root


def verify(resources):
    read = lambda name: json.loads((resources / name).read_text("utf8"))
    version = read("package.json")["version"]
    commit = read("product.json")["commit"]
    if (version, commit) != (LOCK["version"], LOCK["commit"]):
        raise ValueError(f"Referencia incorrecta: {version} {commit}")
    return {
        p.parent.name: digest(p)
        for p in sorted((resources / "extensions").glob("*/package.json"), key=lambda item: item.parent.name)
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--resources", type=Path, help="resources/app de VS Code")
    args = parser.parse_args()
    if args.resources:
        print(json.dumps(verify(args.resources), indent=2))
    prepare(args.directory)
