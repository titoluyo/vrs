"""Selección y borrado por palabra en un documento desechable."""

import json
from pathlib import Path
from time import monotonic, sleep

from fixture import files
from record_shortcut import open_alpha
from x11 import xd

TEXT = "uno  café.foo_bar + e\u0301\r\n  fin"


def setup(root):
    (root / "alpha.txt").write_bytes(TEXT.encode())
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def validate(states):
    path = Path(__file__).parent / "phase76g/words/reference.json"
    reference = json.loads(path.read_text("utf8"))
    for n, (state, expected) in enumerate(zip(states, reference, strict=True), 1):
        if state != expected:
            raise ValueError(f"Paso {n}, se esperaba {expected} y se obtuvo {state}")


def exercise(code, window, pid, out):
    del pid
    screen = open_alpha(code, window)
    path = out / "project" / "alpha.txt"
    states = []

    def record(key, value):
        # Electron puede quitar el indicador de cambios después de escribir en disco.
        deadline = monotonic() + 3
        while not screen.title().startswith("alpha.txt ") and monotonic() < deadline:
            sleep(0.1)
        states.append(dict(key=key, value=value, focus=screen.focused(),
                           alpha=screen.title().startswith("alpha.txt ")))

    xd("key", "Escape")
    sleep(0.35)
    for start, key in (("Home", "Right"), ("End", "Left")):
        xd("key", "ctrl+" + start)
        for _ in range(8):
            screen.seed(b"pendiente")
            sleep(0.16)
            xd("key", "--delay", 130, "ctrl+shift+" + key, "ctrl+c")
            sleep(0.36)
            record(key, screen.clipboard())

    for start, key in (("Home", "Delete"), ("End", "BackSpace")):
        xd("key", "ctrl+" + start)
        for _ in range(7):
            xd("key", "--delay", 150, "ctrl+" + key, "ctrl+s")
            sleep(0.55)
            record(key, path.read_bytes().decode())
        xd("key", "--delay", 150, *["ctrl+z"] * 7, "ctrl+s")
        sleep(0.6)
        record("Undo", path.read_bytes().decode())

    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Deshacer no recuperó los archivos de partida")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")
