"""Recorrer edición, pestañas, portapapeles y recuperación con entrada del sistema, sin intervención."""

import argparse
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time

import windows_desktop

from native_cases import recovery_cases
from native_input import DRIVERS, shortcut, wait
from native_recovery import _guided, backend

PAUSE = 0.35
# Zona aproximada del texto respecto a la ventana, en puntos. Solo inicia la búsqueda.
LEFT, TOP, ROW, ADVANCE = 123, 101, 19, 8.4
GESTURE = re.compile(r"Fila (\d) · (doble|triple) clic en (\S+)(?: y arrastra hasta el centro de (\S+))?")


class Pointer:
    """Localizar palabras por lo que copia un doble clic, sin suponer la fuente del sistema."""

    def __init__(self, driver, system, pid, path):
        self.driver, self.system, self.path, self.pid = driver, system, path, pid
        self.x, self.y, self.scale = driver.origin(pid)

    def require_focus(self):
        if not self.driver.focused(self.pid):
            raise RuntimeError("El editor perdió el primer plano durante el gesto")

    def move(self, x, row):
        self.require_focus()
        self.driver.move(round(self.x + x * self.scale), round(self.y + (TOP + ROW * (row - 1)) * self.scale))

    def click(self, count, release=True):
        self.intervals = []
        for i in range(1, count + 1):
            self.require_focus()
            now = time.monotonic()
            if i > 1:
                self.intervals.append(round((now - previous) * 1000))
            previous = now
            self.driver.button(True, i)
            time.sleep(0.03)
            if release or i < count:
                self.driver.button(False, i)
                time.sleep(0.03)

    def copied(self):
        self.require_focus()
        if self.system == "Darwin":
            subprocess.run(["pbcopy"], input=b"VRS", check=True, timeout=5)
            self.require_focus()
        self.driver.press(*shortcut(self.system, "ctrl+c"))
        time.sleep(0.25)
        self.require_focus()
        return self.driver.clipboard()

    def locate_row(self, row):
        """La misma palabra puede aparecer en varias filas del caso de ratón."""
        expected = self.path.read_bytes().decode().split("\r\n")[row - 1]
        keys = ("cmd+Left", "cmd+shift+Right") if self.system == "Darwin" else ("Home", "shift+End")
        origin = self.y
        for shift in (0, -7, 7, -14, 14):
            self.y = origin + shift * self.scale
            self.move(LEFT + 80, row)
            self.click(1)
            for key in keys:
                self.require_focus()
                self.driver.press(*shortcut(self.system, key))
                time.sleep(0.15)
            copied = self.copied()
            time.sleep(0.6)
            if copied == expected:
                return
        raise RuntimeError(f"No se pudo identificar la fila {row} antes del gesto")

    def center(self, row, word):
        """Partir de la columna esperada y alejarse hasta que se copie la palabra."""
        line = self.path.read_bytes().decode().split("\r\n")[row - 1]
        column = line.index(word) + len(word) / 2
        expected = LEFT + ADVANCE * column
        for step in range(24):
            x = expected + (step + 1) // 2 * (5 if step % 2 else -5)
            self.move(x, row)
            self.click(2)
            time.sleep(0.1)
            copied = self.copied()
            # Un tercer clic cercano seleccionaría la línea completa.
            time.sleep(0.6)
            if copied == word:
                return x
        raise RuntimeError(f"No se encontró {word} en la fila {row}")

    def perform(self, text):
        match = GESTURE.fullmatch(text)
        if not match:
            raise ValueError(f"Gesto desconocido · {text}")
        row, count, word, target = int(match[1]), 2 if match[2] == "doble" else 3, match[3], match[4]
        self.locate_row(row)
        start = self.center(row, word)
        if count == 2 and not target:
            # El último doble clic de center ya seleccionó exactamente la palabra.
            # Comprobar que sigue seleccionada sin iniciar otro gesto.
            self.confirm(row, word)
            return
        end = self.center(row, target) if target else None
        self.move(start, row)
        self.click(count, release=target is None)
        if count == 3 and not target:
            self.confirm_line(row)
        if target:
            try:
                for i in range(1, 11):
                    self.move(start + (end - start) * i / 10, row)
                    time.sleep(0.03)
            finally:
                # Soltar el botón aunque otra ventana interrumpa el arrastre.
                self.driver.button(False, count)
            line = self.path.read_bytes().decode().split("\r\n")[row - 1]
            first, last = sorted((word, target), key=line.index)
            self.confirm(row, line[line.index(first):line.index(last) + len(last)])

    def confirm_line(self, row):
        # Con el cursor vacío Ctrl+C también copia la fila. Contraer la
        # selección por el CRLF y restaurarla distingue los dos casos.
        line = self.path.read_bytes().decode().split("\r\n")[row - 1]
        for key, expected in (("shift+Left", line), ("shift+Right", line + "\n")):
            self.require_focus()
            self.driver.press(*shortcut(self.system, key))
            self.confirm(row, expected)

    def confirm(self, row, expected):
        time.sleep(0.1)
        if self.copied().replace("\r\n", "\n") != expected:
            raise RuntimeError(f"Selección incorrecta antes de editar la fila {row} · "
                               f"intervalos de clic en ms {self.intervals}")


