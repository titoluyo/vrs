"""P05 con entrada del sistema en una copia privada del proyecto sintético."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep

from fixture import digest, files, prepare
from scenarios import groups

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from native_input import DRIVERS, wait
from save_trial import editor, launch_command, send, wait_title
from smoke_install import environment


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
    root = prepare(base)
    home = base / "home"
    home.mkdir()
    if system == "Linux":
        if os.environ.get("VRS_PRIVATE_XVFB") != "1" or not os.environ.get("XAUTHORITY"):
            raise RuntimeError("Falta la pantalla privada de Xvfb")
        from save_linux import linux_session
        from fixture import verify

        if code:
            inventory = verify(binary.parent / "resources/app")
            if inventory != json.loads(Path(__file__).with_name("builtin-linux.json").read_bytes()):
                raise ValueError("Extensiones de referencia distintas")
        with linux_session(base, wayland) as (driver, env):
            command = launch_command(system, "code" if code else "vrs", binary, base, env, container)
            return exercise(root, command, system, driver, env, desktop, code, views)
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise RuntimeError("Usar un runner desechable")
    env = environment(home, system, {"Windows": "windows", "Darwin": "cocoa"}[system])
    env.pop("VRS_INSTALL_REPORT")
    return exercise(root, [binary], system, DRIVERS[system](), env, desktop, False, views)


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--views", action="store_true", help="Intercalar dos cambios de ida y vuelta entre grupos")
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--code", action="store_true")
    parser.add_argument("--container", action="store_true", help="Solo en un contenedor desechable aislado")
    args = parser.parse_args()
    if args.container and not args.code:
        parser.error("--container solo corresponde a la referencia")
    if args.output.exists():
        parser.error("Indicar una salida nueva")
    if not os.environ.get("VRS_PRIVATE_XVFB"):
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96 -noreset",
                        "dbus-run-session", "--", sys.executable, *sys.argv], check=True,
                       env=dict(os.environ, VRS_PRIVATE_XVFB="1"))
    else:
        with TemporaryDirectory() as tmp:
            data = run(Path(tmp) / "case", args.binary.resolve(strict=True), "Linux",
                       wayland=args.wayland, code=args.code, container=args.container, views=args.views)
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
