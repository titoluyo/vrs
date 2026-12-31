"""Extrae identificadores declarados. Nunca carga código de extensión."""

import argparse
import json
from pathlib import Path
from fixture import verify


def items(value):
    return value if isinstance(value, list) else [value]


def inventory(resources):
    result = {}
    for name in verify(resources):
        manifest = resources / "extensions" / name / "package.json"
        data = json.loads(manifest.read_text("utf-8-sig"))
        c = data.get("contributes", {})
        result[name] = dict(
            version=data["version"],
            areas=sorted(c),
            commands=[v["command"] for v in items(c.get("commands", []))],
            settings=sorted(
                k
                for v in items(c.get("configuration", []))
                for k in v.get("properties", {})
            ),
            views={
                k: [v["id"] for v in values] for k, values in c.get("views", {}).items()
            },
            menus={
                k: [v.get("command") or v.get("submenu") for v in values]
                for k, values in c.get("menus", {}).items()
            },
            bindings=[
                {
                    k: v[k]
                    for k in ("command", "key", "win", "linux", "mac", "when")
                    if k in v
                }
                for v in items(c.get("keybindings", []))
            ],
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("resources", type=Path)
    print(json.dumps(inventory(parser.parse_args().resources), indent=2))
