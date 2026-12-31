"""P06. Seleccionar filas completas desde el margen del editor."""

import json
from time import sleep

from PIL import Image

from fixture import files
from mouse_words import TEXT, setup
from record_shortcut import open_alpha
from x11 import xd


def highlights(path):
    # Ctrl+C sin selección también copia la fila. Comprobar el fondo de
    # cada renglón por separado, dejando fuera el cursor y los bordes.
    with Image.open(path) as image:
        screen = image.convert("RGB")
        return [row for row, y in enumerate((92, 111, 130), 1)
                if any(rgb == (38, 79, 120) for _, rgb in screen.crop((120, y, 370, y + 15)).getcolors(3750))]


def exercise(code, window, pid, out):
    del pid
    screen = open_alpha(code, window)
    xd("key", "--delay", 200, "Escape", "ctrl+b")
    sleep(1.5 if code else 0.5)
    states = []

    def record(name):
        screen.seed(b"BASE")
        sleep(0.6)
        path = out / f"{name}.png"
        screen.capture(path)
        xd("key", "ctrl+c")
        sleep(0.45)
        states.append(dict(name=name, focus=screen.focused(), clipboard=screen.clipboard(),
                           highlighted=highlights(path)))

    def drag(start, end):
        xd("mousemove", 92, start, "mousedown", 1)
        try:
            sleep(0.1)
            xd("mousemove", 176, end)
            sleep(0.1)
        finally:
            xd("mouseup", 1)

    def shift_click(y):
        xd("keydown", "Shift_L")
        try:
            xd("mousemove", 92, y, "click", 1)
        finally:
            xd("keyup", "Shift_L")

    xd("mousemove", 92, 98, "click", 1)
    record("single")
    drag(98, 136)
    record("down")
    drag(136, 98)
    record("up")
    xd("mousemove", 92, 98, "click", "--repeat", 2, "--delay", 90, 1)
    record("double")
    xd("mousemove", 92, 117, "click", 1)
    shift_click(136)
    record("extend")
    shift_click(98)
    record("reverse")
    shift_click(136)
    record("again")
    xd("mousemove", 150, 117, "click", 1)
    shift_click(136)
    record("from-text")
    shift_click(98)
    record("up-from-text")
    xd("mousemove", 150, 117, "click", 1)
    shift_click(117)
    record("same-row")
    xd("mousemove", 92, 136, "click", 1)
    shift_click(98)
    record("up-from-line")
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2, ensure_ascii=False) + "\n", "utf8")


def validate(states):
    first, second, third = TEXT.splitlines(keepends=True)
    expected = [
        ("single", first, [1]),
        ("down", TEXT, [1, 2, 3]),
        ("up", TEXT, [1, 2, 3]),
        ("double", first, [1]),
        ("extend", second + third, [2, 3]),
        ("reverse", first + second, [1, 2]),
        ("again", second + third, [2, 3]),
        ("from-text", second.removeprefix("dos") + third, [2, 3]),
        ("up-from-text", first + "dos", [1, 2]),
        ("same-row", second, []),
        ("up-from-line", TEXT, [1, 2, 3]),
    ]
    for state, (name, text, rows) in zip(states, expected, strict=True):
        if state != dict(name=name, focus=True, clipboard=text, highlighted=rows):
            raise ValueError(f"Selección inesperada en {name} · {state}")
