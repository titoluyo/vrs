"""P04 y P06. Consultar el atajo de un comando sin ejecutarlo."""

import json
from time import monotonic, sleep

from fixture import files
from x11 import X11, xd


CASES = (
    ("Toggle Primary Side Bar Visibility", "workbench.action.toggleSidebarVisibility", "ctrl+b"),
    ("View: Toggle Maximized Panel", "workbench.action.toggleMaximizedPanel", ""),
)

INSERT_LINES = (
    ("Insert Line Above", "editor.action.insertLineBefore", "ctrl+shift+enter"),
    ("Insert Line Below", "editor.action.insertLineAfter", "ctrl+enter"),
)

STATIONARY = (
    ("Toggle Primary Side Bar Visibility", "workbench.action.focusSideBar", "ctrl+0"),
)


def setup(root):
    (root / "alpha.txt").write_text("inicio", "utf8")
    (root.parent / "initial.json").write_text(json.dumps(files(root)), "utf8")


def matches_binding(value, command, key):
    try:
        data = json.loads(value)
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and data.get("command") == command and data.get("key") == key


def copy_binding(screen, command, key):
    # El filtro puede seguir mostrando la lista completa al abrir la tabla.
    # Conservar también el último valor incorrecto para diagnosticar el fallo.
    for _ in range(5):
        xd("key", "--delay", 110, "ctrl+c")
        sleep(0.4)
        state = dict(title=screen.title(), focus=screen.focused(), clipboard=screen.clipboard())
        if not state["focus"] or matches_binding(state["clipboard"], command, key):
            break
    return state


def validate(states, *, cases=CASES):
    if len(states) != 2 * len(cases):
        raise ValueError("Recorrido de la paleta incompleto")
    for i, (_, command, key) in enumerate(cases):
        binding, back = states[2*i:2*i+2]
        for state in (binding, back):
            if not state["focus"] or not state["title"].startswith("alpha.txt "):
                raise ValueError(f"Cambió el archivo o el foco al consultar {command}")
        if not matches_binding(binding["clipboard"], command, key):
            raise ValueError(f"No se copió la asignación de {command}")
        if back["clipboard"] != "inicio":
            raise ValueError(f"No se recuperó la edición al cerrar {command}")


def wait_for_editor(screen):
    deadline = monotonic() + 8
    while screen.focused() and monotonic() < deadline:
        if screen.title().startswith("alpha.txt "):
            return
        sleep(0.1)
    raise ValueError("No se abrió alpha.txt con foco antes de consultar la paleta")


def exercise(code, window, pid, out, *, stationary=False, cases=CASES):
    del pid
    if code:
        sleep(3)
    screen = X11(window) if isinstance(window, str) else window
    screen.seed(b"alpha.txt")
    sleep(0.2)
    xd("key", "ctrl+p")
    sleep(0.6)
    xd("key", "ctrl+v")
    sleep(2 if code else 1)
    xd("key", "Return")
    sleep(1)
    result = []
    for index, (command, identifier, key) in enumerate(cases):
        wait_for_editor(screen)
        screen.seed(command.encode())
        sleep(0.2)
        if stationary:
            # Centro del engranaje de la quinta fila, antes de mostrar la paleta.
            xd("mousemove", 921, 146)
        xd("key", "F1")
        sleep(0.6)
        xd("key", "ctrl+v")
        sleep(1.5)
        if not stationary:
            xd("mousemove", 921, 59)
        sleep(0.15)
        screen.capture(out / f"palette-{index}.png")
        xd("click", 1)
        xd("mousemove", 1100, 600)
        sleep(3 if stationary and code else 1.4)
        result.append(copy_binding(screen, identifier, key))
        screen.capture(out / f"keyboard-{index}.png")
        xd("key", "ctrl+w")
        sleep(0.8)
        screen.capture(out / f"back-{index}.png")
        xd("key", "--delay", 110, "ctrl+a", "ctrl+c")
        sleep(0.4)
        result.append(dict(title=screen.title(), focus=screen.focused(), clipboard=screen.clipboard()))
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("Se modificaron los archivos")
    (out / "states.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
