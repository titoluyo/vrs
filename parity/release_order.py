"""P06 en Xvfb o Sway anidado. Encolar la pulsación y las liberaciones antes de atender la ventana."""

import json
import os
import signal
from time import sleep

from fixture import files
from x11 import X11, capture, run_cases, xd

ORDERS = (("x", "shift", "ctrl"), ("ctrl", "shift", "x"), ("shift", "x", "ctrl"))


def queued(pid, order):
    args = ["keydown", "ctrl", "keydown", "shift", "keydown", "x"]
    for key in order:
        args.extend(["keyup", key])
    # Solo se detiene el hijo creado por capture en la pantalla privada.
    os.kill(pid, signal.SIGSTOP)
    try:
        xd(*args)
    finally:
        os.kill(pid, signal.SIGCONT)


def exercise(code, window, pid, out):
    measure(code, X11(window), pid, out)


def measure(code, screen, pid, out):
    if code:
        raise ValueError("Ensayo exclusivo de VRS")
    xd("mousemove", 94, 129, "click", 1)
    sleep(2)
    xd("mousemove", 510, 145, "click", 1)
    sleep(0.3)
    rows = []
    for order in ORDERS + ORDERS[::-1]:
        screen.seed(b"BASE")
        sleep(0.2)
        xd("key", "--delay", 100, "ctrl+Home", "ctrl+shift+Right", "ctrl+c")
        sleep(0.5)
        if screen.clipboard() != "001" or not screen.title().startswith("a.txt") or not screen.focused():
            raise ValueError("No se pudo comprobar la selección inicial")
        screen.seed(b"BASE")
        sleep(0.2)
        queued(pid, order)
        sleep(0.6)
        title, clipboard = screen.title(), screen.clipboard()
        if not screen.focused():
            raise ValueError("El editor perdió el foco")
        xd("key", "ctrl+1")
        sleep(0.3)
        selected = None
        if title.startswith("*"):
            xd("key", "ctrl+z")
            sleep(0.4)
        else:
            screen.seed(b"BASE")
            sleep(0.2)
            xd("key", "ctrl+c")
            sleep(0.5)
            selected = screen.clipboard()
        rows.append(dict(order=order, title=title, clipboard=clipboard, selected=selected))
        if not screen.focused() or not screen.title().startswith("a.txt"):
            raise ValueError("No se recuperó el foco o la versión original")
    if files(out / "project") != json.loads((out / "initial.json").read_bytes()):
        raise ValueError("Se modificaron los archivos originales")
    (out / "order.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", "utf8")


def validate(rows):
    for row, order in zip(rows, ORDERS + ORDERS[::-1], strict=True):
        if (tuple(row["order"]) != order or not row["title"].startswith("a.txt")
                or row["clipboard"] != "BASE" or row["selected"] != "001"):
            raise ValueError(f"El atajo alteró el estado al soltar {order}")


def run(args, *, wayland=False):
    if args.app == "code" or args.case != "P06":
        raise ValueError("Usar vrs o qt y --cases P06")
    if wayland:
        from sway_flow import capture as sway_capture
        sway_capture(args, measure=measure, close=True)
    else:
        capture(args, measure=exercise)
    validate(json.loads((args.output / "order.json").read_bytes()))


if __name__ == "__main__":
    run_cases(__file__, run)
