"""Escritorio temporal para la entrada de prueba del runner de Windows 11."""

from contextlib import ExitStack, contextmanager
import ctypes
from ctypes import wintypes
import os
import subprocess
import sys
import uuid


def api():
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.LPVOID,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID]
    user.CreateDesktopW.restype = wintypes.HANDLE
    user.GetThreadDesktop.argtypes = [wintypes.DWORD]
    user.GetThreadDesktop.restype = wintypes.HANDLE
    for function in (user.SwitchDesktop, user.SetThreadDesktop, user.CloseDesktop):
        function.argtypes = [wintypes.HANDLE]
    return user


def checked(value):
    if not value:
        raise ctypes.WinError(ctypes.get_last_error())
    return value


@contextmanager
def isolated(user, thread):
    # El escritorio del hilo es prestado. Los otros dos manejadores son propios.
    previous = checked(user.GetThreadDesktop(thread))
    switch_desktop = 0x100
    with ExitStack() as cleanup:
        original = checked(user.OpenInputDesktop(0, False, switch_desktop))
        cleanup.callback(lambda: checked(user.CloseDesktop(original)))
        # GENERIC_ALL solo se solicita para el escritorio de prueba nuevo.
        name = "vrs-" + uuid.uuid4().hex
        target = checked(user.CreateDesktopW(name, None, None, 0, 0x10000000, None))
        cleanup.callback(lambda: checked(user.CloseDesktop(target)))
        checked(user.SetThreadDesktop(target))
        cleanup.callback(lambda: checked(user.SetThreadDesktop(previous)))
        checked(user.SwitchDesktop(target))
        cleanup.callback(lambda: checked(user.SwitchDesktop(original)))
        yield name


@contextmanager
def runner_desktop():
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("RUNNER_OS") != "Windows":
        raise RuntimeError("Se requiere un runner Windows hospedado por GitHub")
    thread = ctypes.WinDLL("kernel32").GetCurrentThreadId()
    with isolated(api(), thread) as name:
        yield "WinSta0\\" + name


class EditorProcess:
    """Las operaciones de proceso que usa la sesión de entrada."""

    def __init__(self, handle, pid, command):
        self.handle, self.pid, self.args = handle, pid, command
        self.returncode = None

    def poll(self):
        import win32event
        import win32process

        if win32event.WaitForSingleObject(self.handle, 0) == win32event.WAIT_OBJECT_0:
            self.returncode = win32process.GetExitCodeProcess(self.handle)
        return self.returncode

    def kill(self):
        import win32process

        if self.poll() is None:
            win32process.TerminateProcess(self.handle, 1)


@contextmanager
def launch(command, cwd, env, desktop):
    # subprocess.STARTUPINFO no expone lpDesktop. El nombre explícito
    # evita que el proceso arranque en el escritorio predeterminado.
    import win32event
    import win32process

    startup = win32process.STARTUPINFO()
    startup.lpDesktop = desktop
    args = [os.fspath(arg) for arg in command]
    process, thread, pid, _ = win32process.CreateProcess(
        args[0], subprocess.list2cmdline(args), None, None, False,
        0x400, env, os.fspath(cwd), startup)  # CREATE_UNICODE_ENVIRONMENT
    thread.Close()
    app = EditorProcess(process, pid, command)
    try:
        yield app
    finally:
        try:
            app.kill()
            if win32event.WaitForSingleObject(process, 5000) != win32event.WAIT_OBJECT_0:
                raise TimeoutError("El proceso no terminó en el escritorio de prueba")
        finally:
            process.Close()


def probe():
    from native_input import Windows

    with runner_desktop() as desktop:
        driver = Windows()
        program = "import tkinter as tk; root=tk.Tk(); root.title('VRS probe'); root.mainloop()"
        with launch([sys.executable, "-c", program], os.getcwd(), dict(os.environ), desktop) as app:
            try:
                driver.focus(app.pid)
            except TimeoutError as error:
                raise RuntimeError(f"No se pudo enfocar la sonda. Salida {app.poll()}") from error
            if not driver.focused(app.pid):
                raise RuntimeError("La sonda perdió el foco")
    print("Escritorio temporal y foco comprobados")


if __name__ == "__main__":
    probe()
