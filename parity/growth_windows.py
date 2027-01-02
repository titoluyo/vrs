"""Control del marco Win32 en el escritorio desechable de Windows 11 ARM64."""

import os

from memory_growth import measure
from memory_trial import SIZE, profile
from native_input import Windows


class Frame(Windows):
    def __init__(self):
        import win32gui

        super().__init__()
        self.gui = win32gui

    def active(self, pid):
        window = self.user.GetForegroundWindow()
        if not window or self.owner(window) != pid:
            raise RuntimeError("El marco de Windows no pertenece al proceso enfocado")
        return window

    def resize(self, pid):
        import win32con

        self.window = self.active(pid)
        flags = win32con.SWP_NOMOVE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE
        self.gui.SetWindowPos(self.window, 0, 0, 0, *SIZE, flags)

    def size(self, pid):
        if self.active(pid) != self.window:
            raise RuntimeError("Cambió la ventana de Windows al medir la memoria")
        left, top, right, bottom = self.gui.GetWindowRect(self.window)
        return right - left, bottom - top


def run(work, egui, qt, desktop):
    if (os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("RUNNER_OS") != "Windows" or not desktop):
        raise RuntimeError("Se requiere el escritorio privado de Windows 11 en Actions")
    data = measure(work, "Windows", egui, qt, Frame(), "windows",
                   lambda home: profile(home, "Windows", "windows"), desktop=desktop)
    data.update(isolated_desktop=True, software_graphics=True)
    return data
