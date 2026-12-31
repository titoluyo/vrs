"""Foco, selección y anuncios al cambiar de lista en el selector de sangría."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from atspi_commands import EDITOR, TEXT, observe
from atspi_keyboard import descendants, press
from orca_voice import complete, utterances
from orca_wayland import wayland

ACTION = "Select Action"
WIDTH = "Select Tab Size for Current File"
SPACES = "Indent Using Spaces"
TABS = "Indent Using Tabs"
CONFIGURED = "4  Configured Tab Size"
BUTTON = " · Cambiar la sangría del documento"
BEFORE = "Spaces: 4" + BUTTON
AFTER = "Tab Size: 3" + BUTTON
STATES = {
    "editor": (BEFORE, None, None),
    "actions": (BEFORE, ACTION, SPACES),
    "tabs": (BEFORE, ACTION, TABS),
    "widths": (BEFORE, WIDTH, CONFIGURED),
    "three": (BEFORE, WIDTH, "3"),
    "applied": (AFTER, None, None),
    "reopen": (AFTER, ACTION, SPACES),
    "choice": (AFTER, WIDTH, "3"),
    "cancelled": (AFTER, None, None),
}
ROWS = ["change view. 1 of 7, " + SPACES, "2 of 7, " + TABS, "4 of 8, " + CONFIGURED, "3 of 8, 3"]


def inspect(pid, activate):
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    for item in descendants(Atspi.get_desktop(0)):
        name = item.get_name()
        if name and name.endswith(BUTTON) and item.get_process_id() == pid:
            if activate:
                return press(item, Atspi)
            return dict(button=name, **observe())
    raise ValueError("Falta el indicador de sangría")


def validate(states, messages):
    for name, (button, field, row) in STATES.items():
        view = dict(name=EDITOR, editable=True, focused=not field, caret=3, selected="one", text=TEXT)
        focus = [[field, ""], [row, None]] if field else [[EDITOR, TEXT]]
        if states[name] != dict(button=button, views=[view], focus=focus):
            raise ValueError(f"Foco, modo o selección inesperados en {name}")
    # Orca puede decir el nombre del campo antes o después de la opción.
    parts = [[]]
    for message in messages:
        if message == EDITOR + " text":
            parts.append([])
        else:
            parts[-1].append(message)
    if len(parts) != 4 or parts[0] or parts[3]:
        raise ValueError("Regreso incorrecto al editor")
    for group, wanted in zip(parts[1:3], [ROWS, [ROWS[0], ROWS[3]]], strict=True):
        labels = [s.removesuffix(" text") for s in group if s.startswith("Select ")]
        if labels != [ACTION, WIDTH] or [s for s in group if not s.startswith("Select ")] != wanted:
            raise ValueError("Anuncio incorrecto de lista u opción")


def relevant(text):
    return text.startswith((EDITOR, "Select ", "change view.", "Ir a la línea")) or " of " in text


def analyze(root, binary):
    def read(name):
        return (root / name).read_text("utf8")

    wayland(read("reader.log"), read("qt.log"))
    states = {name: json.loads(read(name + ".json")) for name in STATES}
    messages = [s for s in re.findall(r"SPEECH OUTPUT: '([^']*)'", read("orca.log")) if relevant(s)]
    validate(states, messages)
    audio = [complete(text, block, pcm) for text, block, pcm in
             utterances(read("log/speech-dispatcher.log"), (root / "voice.raw").read_bytes())
             if relevant(text)]
    if [item["message"] for item in audio] != messages:
        raise ValueError("Diferencia entre Orca y el sintetizador")
    return dict(sha256=sha256(binary.read_bytes()).hexdigest(), states=states, audio=audio)


if __name__ == "__main__":
    if sys.argv[1] == "report":
        output = analyze(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        output = inspect(int(sys.argv[2]), sys.argv[1] == "press")
    print(json.dumps(output, ensure_ascii=False, indent=2))
