"""P06 en Xvfb y Sway anidado. Cortar y pegar líneas, selecciones y texto de otro proceso."""

import json
from time import sleep

from x11 import xd

ORIGINAL = "aé🌍\r\n0123\r\nfin"


def exercise(screen, out):
    states = {}

    def keys(*seq):
        xd("key", "--delay", 85, *seq)
        sleep(0.4)

    def external(text):
        screen.seed(text.encode())
        sleep(0.3)

    def step(name, *seq):
        keys(*seq, "ctrl+s")
        if not screen.focused() or not screen.title().startswith("a.txt"):
            raise ValueError(f"Foco o documento inesperado en {name}")
        text = (out / "project/a.txt").read_bytes().decode()
        states[name] = dict(text=text, clipboard=screen.clipboard())

    keys("ctrl+Home", "ctrl+c")
    step("paste", "Down", "Right", "Right", "ctrl+v")
    step("cursor", "x")
    step("undo", "ctrl+z", "ctrl+z")
    step("after_undo", "x")
    step("restore", "ctrl+z")
    step("replace", "ctrl+Home", "Down", "Right", "shift+Right", "ctrl+v")
    step("back", "ctrl+z")
    keys("ctrl+Home", "ctrl+c")
    external("aé🌍\r\n")
    step("external_same", "Down", "Right", "Right", "ctrl+v")
    step("undo_same", "ctrl+z")
    external("otro\n")
    step("external_diff", "ctrl+Home", "Down", "Right", "Right", "ctrl+v")
    step("undo_diff", "ctrl+z")
    external("aé🌍\r\n")
    step("external_after_diff", "ctrl+Home", "Down", "Right", "Right", "ctrl+v")
    step("undo_external", "ctrl+z")
    step("selected_whole", "ctrl+Home", "shift+Down", "ctrl+c", "ctrl+Home",
         "Down", "Right", "Right", "ctrl+v")
    step("undo_selection", "ctrl+z")
    step("cut", "ctrl+Home", "Down", "Right", "Right", "ctrl+x")
    step("cut_cursor", "x")
    step("cut_undo", "ctrl+z", "ctrl+z")
    step("cut_undo_cursor", "x")
    step("restore_middle", "ctrl+z")
    step("cut_end", "ctrl+End", "Left", "ctrl+x")
    step("last_cursor", "x")
    step("back_end", "ctrl+z", "ctrl+z")
    step("last_undo_cursor", "x")
    step("restore_end", "ctrl+z")
    step("paste_final", "ctrl+End", "ctrl+c", "ctrl+Home", "Right", "ctrl+v")
    step("back_paste", "ctrl+z")
    (out / "states.json").write_text(json.dumps(states, ensure_ascii=False, indent=2) + "\n", "utf8")
    if states["back_paste"]["text"] != ORIGINAL:
        raise ValueError("No se restauraron los bytes originales")
