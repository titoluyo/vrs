"""Inspección del enlace dinámico en los ensayos de recuperación de Linux."""

from pathlib import Path
import re

from check_install import MODULES, digest


def platform_names(wayland):
    return {"libqwayland.so", "libqwayland-generic.so"} if wayland else {"libqxcb.so"}


def module_names(libraries):
    """Identificar los módulos por SONAME, incluido el sufijo de versión de Debian."""
    result = {}
    for module in MODULES:
        names = [name for name in libraries
                 if re.fullmatch(rf"libQt6{module}\.so\.6(?:\.[0-9]+)*", name)]
        if len(names) != 1:
            raise ValueError(f"Módulo Qt ausente o duplicado · {module}")
        result[module] = names[0]
    return result


def replacement(path, wayland):
    root = path.resolve(strict=True)
    if any(c in str(root) for c in ":;$"):
        raise ValueError("Se requiere un único directorio sin variables del cargador")
    required = [root / "lib" / f"libQt6{module}.so.6" for module in MODULES]
    platforms = root / "plugins/platforms"
    for file in required:
        if not file.is_file() or not file.resolve().is_relative_to(root / "lib"):
            raise ValueError(f"Módulo de Qt ausente o externo · {file}")
    if not any(
        (platforms / file).is_file()
        and (platforms / file).resolve().is_relative_to(platforms)
        for file in platform_names(wayland)
    ):
        raise ValueError(f"Falta el complemento de plataforma en {platforms}")
    return root


def check_paths(paths, qt, wayland, plugins=None, alternate=None):
    """Comprueba las rutas reales de los objetos cargados, incluso tras guardar."""
    system = Path("/usr/lib")
    selected = {}
    platforms = set()
    for file in paths:
        allowed = file.is_relative_to(system)
        if qt and plugins and file.is_relative_to(plugins):
            allowed = True
        if alternate:
            local = file.is_relative_to(alternate / "lib")
            private_plugin = file.is_relative_to(alternate / "plugins")
            allowed |= local or private_plugin
            if file.name.startswith("libQt6") and not local:
                raise RuntimeError(f"Módulo Qt externo · {file}")
            if (
                "plugins" in file.parts or file.parent.name == "platforms"
            ) and not private_plugin:
                raise RuntimeError(f"Complemento Qt externo · {file}")
        if not allowed:
            raise RuntimeError(f"Dependencia fuera del entorno de ejecución · {file}")
        if file.parent.name == "platforms":
            platforms.add(file.name)
        if (
            file.name.startswith(("libQt6", "libwayland-client"))
            or "plugins" in file.parts
        ):
            if file.name in selected:
                raise RuntimeError(f"Biblioteca duplicada · {file.name}")
            selected[file.name] = file
    if qt:
        expected = platform_names(wayland)
        if len(platforms) != 1 or not platforms <= expected:
            raise RuntimeError(f"Plataforma Qt inesperada · {sorted(platforms)}")
        try:
            module_names(selected)
        except ValueError as error:
            raise RuntimeError(str(error)) from error
    elif platforms or any(name.startswith("libQt6") for name in selected):
        raise RuntimeError("El editor de recuperación cargó Qt")
    elif wayland and not any(name.startswith("libwayland-client") for name in selected):
        raise RuntimeError("Cliente Wayland ausente")
    return selected


def libraries(child, qt, wayland, plugins=None, alternate=None):
    files = set()
    for line in Path(f"/proc/{child.pid}/maps").read_text().splitlines():
        if "/" in line:
            file = Path("/" + line.split("/", 1)[1])
            if ".so" in file.name:
                files.add(file)
    selected = check_paths(files, qt, wayland, plugins, alternate)
    return {name: digest(file) for name, file in selected.items()}
