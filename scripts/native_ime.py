"""Conectar las ventanas de composición con la sesión de Linux sin compartir el perfil."""

import os
from pathlib import Path
import re


def ibus_file():
    # Qt busca el fichero bajo HOME. Al aislarlo, indicar solo el de la pantalla activa.
    if address := os.environ.get("IBUS_ADDRESS_FILE"):
        return address
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    bus = config / "ibus/bus"
    if not config.is_absolute() or not bus.is_dir():
        return None
    host, _, number = os.environ.get("DISPLAY", "").partition(":")
    display = f"{host or 'unix'}-{number.partition('.')[0]}"
    if wayland := os.environ.get("WAYLAND_DISPLAY"):
        display = f"unix-{wayland}"
    matches = [p for p in bus.iterdir()
               if re.fullmatch(r"[0-9a-f]{32}-" + re.escape(display), p.name) and p.is_file()]
    return str(matches[0]) if len(matches) == 1 else None


def linux_input(env):
    for key in ("QT_IM_MODULE", "QT_IM_MODULES", "DBUS_SESSION_BUS_ADDRESS",
                "XDG_RUNTIME_DIR", "IBUS_USE_PORTAL"):
        if value := os.environ.get(key):
            env[key] = value
    if address := ibus_file():
        env["IBUS_ADDRESS_FILE"] = address
