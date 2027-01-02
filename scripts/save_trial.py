"""Piloto con perfiles sintéticos y entrada real en una sesión de pruebas aislada."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import os
import subprocess
from time import perf_counter, sleep

from native_input import shortcut, wait
import windows_desktop


def send(driver, app, system, key):
    if app.poll() is not None:
        raise RuntimeError(f"El editor terminó antes de {key}")
    if not driver.focused(app.pid):
        raise RuntimeError(f"Se perdió el foco antes de {key}")
    driver.press(*shortcut(system, key))


@contextmanager
def editor(command, home, env, desktop):
    if desktop:
        with windows_desktop.launch(command, home, env, desktop) as app:
            yield app
    else:
        with subprocess.Popen(command, cwd=home, env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as app:
            try:
                yield app
            finally:
                if app.poll() is None:
                    app.kill()


def saved(app, path, expected):
    deadline = perf_counter() + 30
    while perf_counter() < deadline:
        if app.poll() is not None:
            raise RuntimeError("El editor terminó durante el guardado")
        try:
            if path.stat().st_size == len(expected) and path.read_bytes() == expected:
                return
        except (FileNotFoundError, PermissionError):
            # Reemplazo mediante un temporal o archivo aún abierto en Windows.
            pass
        sleep(0.005)
    raise TimeoutError("No se observaron los bytes esperados")


def selection_ready(driver, app, code, system):
    # Solo en el escritorio desechable del piloto. No copiar datos del usuario.
    if system == "Darwin" and os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise RuntimeError("La sonda de selección requiere un runner desechable")
    for attempt in range(1, 4):
        if code and attempt == 3:
            send(driver, app, system, "Escape")
        if code and attempt > 1:
            send(driver, app, system, "ctrl+1")
        send(driver, app, system, "ctrl+Home")
        send(driver, app, system, "shift+Right")
        if system == "Darwin":
            subprocess.run(["pbcopy"], input=b"VRS", check=True, timeout=5)
        else:
            driver.seed(b"VRS")
        send(driver, app, system, "ctrl+c")
        sleep(0.35)
        if driver.focused(app.pid) and driver.clipboard() == "0":
            send(driver, app, system, "Left")
            return attempt
        sleep(1)
    raise TimeoutError("El editor no copió el primer carácter del documento")


def mac_selection(driver, app, code):
    initial = selection_ready(driver, app, code, "Darwin")
    # Una selección válida al arrancar puede preceder a un cambio de foco interno.
    sleep(1)
    if code:
        send(driver, app, "Darwin", "Escape")
        send(driver, app, "Darwin", "ctrl+1")
    repeated = selection_ready(driver, app, code, "Darwin")
    return dict(selection_attempts=initial, repeat_attempts=repeated)


def close_reference(driver, app, window, filename):
    """Cerrar solo la ventana de Code identificada en el escritorio privado de Windows."""
    import win32con
    import win32gui

    if (app.poll() is not None or not window or driver.owner(window) != app.pid
            or filename not in win32gui.GetWindowText(window)):
        raise RuntimeError("Cambió la ventana de referencia antes del cierre")
    focused = driver.user.GetForegroundWindow() == window
    win32gui.PostMessage(window, win32con.WM_CLOSE, 0, 0)
    return focused


def wait_title(driver, app, filename, dirty):
    def matches():
        if app.poll() is not None or not driver.focused(app.pid):
            raise RuntimeError("Se perdió la ventana al observar los cambios")
        title = driver.title(app.pid)
        return filename in title and ("●" in title or title.startswith("*")) == dirty

    wait(matches, "El título no indicó " + ("edición" if dirty else "guardado"), 30)


def measure(driver, system, desktop, command, home, env, path, data, monitor, *, confirm=False):
    path.write_bytes(data)
    with ThreadPoolExecutor(max_workers=1) as executor:
        start = perf_counter()
        with editor([*command, path], home, env, desktop) as app:
            tree = monitor(app.pid, executor)
            try:
                driver.focus(app.pid)
                wait(lambda: driver.focused(app.pid) and path.name in driver.title(app.pid),
                     "La ventana no identificó el documento", 40)
                ready = perf_counter()
                private_code = desktop and system == "Windows" and "--new-window" in command
                if private_code:
                    window = driver.user.GetForegroundWindow()
                    if not window or driver.owner(window) != app.pid:
                        raise RuntimeError("No se identificó la ventana de referencia")
                sleep(1)
                probe = {}
                if system == "Darwin":
                    probe = mac_selection(driver, app, "--new-window" in command)
                elif confirm:
                    probe["selection_attempts"] = selection_ready(driver, app, "--new-window" in command, system)
                send(driver, app, system, "ctrl+Home")
                times = []
                for key, expected in (("x", b"x" + data), ("BackSpace", data), ("z", b"z" + data)):
                    before = perf_counter()
                    send(driver, app, system, key)
                    if confirm:
                        wait_title(driver, app, path.name, True)
                        probe.setdefault("dirty_ms", []).append(round(1000 * (perf_counter() - before), 3))
                    send(driver, app, system, "ctrl+s")
                    try:
                        saved(app, path, expected)
                    except TimeoutError as error:
                        actual = path.read_bytes()
                        state = ("original" if actual == data else "inserción previa"
                                 if actual == b"x" + data else "otro contenido")
                        raise TimeoutError(f"Guardado de {key} · {state} · {len(actual)} bytes") from error
                    times.append(round(1000 * (perf_counter() - before), 3))
                    if len(times) == 1:
                        first = perf_counter()
                    if confirm:
                        wait_title(driver, app, path.name, False)
                    sleep(0.1)
                sleep(0.4)
                idle = tree.idle()
            finally:
                tree.stop()
            if private_code:
                children = tree.parent.children(recursive=True)
                probe["focused_at_close"] = close_reference(driver, app, window, path.name)
            else:
                close = "ctrl+q" if system != "Windows" and "--new-window" in command else "ctrl+shift+w"
                send(driver, app, system, close)
            wait(lambda: app.poll() is not None, "El editor no se cerró", 25)
            if private_code:
                _, pending = tree.ps.wait_procs(children, timeout=10)
                if pending:
                    raise TimeoutError("Quedaron procesos de la referencia al cerrar")
            if app.returncode or path.read_bytes() != b"z" + data:
                raise RuntimeError("Cierre incorrecto o archivo alterado al cerrar")
    return dict(**probe, ready_ms=round(1000 * (ready - start), 3), first_save_ms=round(1000 * (first - start), 3),
                saves_ms=times, idle_pct=idle, peak_kib=tree.peak, samples=tree.count,
                gap_ms=round(tree.max_gap * 1000, 3), final=hashlib.sha256(path.read_bytes()).hexdigest())


def launch_command(system, name, binary, base, env, container=False):
    command = [binary]
    if name == "code":
        command.extend(["--new-window", "--disable-gpu", "--skip-welcome", "--skip-release-notes",
                        "--locale=en", "--user-data-dir=" + str(base / "profile"),
                        "--extensions-dir=" + str(base / "addons")])
        if system == "Linux" and env.get("QT_QPA_PLATFORM") == "wayland":
            command.append("--ozone-platform=wayland")
        if container and system == "Linux":
            command.append("--no-sandbox")
    return command


def pair(driver, system, desktop, name, binary, base, data, env, monitor, *, container=False, confirm=False):
    home = base / "home"
    command = launch_command(system, name, binary, base, env, container)
    path = base / "project" / "a.txt"
    rows = []
    for profile in ("new", "reuse"):
        try:
            row = measure(driver, system, desktop, command, home, env, path, data, monitor, confirm=confirm)
        except TimeoutError as error:
            raise TimeoutError(f"{name} · {profile} · {error}") from error
        rows.append(dict(row, profile=profile))
    return rows
