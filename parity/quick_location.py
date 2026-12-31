"""P04 y P05. Comprobar la posición al aceptar un resultado de Ctrl+P."""

import json
from time import sleep

from fixture import files
from x11 import X11, xd


CASES = [
    ("alpha.txt:2", "alpha.txt", "segunda", "Return"),
    ("bravo.txt:3:4", "bravo.txt", "meta", "Return"),
    ("src/uni:2:4", "unicode.txt", "fin", "Return"),
    ("alpha.txt:3,3", "alpha.txt", "tres", "Return"),
    ("bravo.txt:999", "bravo.txt", "ultima\n", "Return"),
    ("alpha.txt:1:3", "alpha.txt", "inicio", "ctrl+Return"),
]


def setup(root):
    (root / "src").mkdir(exist_ok=True)
    (root / "alpha.txt").write_bytes(b"XXinicio\r\nsegunda\r\nXXtres")
    (root / "bravo.txt").write_bytes(b"uno\ndos\nXXXmeta\nultima")
    (root / "src/unicode.txt").write_bytes("uno\n🌍Afin\ndos".encode())
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def validate(states):
    for (query, name, text, key), state in zip(CASES, states, strict=True):
        if (state["query"] != query or state["key"] != key or not state["focus"]
                or not state["title"].startswith(name + " ") or state["clipboard"] != text):
            raise ValueError(f"Se esperaba {name} con {text!r} al buscar {query}. Se obtuvo {state}")


def exercise(code, window, pid, out):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    result = []
    for index, (query, _, _, key) in enumerate(CASES):
        screen.seed(query.encode())
        sleep(0.2)
        xd("key", "ctrl+p")
        sleep(0.5)
        xd("key", "ctrl+v")
        sleep(2.5 if code else 0.95)
        screen.capture(out / f"filter-{index}.png")
        xd("key", key)
        sleep(1.1)
        xd("key", "Escape")
        sleep(0.3)
        screen.capture(out / f"opened-{index}.png")
        xd("key", "--delay", 100, "shift+End", "ctrl+c")
        sleep(0.4)
        result.append(dict(query=query, key=key, title=screen.title(),
                           focus=screen.focused(), clipboard=screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
    print([r["clipboard"] for r in result])
