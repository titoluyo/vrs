"""Inspección estática de las dependencias Mach-O del editor y Cocoa."""

from collections import deque
from pathlib import Path
import plistlib
import re
import subprocess


LOADS = {"LC_LOAD_DYLIB", "LC_LOAD_UPWARD_DYLIB", "LC_REEXPORT_DYLIB", "LC_LOAD_WEAK_DYLIB"}


def commands(text):
    # otool -l incluye los espacios del nombre y al final la posición del campo.
    # LC_ID_DYLIB identifica al propio módulo y no es una dependencia.
    paths, imports = [], []
    blocks = re.split(r"^Load command [0-9]+\s*$", text, flags=re.MULTILINE)
    if len(blocks) < 2:
        raise ValueError("Sin comandos de carga Mach-O")
    for block in blocks[1:]:
        command = re.search(r"^\s*cmd\s+(\S+)", block, re.MULTILINE)
        if not command:
            raise ValueError("Comando Mach-O sin nombre")
        kind = command[1]
        if kind not in LOADS and kind != "LC_RPATH":
            continue
        field = "path" if kind == "LC_RPATH" else "name"
        value = re.search(
            rf"^\s*{field}\s+(.+) \(offset \d+\)\s*$", block, re.MULTILINE
        )
        if not value:
            raise ValueError(f"Falta {field} en {kind}")
        if kind == "LC_RPATH":
            paths.append(value[1])
        else:
            imports.append((value[1], kind == "LC_LOAD_WEAK_DYLIB"))
    return paths, imports


def inspect(path, arch, cross):
    prefix = "llvm-" if cross else ""
    try:
        subprocess.run([prefix + "lipo", path, "-verify_arch", arch], check=True)
    except subprocess.CalledProcessError as error:
        raise ValueError(f"Fallo de arquitectura {arch} en {path.name}") from error
    text = subprocess.check_output(
        [prefix + "otool", "-arch", arch, "-l", path], text=True
    )
    return commands(text)


def system_path(name):
    # Estas imágenes pueden existir únicamente en la caché compartida de dyld.
    return name.startswith(("/System/Library/", "/usr/lib/")) and ".." not in Path(name).parts


def local(contents, directory, suffix):
    if Path(suffix).is_absolute():
        raise ValueError(f"Ruta absoluta tras una variable · {suffix}")
    path = (directory / suffix).resolve()
    if not path.is_relative_to(contents):
        raise ValueError(f"Ruta fuera de la aplicación · {path}")
    return path


def expand(contents, loader, name):
    variable, _, suffix = name.partition("/")
    if variable == "@executable_path":
        return local(contents, contents / "MacOS", suffix)
    if variable == "@loader_path":
        return local(contents, loader.parent, suffix)
    raise ValueError(f"Ruta no reubicable en {loader.name} · {name}")


def check(contents, paths, arch, cross=False):
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    executable, *frameworks, cocoa = paths
    if not isinstance(info, dict) or info.get("CFBundleExecutable") != executable.name:
        raise ValueError("CFBundleExecutable no identifica al editor instalado")
    pending = deque([(executable, ())])
    checked = []
    while pending:
        binary, inherited = pending.popleft()
        if binary in checked:
            continue
        if not binary.is_relative_to(contents):
            raise ValueError(f"Binario fuera de la aplicación · {binary}")
        checked.append(binary)
        rpaths, imports = inspect(binary, arch, cross)
        own = [expand(contents, binary, p) for p in rpaths if not system_path(p)]
        search = tuple(dict.fromkeys((*own, *inherited)))
        for name, weak in imports:
            if system_path(name):
                continue
            if name.startswith("@rpath/"):
                suffix = name.removeprefix("@rpath/")
                candidates = (local(contents, root, suffix) for root in search)
            else:
                candidates = (expand(contents, binary, name),)
            target = next((p for p in candidates if p.is_file()), None)
            if target is None:
                if weak:
                    continue
                raise ValueError(f"Dependencia ausente de {binary.name} · {name}")
            pending.append((target, search))
        if binary == executable:
            # Cocoa se carga como complemento, sin LC_LOAD_DYLIB en el editor.
            pending.append((cocoa, search))
    for framework in frameworks:
        if framework not in checked:
            raise ValueError(f"El grafo no alcanza el módulo instalado · {framework.name}")
    return checked
