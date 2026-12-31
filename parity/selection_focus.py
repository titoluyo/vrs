"""P06. Conservar una selección multilínea mientras el foco pasa a otras vistas."""

import json
from time import sleep

from PIL import Image

from fixture import files
from record_shortcut import open_alpha
from selected_spaces import TEXT
from x11 import xd

STEPS = (
    ("select", "ctrl+a"),
    ("extensions", "ctrl+shift+x"),
    ("return", "ctrl+1"),
    ("explorer", "ctrl+shift+e"),
    ("back", "ctrl+1"),
)
SIDE = {"extensions", "explorer"}


def exercise(code, window, pid, out):
    del pid
    screen = open_alpha(code, window)
    xd("key", "--delay", 180, "Escape", "ctrl+Home")
    states = []
    for step, keys in STEPS:
        screen.seed(b"BASE")
        sleep(0.2)
        xd("key", keys)
        sleep(0.9)
        screen.capture(out / f"{step}.png")
        if step not in SIDE:
            xd("key", "ctrl+c")
            sleep(0.5)
        states.append(dict(step=step, focus=screen.focused(), clipboard=screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos al cambiar de foco")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")


def validate(states):
    for state, (step, _) in zip(states, STEPS, strict=True):
        expected = "BASE" if step in SIDE else TEXT
        if state != dict(step=step, focus=True, clipboard=expected):
            raise ValueError(f"Foco o selección inesperados en {step} · {state}")


def backgrounds(path):
    # Perfil Linux de 1280 × 800 a 96 ppp. Medir cada fila por separado.
    with Image.open(path) as image:
        pixels = image.convert("RGB")
    colors = []
    for y in range(90, 166, 19):
        row = pixels.crop((423, y, 511, y + 19))
        count, rgb = max(row.getcolors(row.width * row.height))
        if count * 2 <= row.width * row.height:
            raise ValueError(f"Sin fondo predominante en {path.name} a la altura {y}")
        colors.append("#%02x%02x%02x" % rgb)
    return colors


def validate_backgrounds(colors):
    for step, _ in STEPS:
        expected = "#3a3d41" if step in SIDE else "#264f78"
        if colors[step] != [expected] * 4:
            raise ValueError(f"Color de selección inesperado en {step} · {colors[step]}")