def operator(driver, system, pause=PAUSE, graphics=None, input_desktop=None):
    """Abrir la ventana real, comprobar su foco antes de cada tecla y esperar su cierre."""
    def operate(command, home, env, keys):
        if graphics and command[0].name == "vrs-desktop.exe":
            # Solo para máquinas sin GPU. No forma parte del paquete verificado.
            shutil.copyfile(graphics, command[0].parent / "opengl32.dll")
        trace = []
        process = (windows_desktop.launch(command, home, env, input_desktop) if input_desktop
                   else subprocess.Popen(command, cwd=home, env=env))
        with process as app:
            try:
                driver.focus(app.pid)
                time.sleep(1)
                for key in ("ctrl+Home", *keys, "ctrl+s", "ctrl+shift+w"):
                    if app.poll() is not None:
                        raise RuntimeError(f"El editor se cerró antes de {key}")
                    if not driver.focused(app.pid):
                        raise RuntimeError(f"El editor perdió el primer plano antes de {key} · {driver.front()}")
                    if key.startswith("Fila "):
                        Pointer(driver, system, app.pid, command[1]).perform(key)
                    else:
                        driver.press(*shortcut(system, key))
                    time.sleep(pause)
                    if app.poll() is None:
                        trace.append(f"{key} → {driver.title(app.pid)}")
                wait(lambda: app.poll() is not None, "El editor no se cerró", 15)
            except TimeoutError as error:
                trace.append(f"al vencer el plazo → {driver.title(app.pid)}")
                front = driver.front()
                app.kill()
                raise TimeoutError(f"{error} · En primer plano {front}") from error
            except BaseException:
                if app.poll() is None:
                    app.kill()
                raise
            finally:
                print(home.name, " | ".join(trace), flush=True)
            if app.returncode:
                raise subprocess.CalledProcessError(app.returncode, app.args)
    return operate


def session_cases():
    # El conflicto necesita respuestas de una persona.
    return recovery_cases(True, clipboard=True, full_input=True)


def run(prefix, desktop, output, system, qpa, only=None, graphics=None, *, windows_arm=False, input_desktop=None):
    """Ejecutar cada caso por separado para conservar los demás resultados si uno falla."""
    output.mkdir(parents=True, exist_ok=False)
    driver = DRIVERS[system]()
    results = {}
    for name, case in session_cases().items():
        if only and name not in only:
            continue
        try:
            report = _guided(prefix, output / name, system, qpa, {name: case}, desktop, False,
                             operator(driver, system, graphics=graphics, input_desktop=input_desktop),
                             windows_arm=windows_arm)
            results[name] = dict(passed=True, steps=report[name], runtime=report["diagnostic"]["runtime"],
                                 binaries=report["binaries"])
        except (OSError, RuntimeError, TimeoutError, ValueError, subprocess.SubprocessError) as error:
            results[name] = dict(passed=False, error=f"{type(error).__name__} · {str(error)[:300]}")
        print(name, "correcto" if results[name]["passed"] else results[name]["error"], flush=True)
    return dict(mode="automated", input="system", system=system, host=platform.machine(), qpa=qpa, software_graphics=graphics is not None, cases=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path, help="Instalación de Qt")
    parser.add_argument("desktop", type=Path, help="Ejecutable de recuperación de egui")
    parser.add_argument("output", type=Path, help="Directorio nuevo")
    parser.add_argument("--linux", choices=("xcb",), help="Depurar en un Xvfb privado")
    parser.add_argument("--only", action="append", choices=tuple(session_cases()))
    parser.add_argument("--graphics", type=Path, help="OpenGL por software para egui en Windows sin GPU")
    args = parser.parse_args()
    system = platform.system()
    report = run(args.prefix.resolve(strict=True), args.desktop.resolve(strict=True), args.output.resolve(),
                 system, backend(system, args.linux), args.only,
                 args.graphics.resolve(strict=True) if args.graphics else None)
    text = json.dumps(report, ensure_ascii=False, sort_keys=True)
    (args.output / "report.json").write_text(text + "\n", "utf8")
    print("INFORME", text)
    if not all(case["passed"] for case in report["cases"].values()):
        raise SystemExit("Hay recorridos sin completar")


if __name__ == "__main__":
    main()
