"""Rutas de diagnóstico estables para los binarios de Linux."""

import os
from pathlib import Path
import shlex


def remap(env, work, sysroot):
    # El registro, la biblioteca estándar y CXX pueden incorporar rutas en los mensajes de error.
    cargo = Path(env.get("CARGO_HOME", Path.home() / ".cargo")).absolute()
    # El rustc de la distribución puede compartir /usr con las rutas de ejecución de XDG.
    if sysroot in (Path("/usr"), Path("/usr/local")):
        sysroot = sysroot / "lib/rustlib"
    paths = {work: "/src/vrs", cargo: "/src/cargo", sysroot: "/src/rust"}
    paths.update({path.resolve(): alias for path, alias in paths.items()})
    mappings = [f"{path}={alias}" for path, alias in paths.items()]

    # Cargo da prioridad a la forma codificada. Conservar las opciones de makepkg.
    encoded = env.get("CARGO_ENCODED_RUSTFLAGS")
    flags = encoded.split("\x1f") if encoded else []
    if encoded is None:
        flags = env.get("RUSTFLAGS", "").split()
    flags.extend("--remap-path-prefix=" + m for m in mappings)
    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
    env["CC_SHELL_ESCAPED_FLAGS"] = "1"
    for key in ("CFLAGS", "CXXFLAGS"):
        options = shlex.split(env.get(key, ""))
        options.extend("-ffile-prefix-map=" + m for m in mappings)
        env[key] = shlex.join(options)
    return paths


def check_paths(binary, paths):
    data = binary.read_bytes()
    for path in paths:
        if os.fsencode(path) + b"/" in data:
            raise ValueError(f"{binary.name} contiene la ruta de compilación {path}")
