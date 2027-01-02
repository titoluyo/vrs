"""Escritorio temporal para la entrada de prueba del runner de Windows 11."""

from contextlib import ExitStack, contextmanager
import ctypes
from ctypes import wintypes
import os
import subprocess
import uuid


class Security(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("descriptor", wintypes.LPVOID), ("inherit", wintypes.BOOL)]


def api():
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.LPVOID,
                                    wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(Security)]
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
        security = Security(ctypes.sizeof(Security), None, True)
        # GENERIC_ALL solo se solicita para el escritorio de prueba nuevo.
        name = "vrs-" + uuid.uuid4().hex
        target = checked(user.CreateDesktopW(name, None, None, 0, 0x10000000, ctypes.byref(security)))
        cleanup.callback(lambda: checked(user.CloseDesktop(target)))
        checked(user.SetThreadDesktop(target))
        cleanup.callback(lambda: checked(user.SetThreadDesktop(previous)))
        checked(user.SwitchDesktop(target))
        cleanup.callback(lambda: checked(user.SwitchDesktop(original)))
        yield target


@contextmanager
def runner_desktop():
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("RUNNER_OS") != "Windows":
        raise RuntimeError("Se requiere un runner Windows hospedado por GitHub")
    thread = ctypes.WinDLL("kernel32").GetCurrentThreadId()
    with isolated(api(), thread) as handle:
        # Windows elige el único escritorio heredado al iniciar cada editor.
        yield subprocess.STARTUPINFO(lpAttributeList={"handle_list": [handle]})
