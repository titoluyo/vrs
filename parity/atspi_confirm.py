"""Dos confirmaciones de cierre en el escritorio privado de orca_wayland.sh."""

import json
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep

from atspi_keyboard import descendants, press
from atspi_tabs import tab_label


def announcement(path):
    return f"Cambios sin guardar · {path}"


def confirm(root, pid, path, choice, atspi):
    expected = announcement(path)
    question = f"¿Guardar los cambios de «{path}»?"
    deadline = monotonic() + 10
    while monotonic() < deadline:
        sleep(0.2)
        for alert in descendants(root):
            if (alert.get_role() != atspi.Role.ALERT or alert.get_process_id() != pid
                    or alert.get_name() != expected):
                continue
            children = list(descendants(alert))
            labels = [item.get_name() for item in children if item.get_role() == atspi.Role.LABEL]
            buttons = {item.get_name(): item for item in children
                       if item.get_role() == atspi.Role.PUSH_BUTTON}
            if question not in labels or not {"Save", "Discard", "Cancel"} <= buttons.keys():
                continue
            if not buttons["Save"].get_state_set().contains(atspi.StateType.FOCUSED):
                continue
            log = (Path.home() / "orca.log").read_text("utf8")
            speech = f"alert {expected}"
            if f"SPEECH OUTPUT: '{speech}'" not in log:
                continue
            record = dict(label=question, alert=alert.get_name(), speech=speech,
                          focus=buttons["Save"].get_name(), choice=buttons[choice].get_name())
            press(buttons[choice], atspi)
            return {key: text.replace(str(Path.home()), "$HOME") for key, text in record.items()}
    raise ValueError(f"No se verificó la alerta de {path}")


def editor_name(folder):
    return f"Editor de texto same & name.txt {folder}, grupo 0"


def tab_names(root, pid, atspi, folder, since):
    tabs = []
    buttons = []
    selected = []
    for bar in descendants(root):
        if bar.get_role() != atspi.Role.PAGE_TAB_LIST or bar.get_process_id() != pid:
            continue
        for node in descendants(bar):
            name = node.get_name() or ""
            if node.get_role() == atspi.Role.PAGE_TAB:
                name = tab_label(name)
                tabs.append(name)
                if node.get_state_set().contains(atspi.StateType.SELECTED):
                    selected.append(name)
            elif name.startswith("Cerrar "):
                buttons.append(name)
    expected = ["same & name.txt one", "same & name.txt two"]
    if (tabs != expected or sorted(buttons) != [f"Cerrar {name}" for name in expected]
            or selected != [f"same & name.txt {folder}"]):
        raise ValueError(f"Pestañas inesperadas: {tabs}, {buttons}, {selected}")
    speech = editor_name(folder) + " text"
    deadline = monotonic() + 8
    while monotonic() < deadline:
        log = (Path.home() / "orca.log").read_text("utf8")
        _, marker, output = log.rpartition(f"SPEECH OUTPUT: '{since}'")
        if marker and f"SPEECH OUTPUT: '{speech}'" in output:
            return dict(tabs=tabs, close=sorted(buttons), selected=selected[0], speech=speech)
        sleep(0.1)
    raise ValueError(f"Falta el anuncio de {folder} después de {since}")


def focused_text(root, pid, atspi, folder):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        for node in descendants(root):
            if (node.get_role() == atspi.Role.TEXT and node.get_name() == editor_name(folder)
                    and node.get_process_id() == pid
                    and node.get_state_set().contains(atspi.StateType.FOCUSED)):
                return atspi.Text.get_text(node.get_text_iface(), 0, -1)
        sleep(0.1)
    raise ValueError("No volvió el foco al editor")


def exercise(root, pid, atspi):
    records = []
    for folder, choice in [("one", "Discard"), ("two", "Cancel")]:
        path = Path.home() / folder / "same & name.txt"
        records.append(confirm(root, pid, path, choice, atspi))
        sleep(0.5)
    second = focused_text(root, pid, atspi, "two")
    alert = records[-1]["speech"].replace("$HOME", str(Path.home()))
    before = tab_names(root, pid, atspi, "two", alert)
    subprocess.run(["wtype", "-M", "ctrl", "-k", "Tab", "-s", "400", "-k", "Return",
                    "-m", "ctrl", "-s", "700"], check=True, timeout=5)
    first = focused_text(root, pid, atspi, "one")
    after = tab_names(root, pid, atspi, "one", before["speech"])
    if (first, second) != ("xbase\r\n", "ybase\r\n"):
        raise ValueError(f"Texto inesperado después de cancelar: {first!r}, {second!r}")
    return dict(confirmations=records, after_cancel=dict(one=first, two=second),
                before_cycle=before, after_cycle=after)


if __name__ == "__main__":
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    print(json.dumps(exercise(Atspi.get_desktop(0), int(sys.argv[1]), Atspi), indent=2, ensure_ascii=False))
