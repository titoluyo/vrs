"""P05 con entrada del sistema en una copia privada del proyecto sintético."""

from hashlib import sha256
import json
import subprocess
from time import sleep

from fixture import digest, files
from scenarios import groups

from trial_session import linux_cli, session
from native_input import wait
from save_trial import editor, send, wait_title


class PositionError(ValueError):
    """Solo contiene identificadores de pasos y texto sintético esperado."""


class Groups:
    def __init__(self, driver, system, app, root, *, views=False):
        self.driver, self.system, self.app, self.root = driver, system, app, root
        self.phase = "enfocar la ventana"
        self.steps = []
        self.views = [] if views else None
        self.original = files(root)
        self.final = dict(self.original)
        self.final["a.txt"] = sha256(b"y" + (root / "a.txt").read_bytes()).hexdigest()

    def key(self, *keys):
        for key in keys:
            self.phase = f"tecla {key}"
            send(self.driver, self.app, self.system, key)
            sleep(0.35)
            if key == "y":
                self.phase = "cambio antes de cerrar el primer grupo"
                wait_title(self.driver, self.app, "a.txt", True)

    def snap(self, step):
        self.phase = f"{step} · indicador de cambios"
        dirty = step in ("edited", "closed")
        wait_title(self.driver, self.app, "a.txt", dirty)
        self.phase = f"{step} · archivos"
        expected = self.final if step == "save" else self.original
        wait(lambda: files(self.root) == expected, f"El proyecto difiere en {step}", 5)
        line = "150" if step == "jump" else "001"
        prefix = {"edited": "z", "closed": "y", "save": "y"}.get(step, "")
        self.position(line, prefix)
        if self.views is not None and step in ("jump", "edited"):
            other, current = (1, 2) if step == "jump" else (2, 1)
            other_line = "001" if other == 1 else "150"
            self.key(f"ctrl+{other}")
            wait_title(self.driver, self.app, "a.txt", dirty)
            self.position(other_line)
            self.key(f"ctrl+{current}")
            wait_title(self.driver, self.app, "a.txt", dirty)
            self.position(line, prefix)
            self.views.append(dict(step=step, other=other, line=int(other_line), column=1, restored=current))
        self.steps.append(dict(step=step, dirty=dirty, file=expected["a.txt"],
                               line=int(line), column=1 + len(prefix)))

    def position(self, line, prefix=""):
        if prefix:
            self.selection("Left", prefix)
        self.selection("Right", line[0])
        self.selection("Right", line)

    def selection(self, direction, expected):
        self.key(*([f"shift+{direction}"] * len(expected)), "ctrl+c")
        if not self.driver.focused(self.app.pid) or self.driver.clipboard() != expected:
            raise PositionError(f"Selección inesperada en el paso {len(self.steps) + 1} ({direction}, {expected})")
        self.key("Left" if direction == "Right" else "Right")


def run(base, binary, system, desktop=None, *, wayland=False, code=False, container=False, views=False):
    return session(exercise, base, binary, system, desktop, wayland=wayland,
                   code=code, container=container, views=views)


def exercise(root, command, system, driver, env, desktop, code, views):
    with editor([*command, root / "a.txt"], root.parent / "home", env, desktop) as app:
        ui = Groups(driver, system, app, root, views=views)
        try:
            driver.focus(app.pid)
            ui.phase = "apertura de a.txt"
            wait_title(driver, app, "a.txt", False)
            sleep(5 if code else 1)
            ui.key("ctrl+Home")
            ui.snap("A")
            groups(ui)
            ui.key("ctrl+q" if code else "ctrl+shift+w")
            ui.phase = "salida después de guardar"
            wait(lambda: app.poll() is not None, "El editor no se cerró tras guardar")
        except (TimeoutError, subprocess.TimeoutExpired) as error:
            raise PositionError(f"Espera agotada · {ui.phase} · {len(ui.steps)}/7 pasos completos") from error
        if app.returncode or files(root) != ui.final:
            raise ValueError("Cierre anómalo o contenido alterado al salir")
    data = dict(binary=digest(command[0]), qpa=env["QT_QPA_PLATFORM"], steps=ui.steps)
    if views:
        data["views"] = ui.views
    return data


def compare(work, system, arch, qt, egui, desktop, index):
    failures = []
    for name, binary in (("qt", qt), ("egui", egui)):
        try:
            data = run(work / ("groups-" + name), binary, system, desktop)
        except Exception as error:
            detail = str(error) if type(error) is PositionError else type(error).__name__
            print(f"::error::P05 {name} · {detail}", flush=True)
            failures.append(name)
            continue
        data.update(editor=name, arch=arch, index=index, isolated_desktop=desktop is not None)
        print("::notice::VRS groups " + json.dumps(data, separators=(",", ":")), flush=True)
    if failures:
        raise RuntimeError("P05 incompleto en " + ", ".join(failures))


if __name__ == "__main__":
    linux_cli(run, __doc__, groups=True)
