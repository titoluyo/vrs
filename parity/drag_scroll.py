"""P06. Seguir seleccionando con el puntero inmóvil fuera de la vista."""

import json
from time import sleep

from fixture import files


TEXT = "abcdef0123456789" * 24 + "\r\n" + "".join(
    f"{n:03} café é 東京 🌍\r\n" for n in range(1, 201)
)
EDGES = {"down": (124, 792), "right": (1040, 98)}


def setup(root):
    (root / "alpha.txt").write_bytes(TEXT.encode())
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def exercise(code, window, pid, out):
    from record_shortcut import open_alpha
    from x11 import xd

    del pid
    screen = open_alpha(code, window)
    xd("key", "--delay", 200, "Escape", "ctrl+b")
    sleep(0.5)
    states = []
    for name, (x, y) in EDGES.items():
        for delay in (0.15, 1.6):
            xd("key", "ctrl+Home")
            sleep(0.4)
            screen.seed()
            xd("mousemove", 124, 98, "mousedown", 1)
            try:
                sleep(0.1)
                xd("mousemove", x, y)
                sleep(delay)
            finally:
                xd("mouseup", 1)
            sleep(0.35)
            screen.capture(out / f"{name}-{delay}.png")
            xd("key", "ctrl+c")
            sleep(0.4)
            selected = screen.clipboard()
            states.append(dict(edge=name, seconds=delay, focus=screen.focused(),
                               prefix=TEXT.startswith(selected), length=len(selected),
                               breaks=selected.count("\r\n")))
            print(states[-1])
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(states, indent=2) + "\n", "utf8")


def validate(states):
    expected = [(edge, delay) for edge in EDGES for delay in (0.15, 1.6)]
    if [(s["edge"], s["seconds"]) for s in states] != expected:
        raise ValueError("Faltan gestos o están desordenados")
    for state in states:
        length = state["length"]
        if (not state["focus"] or not state["prefix"] or not 0 < length <= len(TEXT)
                or state["breaks"] != TEXT[:length].count("\r\n")):
            raise ValueError("Se perdió el foco o el origen de la selección")
    down, held, right, end = states
    if down["breaks"] < 2 or held["breaks"] <= down["breaks"]:
        raise ValueError("El arrastre vertical no avanzó")
    if right["length"] > end["length"] or end["length"] != TEXT.index("\r"):
        raise ValueError("El arrastre horizontal no llegó al final de la fila")


if __name__ == "__main__":
    # Preparar el mismo texto en un escritorio sin las dependencias de X11.
    from tempfile import NamedTemporaryFile

    with NamedTemporaryFile(prefix="vrs-drag-", suffix=".txt", delete=False) as sample:
        sample.write(TEXT.encode())
    print(sample.name)
