"""P03 por teclado con tres documentos permanentes en un escritorio privado."""

from time import sleep

from fixture import digest, files
from trial_session import linux_cli, session
from native_input import wait
from save_trial import editor, send, wait_title


def switch(driver, app, observe, *, cancel):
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
        if cancel:
            guard()
            driver.under_control("Escape")
            sleep(0.35)
    finally:
        driver.control(False)


def exercise(root, command, system, driver, env, desktop, code):
    original = files(root)
    steps = []
    paths = [root / name for name in ("a.txt", "b.txt", "src/c.txt")]
    with editor([*command, *paths], root.parent / "home", env, desktop) as app:
        def key(name):
            send(driver, app, system, name)
            sleep(0.35)

        def snap(step, filename):
            try:
                wait_title(driver, app, filename, False)
            except TimeoutError as error:
                raise TimeoutError(f"P03 · {step} · se esperaba {filename}") from error
            if files(root) != original:
                raise ValueError("Se modificó el proyecto")
            steps.append(dict(step=step, file=filename))

        def active():
            if app.poll() is not None or not driver.focused(app.pid):
                raise RuntimeError("Se perdió la ventana al preparar las pestañas")
            title = driver.title(app.pid)
            return next((p.name for p in paths if p.name in title), None)

        driver.focus(app.pid)
        wait(active, "Falta el título inicial", 30)
        sleep(5 if code else 1)
        for _ in range(2):
            current = active()
            if current == "c.txt":
                break
            key("ctrl+Next")
            wait(lambda: active() not in (None, current), "No se avanzó a la pestaña siguiente", 10)
        snap("C", "c.txt")
        key("ctrl+Next")
        snap("A", "a.txt")
        key("ctrl+Next")
        snap("before", "b.txt")
        switch(driver, app, lambda: snap("held", "b.txt"), cancel=False)
        snap("released", "a.txt")
        switch(driver, app, lambda: snap("held-again", "a.txt"), cancel=True)
        sleep(0.4)
        snap("cancel", "a.txt")
        key("z")
        wait_title(driver, app, "a.txt", True)
        key("ctrl+z")
        snap("undo", "a.txt")
        key("ctrl+q" if code else "ctrl+shift+w")
        wait(lambda: app.poll() is not None, "El editor no se cerró")
        if app.returncode or files(root) != original:
            raise ValueError("Cierre anómalo o contenido alterado")
    return dict(binary=digest(command[0]), qpa=env["QT_QPA_PLATFORM"], steps=steps)


def run(base, binary, system, desktop=None, **options):
    return session(exercise, base, binary, system, desktop, **options)


if __name__ == "__main__":
    linux_cli(run, __doc__)
