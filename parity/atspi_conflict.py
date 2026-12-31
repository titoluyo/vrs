"""Recuperación ante una escritura externa en el Xvfb privado de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

from atspi_burst import focused
from atspi_cache import summarize
from atspi_cycle import prepare_tabs, send


EXTERNAL = "otra versión 🌐\r\n"
ERROR = ("Error al guardar · El archivo cambió fuera de esta ventana. "
         "Usa «Guardar como» en otra ruta para conservar tu versión.")


def check(result):
    view = ["Editor de texto nota.txt, grupo 0", "xuno"]
    return (result["initial"] == view and result["steps"] == [
        dict(action="save", editor=view, disk=EXTERNAL),
        dict(action="close", editor=view, disk=EXTERNAL),
        dict(action="retry", editor=view, disk="xuno"),
    ] and result["speech"] == [ERROR, "confirm", ERROR, "Guardado"]
        and not result["missing"] and not result["invalid"])


def speech(log):
    messages = []
    for line in re.findall(r"SPEECH OUTPUT: '([^']*)'", log):
        if line.startswith("alert Cambios sin guardar · "):
            messages.append("confirm")
        elif line.startswith(("Error al guardar", "Guardado")):
            messages.append(line)
    return messages


def sample():
    project = Path.home() / "project"
    path = project / "a" / "nota.txt"
    if (os.environ.get("VRS_FILES") != "conflict" or os.environ.get("VRS_SAMPLE") != str(project)
            or path.resolve() != path or path.read_bytes() != b"uno"):
        raise ValueError("Se requiere el proyecto privado de orca.sh")
    prepare_tabs(("a",))
    initial = focused()
    path.write_bytes(EXTERNAL.encode())
    steps = []
    for action in ("save", "close", "retry"):
        if action == "retry":
            if path.read_bytes() != EXTERNAL.encode():
                raise ValueError("Se perdió la versión externa")
            path.write_bytes(b"uno")
        if action == "close":
            x11 = not os.environ.get("VRS_WESTON")
            if x11:
                window = subprocess.check_output(["xdotool", "getwindowfocus"]).strip()
            send("key", "ctrl+w")
            sleep(1)
            send("key", "Return")
            # Xvfb sin gestor de ventanas no reactiva el padre del diálogo.
            if x11:
                sleep(0.3)
                send("windowfocus", window)
        else:
            send("key", "ctrl+s")
        steps.append(dict(action=action, editor=focused(), disk=path.read_bytes().decode()))
    return dict(initial=initial, steps=steps)


def observe(home):
    # Esperar a que salga Orca para incluir las últimas frases del registro.
    data = json.loads((home / "files.json").read_bytes())
    qt = (home / "qt.log").read_text("utf8")
    data.update(speech=speech((home / "orca.log").read_text("utf8")),
                missing=summarize(qt.splitlines()),
                invalid=qt.count("Received text event for invalid interface"))
    return data


if __name__ == "__main__":
    reader = sys.argv[1:] == ["--reader"]
    result = observe(Path.home()) if reader else sample()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if reader and not check(result):
        raise SystemExit("Falló la recuperación del conflicto con Orca")
