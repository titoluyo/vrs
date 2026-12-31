"""Sigue la selección y el foco al mover la barra principal desde la paleta."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from atspi_keyboard import descendants
from atspi_probe import views
from orca_voice import complete, utterances
from orca_wayland import wayland

TEXT = "one two\nhola café\ntres\n"
EDITOR = "Editor de texto reader.txt, grupo 0"
FILTER = ["Command Palette", ">Toggle Primary Side Bar Visibility"]
FIRST = "View: Toggle Primary Side Bar Visibility, Ctrl+B"
THIRD = "View: Toggle Primary Side Bar Position"
MESSAGES = [
    "1 of 4, " + FIRST,
    "similar commands. 2 of 4, View: Toggle Secondary Side Bar Visibility, Ctrl+Alt+B",
    "3 of 4, " + THIRD,
]
STATES = {
    "editor": [[EDITOR, TEXT]],
    "search": [["Buscar en carpeta", "one"]],
    "hidden": [[EDITOR, TEXT]],
    "focus": [["Buscar en carpeta", "one"]],
    "restored": [[EDITOR, TEXT]],
    "palette": [FILTER, [FIRST, None]],
    "choice": [FILTER, [THIRD, None]],
    "other": [["Buscar en carpeta", "one"]],
    "last": [[EDITOR, TEXT]],
}


def observe():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    root = Atspi.get_desktop(0)
    focus = []
    for widget in descendants(root):
        name = widget.get_name()
        if name and widget.get_state_set().contains(Atspi.StateType.FOCUSED):
            text = widget.get_text_iface()
            focus.append([name, Atspi.Text.get_text(text, 0, -1) if text else None])
    return dict(views=list(views(root, Atspi)), focus=focus)


def validate(states, announcements, positions):
    for name, focus in STATES.items():
        expected = dict(name=EDITOR, focused=focus[0][0] == EDITOR, editable=True,
                        caret=3, selected="one", text=TEXT)
        if states[name]["views"] != [expected] or states[name]["focus"] != focus:
            raise ValueError(f"Editor o foco incorrecto en {name}")
    if positions or announcements != MESSAGES:
        raise ValueError("Lectura de la barra de estado o secuencia de comandos incorrecta")


def analyze(root, binary):
    def read(name):
        return (root / name).read_text("utf8")

    wayland(read("reader.log"), read("qt.log"))
    states = {name: json.loads(read(name + ".json")) for name in STATES}
    events = read("orca.log")
    announcements = re.findall(r"SPEECH OUTPUT: '([^']*Side Bar[^']*)'", events)
    positions = len(re.findall(r"SPEECH OUTPUT: .*Ir a la línea o columna button", events))
    validate(states, announcements, positions)
    audio = [complete(text, block, pcm) for text, block, pcm in
             utterances(read("log/speech-dispatcher.log"), (root / "voice.raw").read_bytes())
             if "Side Bar" in text]
    if [item["message"] for item in audio] != announcements:
        raise ValueError("Los anuncios de Orca y la voz sintetizada no coinciden")
    return dict(sha256=sha256(binary.read_bytes()).hexdigest(), states=states,
                announcements=announcements, positions=positions, audio=audio)


if __name__ == "__main__":
    report = observe() if len(sys.argv) == 1 else analyze(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(report, ensure_ascii=False, indent=2))
