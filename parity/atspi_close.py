"""P02. Identidad del botón de cierre en la sesión privada de orca.sh."""

import json
from pathlib import Path
import subprocess
from time import sleep

from atspi_files import snapshot
from atspi_keyboard import descendants, press


def check(record):
    return (
        record["before"] == ["Cerrar nota.txt a", "Cerrar nota.txt b"]
        and record["after"] == ["Cerrar nota.txt"]
        and record["action"] == "Press"
        and record["same_survivor"] and not record["reused_removed"]
        and record["initial"] == ["Editor de texto nota.txt b, grupo 0", "xdos"]
        and record["remaining"] == ["Editor de texto nota.txt, grupo 0", "xdos"]
        and record["saved"] == ["uno", "dos"]
        and record["missing_during_close"] == 0
    )


def close_buttons(atspi):
    bar, = [node for node in descendants(atspi.get_desktop(0))
            if node.get_role() == atspi.Role.PAGE_TAB_LIST and node.get_name() == "Pestañas del grupo"]
    return {button.get_name(): button for button in descendants(bar)
            if button.get_role() == atspi.Role.BUTTON and button.get_name().startswith("Cerrar ")
            and button.get_state_set().contains(atspi.StateType.SHOWING)}


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    def key(*keys):
        subprocess.run(["xdotool", "key", "--delay", "80", *keys], check=True)
        sleep(1)

    for folder in ("a", "b"):
        key("ctrl+p", folder, "slash", "n")
        key("Return")
    key("ctrl+Home", "x")
    initial = snapshot(Atspi, editor=True)
    before = close_buttons(Atspi)
    removed = before["Cerrar nota.txt a"]
    survivor = before["Cerrar nota.txt b"]
    log = Path.home() / "qt.log"
    start = log.stat().st_size
    action = press(removed, Atspi)
    sleep(1)
    after = close_buttons(Atspi)
    current, = after.values()
    remaining = snapshot(Atspi, editor=True)
    with log.open("rb") as stream:
        stream.seek(start)
        missing = stream.read().count(b"Could not find accessible on path:")
    project = Path.home() / "project"
    saved = [(project / folder / "nota.txt").read_text("utf8") for folder in ("a", "b")]
    return dict(before=sorted(before), after=sorted(after), action=action,
                same_survivor=current == survivor, reused_removed=current == removed,
                initial=initial, remaining=remaining, saved=saved, missing_during_close=missing)


if __name__ == "__main__":
    result = sample()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not check(result):
        raise SystemExit("Cambió el destino de la acción de cierre o el contenido de la vista")
