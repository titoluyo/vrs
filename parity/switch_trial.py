"""P03 por teclado con tres documentos permanentes en un escritorio privado."""

from contextlib import contextmanager
import json
from pathlib import Path
from subprocess import TimeoutExpired
from time import sleep

from fixture import digest, files
from trial_session import linux_cli, session
from native_input import wait
from save_trial import close_reference, editor, send, wait_title


class SwitchTimeout(TimeoutError):
    """Solo se divulgan la fase del ensayo y nombres sintéticos."""


@contextmanager
def checkpoint(step, steps, active=None):
    try:
        yield
    except (TimeoutError, TimeoutExpired) as error:
        detail = ""
        if active is not None:
            try:
                detail = f" · activo {active() or 'sin identificar'}"
            except (OSError, RuntimeError, TimeoutExpired):
                detail = " · no se pudo consultar el documento"
        raise SwitchTimeout(f"Espera agotada · {step} · {len(steps)}/8 pasos completos{detail}") from error


def switch(driver, app, observe, *, cancel, return_row=False):
    def guard():
        if app.poll() is not None or not driver.focused(app.pid):
            raise RuntimeError("Se perdió el foco durante Ctrl+Tab")

    guard()
    try:
        driver.control(True)
        guard()
        driver.under_control("Tab")
        sleep(0.6)
        observe()
        if cancel or return_row:
            guard()
            driver.under_control("Up" if return_row else "Escape")
            sleep(0.35)
    finally:
        driver.control(False)


def ready_reference(driver, app, window):
    """Antes de la primera tecla exigir la ventana que mostró el título inicial."""
    if app.poll() is not None or driver.owner(window) != app.pid:
        raise RuntimeError("La referencia se cerró durante el arranque")
    if driver.user.GetForegroundWindow() != window:
        driver.focus(app.pid)
    if driver.user.GetForegroundWindow() != window or driver.owner(window) != app.pid:
        raise RuntimeError("Cambió la ventana de referencia durante el arranque")


def child_processes(pid):
    import psutil

    return psutil.Process(pid).children(recursive=True)


def check_exit(children):
    import psutil

    _, running = psutil.wait_procs(children, timeout=10)
    if running:
        raise SwitchTimeout("Quedaron procesos de la referencia al cerrar")


def exercise(root, command, system, driver, env, desktop, code, *, return_row=False):
    original = files(root)
    steps = []
    paths = [root / name for name in ("a.txt", "b.txt", "src/c.txt")]
    with editor([*command, *paths], root.parent / "home", env, desktop) as app:
        def key(name):
            send(driver, app, system, name)
            sleep(0.35)

        def snap(step, filename):
            with checkpoint(f"{step} · se esperaba {filename}", steps, active):
                wait_title(driver, app, filename, False)
            if files(root) != original:
                raise ValueError("Se modificó el proyecto")
            steps.append(dict(step=step, file=filename))

        def active():
            if app.poll() is not None or not driver.focused(app.pid):
                raise RuntimeError("Se perdió la ventana al preparar las pestañas")
            title = driver.title(app.pid)
            return next((p.name for p in paths if p.name in title), None)

        with checkpoint("foco", steps):
            driver.focus(app.pid)
        with checkpoint("título inicial", steps):
            wait(active, "Falta el título inicial", 30)
        reference = code and system == "Windows"
        if reference:
            window = driver.user.GetForegroundWindow()
            if not desktop or not window or driver.owner(window) != app.pid:
                raise RuntimeError("No se identificó la ventana de referencia")
        sleep(5 if code else 1)
        if reference:
            with checkpoint("ventana después del arranque", steps):
                ready_reference(driver, app, window)
        for _ in range(2):
            current = active()
            if current == "c.txt":
                break
            key("ctrl+Next")
            with checkpoint(f"avanzar desde {current}", steps):
                wait(lambda: active() not in (None, current), "No se avanzó a la pestaña siguiente", 10)
        snap("C", "c.txt")
        key("ctrl+Next")
        snap("A", "a.txt")
        key("ctrl+Next")
        snap("before", "b.txt")
        switch(driver, app, lambda: snap("held", "b.txt"), cancel=False)
        snap("released", "a.txt")
        switch(driver, app, lambda: snap("held-again", "a.txt"), cancel=not return_row, return_row=return_row)
        sleep(0.4)
        step = "return-row" if return_row else "cancel"
        filename = "a.txt"
        if reference:
            # Registrar lo que hace Windows sin imponer el resultado de Linux.
            step = "return-row" if return_row else "escape"
            with checkpoint(step, steps):
                filename = wait(active, "Falta la pestaña tras soltar Control", 10)
        elif system == "Windows" and desktop is not None:
            source = Path(__file__).parent / "phase76g/switch/windows.json"
            expected = json.loads(source.read_bytes())["up" if return_row else "escape"]
            step, filename = expected[6]["step"], expected[6]["file"]
        snap(step, filename)
        key("z")
        with checkpoint(f"edición tras {step}", steps, active):
            wait_title(driver, app, filename, True)
        key("ctrl+z")
        snap("undo", filename)
        if reference:
            children = child_processes(app.pid)
            if not close_reference(driver, app, window, filename):
                raise RuntimeError("La referencia perdió el foco antes de cerrar")
        else:
            key("ctrl+q" if code else "ctrl+shift+w")
        with checkpoint("cierre", steps):
            wait(lambda: app.poll() is not None, "El editor no se cerró", 25)
        if reference:
            check_exit(children)
        if app.returncode or files(root) != original:
            raise ValueError("Cierre anómalo o contenido alterado")
    return dict(binary=digest(command[0]), qpa=env["QT_QPA_PLATFORM"], steps=steps)


def run(base, binary, system, desktop=None, **options):
    return session(exercise, base, binary, system, desktop, **options)


if __name__ == "__main__":
    linux_cli(run, __doc__, option="return_row")
