"""Controlar la memoria de las dos interfaces antes y después de igualar el marco."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep

from process_metrics import document
from private_memory import bounded

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_install import digest
from native_input import Mac, X11, wait
from save_trial import editor, send
from smoke_install import environment

SIZE = (960, 640)
ORDER = ("egui", "qt", "qt", "egui", "qt", "egui", "egui", "qt")


class Cocoa(Mac):
    def size(self, pid):
        result = self.script(f"get size of window 1 of (first process whose unix id is {pid})")
        result.check_returncode()
        width, height = map(int, result.stdout.split(","))
        return width, height

    def resize(self, pid):
        command = (f"set size of window 1 of (first process whose unix id is {pid}) "
                   f"to {{{SIZE[0]}, {SIZE[1]}}}")
        try:
            self.script(command).check_returncode()
        except subprocess.CalledProcessError as error:
            # System Events puede fallar después de aplicar el cambio. No repetir a ciegas.
            if any(code in (error.stderr or "") for code in ("(-1743)", "(-25211)")):
                raise
            sleep(0.5)
            if not self.focused(pid):
                raise RuntimeError("Se perdió el foco al ajustar el marco") from error
            if self.size(pid) != SIZE:
                self.script(command).check_returncode()


class Xcb(X11):
    def size(self, pid):
        raw = subprocess.check_output(["xdotool", "getwindowfocus", "getwindowgeometry", "--shell"], text=True)
        fields = dict(line.split("=", 1) for line in raw.splitlines())
        return int(fields["WIDTH"]), int(fields["HEIGHT"])

    def resize(self, pid):
        subprocess.run(["xdotool", "getwindowfocus", "windowsize", "%1", *map(str, SIZE)], check=True)


def sample(driver, app, process, *, compact):
    if app.poll() is not None or not driver.focused(app.pid):
        raise RuntimeError("Se perdió la ventana al medir la memoria")
    if compact:
        driver.resize(app.pid)
        wait(lambda: driver.size(app.pid) == SIZE, "No se pudo igualar el tamaño", 8)
    sleep(1)
    size = driver.size(app.pid)
    readings = []
    descendants = 0
    for _ in range(10):
        children = process.children(recursive=True)
        descendants = max(descendants, len(children))
        readings.append(sum(item.memory_info().rss for item in (process, *children)) // 1024)
        sleep(0.1)
    if (app.poll() is not None or not driver.focused(app.pid) or driver.size(app.pid) != size
            or compact and size != SIZE):
        raise RuntimeError("La ventana cambió durante la medición")
    return dict(size=list(size), rss_kib=readings, children=descendants)


def private_sample(driver, app, process):
    """Medir USS después del RSS para no alterar las dos series anteriores."""
    children = process.children(recursive=True)
    result = bounded((process, *children))
    if app.poll() is not None or not driver.focused(app.pid) or driver.size(app.pid) != SIZE:
        raise RuntimeError("Cambió la ventana durante la lectura de USS")
    if children != process.children(recursive=True):
        raise RuntimeError("Cambió el árbol durante la lectura de USS")
    return result


def frames(driver, app, process, system):
    normal = sample(driver, app, process, compact=False)
    compact = sample(driver, app, process, compact=True)
    # En Cocoa repetir el protocolo RSS ya verificado con los paquetes.
    if system == "Linux":
        compact["uss_kib"] = private_sample(driver, app, process)
    return normal, compact


def screen(system):
    if system == "Darwin" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted":
        driver, qpa = Cocoa(), "cocoa"
    elif (system == "Linux" and os.environ.get("VRS_PRIVATE_XVFB") == "1"
          and os.environ.get("XAUTHORITY")):
        driver, qpa = Xcb(), "xcb"
    else:
        raise RuntimeError("Se requiere un escritorio de prueba desechable")
    return driver, qpa


def profile(home, system, qpa):
    home.mkdir()
    env = environment(home, system, qpa)
    env.pop("VRS_INSTALL_REPORT")
    if system == "Linux":
        env.update(LIBGL_ALWAYS_SOFTWARE="true", LP_NUM_THREADS="2", WINIT_UNIX_BACKEND="x11")
    return env


def run(work, system, egui, qt):
    import psutil

    driver, qpa = screen(system)
    binaries = dict(egui=egui, qt=qt)
    data = document(128, 100)
    rows = []
    for n, name in enumerate(ORDER):
        if system == "Darwin":
            print(f"Inicio de memoria {n + 1}/{len(ORDER)} · {name}", flush=True)
        home = work / f"memory-{n}"
        env = profile(home, system, qpa)
        path = home / "a.txt"
        path.write_bytes(data)
        with editor([binaries[name], path], home, env, None) as app:
            process = psutil.Process(app.pid)
            driver.focus(app.pid)
            wait(lambda: driver.focused(app.pid) and path.name in driver.title(app.pid),
                 "No se abrió el documento", 30)
            normal, compact = frames(driver, app, process, system)
            send(driver, app, system, "ctrl+shift+w")
            wait(lambda: app.poll() is not None, "No se cerró el editor", 20)
            if app.returncode or path.read_bytes() != data:
                raise RuntimeError("Cambió el archivo o falló el cierre")
        rows.append(dict(editor=name, normal=normal, compact=compact))
    return dict(qpa=qpa, document=hashlib.sha256(data).hexdigest(), rows=rows,
                binaries={name: digest(binary) for name, binary in binaries.items()})


def cli(trial, description):
    parser = argparse.ArgumentParser(description=description)
    for item in ("egui", "qt", "output"):
        parser.add_argument(item, type=Path)
    args = parser.parse_args()
    if not os.environ.get("VRS_PRIVATE_XVFB"):
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96 -noreset",
                        "dbus-run-session", "--", sys.executable, *sys.argv], check=True,
                       env=dict(os.environ, VRS_PRIVATE_XVFB="1"))
    else:
        with TemporaryDirectory() as tmp:
            data = trial(Path(tmp), "Linux", args.egui.resolve(strict=True), args.qt.resolve(strict=True))
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    cli(run, __doc__)
