"""Recorrer edición, pestañas, portapapeles y recuperación con entrada del sistema, sin intervención."""

import argparse
import json
from pathlib import Path
import platform
import subprocess
import time

from native_cases import recovery_cases
from native_input import DRIVERS, shortcut, wait
from native_recovery import _guided, backend

PAUSE = 0.35


def operator(driver, system, pause=PAUSE):
    """Abrir la ventana real, comprobar su foco antes de cada tecla y esperar su cierre."""
    def operate(command, home, env, keys):
        with subprocess.Popen(command, cwd=home, env=env) as app:
            try:
                driver.focus(app.pid)
                time.sleep(1)
                for key in ("ctrl+Home", *keys, "ctrl+s", "ctrl+shift+w"):
                    if app.poll() is not None:
                        raise RuntimeError(f"El editor se cerró antes de {key}")
                    if not driver.focused(app.pid):
                        raise RuntimeError(f"El editor perdió el primer plano antes de {key} · {driver.front()}")
                    driver.press(*shortcut(system, key))
                    time.sleep(pause)
                wait(lambda: app.poll() is not None, "El editor no se cerró", 15)
            except TimeoutError as error:
                front = driver.front()
                app.kill()
                raise TimeoutError(f"{error} · En primer plano {front}") from error
            except BaseException:
                if app.poll() is None:
                    app.kill()
                raise
            if app.returncode:
                raise subprocess.CalledProcessError(app.returncode, app.args)
    return operate


def session_cases():
    # El ratón necesita posiciones de texto y el conflicto preguntas a una persona.
    cases = recovery_cases(True, clipboard=True, full_input=True)
    del cases["mouse"]
    return cases


def run(prefix, desktop, output, system, qpa, only=None):
    """Ejecutar cada caso por separado para conservar los demás resultados si uno falla."""
    output.mkdir(parents=True, exist_ok=False)
    driver = DRIVERS[system]()
    results = {}
    for name, case in session_cases().items():
        if only and name not in only:
            continue
        try:
            report = _guided(prefix, output / name, system, qpa, {name: case}, desktop, False,
                             operator(driver, system))
            results[name] = dict(passed=True, steps=report[name], runtime=report["diagnostic"]["runtime"],
                                 binaries=report["binaries"])
        except (OSError, RuntimeError, TimeoutError, ValueError, subprocess.SubprocessError) as error:
            results[name] = dict(passed=False, error=f"{type(error).__name__} · {str(error)[:300]}")
        print(name, "correcto" if results[name]["passed"] else results[name]["error"], flush=True)
    return dict(mode="automated", input="system", system=system, host=platform.machine(), qpa=qpa, cases=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path, help="Instalación de Qt")
    parser.add_argument("desktop", type=Path, help="Ejecutable de recuperación de egui")
    parser.add_argument("output", type=Path, help="Directorio nuevo")
    parser.add_argument("--linux", choices=("xcb",), help="Depurar en un Xvfb privado")
    parser.add_argument("--only", action="append", choices=tuple(session_cases()))
    args = parser.parse_args()
    system = platform.system()
    report = run(args.prefix.resolve(strict=True), args.desktop.resolve(strict=True), args.output.resolve(),
                 system, backend(system, args.linux), args.only)
    text = json.dumps(report, ensure_ascii=False, sort_keys=True)
    (args.output / "report.json").write_text(text + "\n", "utf8")
    print("INFORME", text)
    if not all(case["passed"] for case in report["cases"].values()):
        raise SystemExit("Hay recorridos sin completar")


if __name__ == "__main__":
    main()
