"""Inspecciona el arranque y Ctrl+N en la sesión privada de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

from atspi_cache import summarize
from atspi_files import snapshot
from atspi_keyboard import descendants
from atspi_tabs import tab_label
from orca_wayland import tab_events


def check(record):
    direct = record["mode"] == "start-file"
    if not direct and record["mode"] != "start-folder":
        return False
    initial = ["nota.txt"] if direct else []
    editor = ["Editor de texto nota.txt, grupo 0", "uno"] if direct else ["Editor de texto, grupo 0", ""]
    return (
        not record["initial_close"] and not record["missing"]
        and record["editors"] == [editor, ["Editor de texto Untitled-1, grupo 0", ""], editor]
        and record["selected"] == [initial, ["Untitled-1"], initial]
        and record["saved"] == "uno"
    )


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    def inspect():
        editors.append(snapshot(Atspi, editor=True))
        selected.append([tab_label(item.get_name()) for item in descendants(Atspi.get_desktop(0))
                         if item.get_role() == Atspi.Role.PAGE_TAB and
                         item.get_state_set().contains(Atspi.StateType.SELECTED)])

    editors, selected = [], []
    sleep(1)
    inspect()
    # La primera pestaña creada por el usuario también se llama Untitled-1.
    # Leer la caché antes del atajo para distinguir los dos casos.
    qt = (Path.home() / "qt.log").read_text("utf8").splitlines()
    initial_close = sum('name="Cerrar Untitled-1" role=Button' in line for line in qt)
    for key in ("ctrl+n", "ctrl+w"):
        subprocess.run(["xdotool", "key", "--delay", "80", key], check=True, timeout=5)
        sleep(1)
        inspect()
    saved = (Path.home() / "project/a/nota.txt").read_text("utf8")
    return dict(mode=os.environ["VRS_FILES"], initial_close=initial_close,
                missing=summarize(qt), editors=editors, selected=selected, saved=saved)


def check_close(lines):
    # Una interfaz todavía registrada pero inválida también impide la consulta.
    return not summarize(lines) and not any("Accessible invalid:" in line for line in lines)


def reader_events(log):
    # El foco de lectura puede cambiar después de recibir el foco de teclado.
    # Registrar solo los textos del caso fijo, sin rutas ni datos del equipo.
    messages = re.findall(r"SPEECH OUTPUT: '(Editor de texto (?:nota\.txt|Untitled-1), grupo 0 text|uno)\.?'", log)
    return dict(**tab_events(log), messages=messages,
                removed=log.count("Dequeued object:children-changed:remove for [page tab list"),
                transfers=len(re.findall(r"Changing locus of focus from .* to \[page tab:", log)))


def check_reader(record):
    original = "Editor de texto nota.txt, grupo 0 text"
    return record == dict(selection=2, focus=0, speech=0, transfers=0, removed=1,
                          messages=[original, "uno", "Editor de texto Untitled-1, grupo 0 text",
                                    original, "uno"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--reader"]:
        events = reader_events((Path.home() / "orca.log").read_text("utf8"))
        print(json.dumps(events, indent=2))
        if not check_reader(events):
            raise SystemExit("Revisar los avisos de selección, el foco o la lectura del documento")
        raise SystemExit(0)

    result = sample()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not check(result):
        raise SystemExit("No coinciden el arranque, la creación o el cierre del documento sin ruta")
    with (Path.home() / "qt.log").open(encoding="utf8") as log:
        if not check_close(log.readlines()):
            raise SystemExit("Consultas a referencias retiradas al crear o cerrar la pestaña")
