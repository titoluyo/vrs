"""Comprueba las dependencias del workspace de producto. Ver ADR 0001."""

from collections import deque
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TARGETS = (
    "x86_64-unknown-linux-gnu",  # X11 y Wayland
    "x86_64-apple-darwin",
    "aarch64-apple-darwin",
    "x86_64-pc-windows-msvc",
)

# Dependencias directas entre miembros. Cada nueva crate requiere una decisión.
INTERNAL = {
    "vrs-core": set(),
    "vrs-editor": {"vrs-core"},
    "vrs-workspace": {"vrs-editor"},
    "vrs-commands": {"vrs-editor"},
    "vrs-extensions": set(),
    "vrs-services": {"vrs-editor", "vrs-workspace", "vrs-extensions"},
    "vrs-app": {"vrs-workspace", "vrs-commands"},
    "vrs": {"vrs-core"},
    "vrs-qt-bridge": {"vrs-app", "vrs-workspace", "vrs-editor", "vrs-commands", "vrs-services"},
    "vrs-desktop": {"vrs-app", "vrs-services", "vrs-commands", "vrs-editor", "vrs-workspace"},
}
DEV_ONLY = {"vrs-app": {"vrs-editor"}}
GRAPHICAL = {"vrs-desktop"}
# Nombres de paquetes de Cargo, incluidos los que llegan a través de terceros.
UI_FAMILIES = (
    "egui",
    "eframe",
    "epaint",
    "winit",
    "wgpu",
    "accesskit",
    "qt",
    "qt5",
    "qt6",
    "cxx-qt",
    "qmetaobject",
    "qmetatype",
    "qttypes",
    "ritual",
    "gpui",
    "slint",
    "i-slint",
    "iced",
    "gtk",
    "gtk4",
)


def is_ui(name):
    package = name.lower().replace("_", "-")
    return any(
        package == family or package.startswith(family + "-") for family in UI_FAMILIES
    )


def violations(metadata):
    packages = {p["id"]: p for p in metadata["packages"]}
    members = set(metadata["workspace_members"])
    nodes = {node["id"]: node["deps"] for node in metadata["resolve"]["nodes"]}
    graph = {key: {edge["pkg"] for edge in deps} for key, deps in nodes.items()}
    errors = set()
    for source in members:
        name = packages[source]["name"]
        if name not in INTERNAL:
            errors.add(f"{name} sin regla de arquitectura")
            continue
        for edge in nodes[source]:
            if edge["pkg"] not in members:
                continue
            dependency = packages[edge["pkg"]]["name"]
            kinds = {entry["kind"] for entry in edge.get("dep_kinds", [])}
            if kinds == {"dev"} and dependency in DEV_ONLY.get(name, set()):
                continue
            if dependency not in INTERNAL[name]:
                errors.add(f"dependencia interna prohibida {name} -> {dependency}")

        # Recorrer por ID, incluso con alias o varias versiones del mismo paquete.
        seen = {source}
        queue = deque([(source, name)])
        while queue:
            current, path = queue.popleft()
            for target in sorted(graph[current]):
                package = packages[target]
                dep = package["name"]
                route = f"{path} -> {dep}"
                if target == source:
                    errors.add(f"ciclo del workspace {route}")
                if target in seen:
                    continue
                seen.add(target)
                if target not in members and package["source"] is None:
                    errors.add(f"paquete local fuera del workspace {route}")
                if name not in GRAPHICAL and (dep in GRAPHICAL or is_ui(dep)):
                    errors.add(f"interfaz gráfica en una capa independiente {route}")
                queue.append((target, route))
    return sorted(errors)


def main():
    failed = False
    for target in TARGETS:
        command = [
            "cargo",
            "metadata",
            "--format-version",
            "1",
            "--locked",
            "--all-features",
            "--filter-platform",
            target,
        ]
        try:
            metadata = json.loads(subprocess.check_output(command, cwd=ROOT))
        except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as error:
            print(
                f"{target} · error al obtener el grafo de Cargo · {error}",
                file=sys.stderr,
            )
            return 1
        errors = violations(metadata)
        if errors:
            failed = True
            for message in errors:
                print(f"{target} · {message}", file=sys.stderr)
        else:
            print(
                f"{target} · {len(metadata['workspace_members'])} miembros verificados"
            )
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
