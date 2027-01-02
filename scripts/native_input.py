"""Enviar teclas por la API de entrada de cada sistema a la ventana de prueba activa."""

import ctypes
import subprocess
import time

# Los casos usan la notación de xdotool con los atajos de Linux y Windows.
MAC = {
    "ctrl+g": "ctrl+g", "ctrl+Home": "cmd+Up", "End": "cmd+Right", "ctrl+Tab": "ctrl+Tab",
    "ctrl+shift+Right": "alt+shift+Right", "ctrl+shift+Left": "alt+shift+Left",
    "ctrl+Delete": "alt+Delete", "ctrl+BackSpace": "alt+BackSpace",
    "ctrl+Next": "cmd+shift+bracketright", "ctrl+Prior": "cmd+shift+bracketleft",
}
MODIFIERS = ("ctrl", "shift", "alt", "cmd")


def shortcut(system, key):
    """Separar modificadores y tecla, con los atajos propios de macOS."""
    if system == "Darwin":
        key = MAC.get(key, key.replace("ctrl+", "cmd+"))
    *mods, name = key.split("+")
    if not name or any(mod not in MODIFIERS for mod in mods):
        raise ValueError(f"Atajo sin traducción · {key}")
    return mods, name


def wait(condition, message, timeout=20):
    limit = time.monotonic() + timeout
    while time.monotonic() < limit:
        if value := condition():
            return value
        time.sleep(0.05)
    raise TimeoutError(message)


class X11:
    """Referencia local para depurar el recorrido en un Xvfb privado."""

    def focus(self, pid):
        def window():
            found = subprocess.run(["xdotool", "search", "--onlyvisible", "--pid", str(pid)],
                                   capture_output=True, text=True).stdout.split()
            return found[-1] if found else None

        target = wait(window, "La ventana no apareció")
        subprocess.run(["xdotool", "windowfocus", "--sync", target], check=True)

    def focused(self, pid):
        shown = subprocess.run(["xdotool", "getwindowfocus", "getwindowpid"], capture_output=True, text=True)
        return shown.stdout.strip() == str(pid)

    def front(self):
        return self.title(None)

    def title(self, pid):
        return subprocess.run(["xdotool", "getwindowfocus", "getwindowname"],
                              capture_output=True, text=True).stdout.strip()

    def control(self, down):
        subprocess.run(["xdotool", "keydown" if down else "keyup", "ctrl"], check=True, timeout=5)

    def under_control(self, name):
        self.press([], name)

    def press(self, mods, name):
        subprocess.run(["xdotool", "key", "+".join([*mods, name])], check=True)

    def origin(self, pid):
        shown = subprocess.run(["xdotool", "getwindowfocus", "getwindowgeometry", "--shell"],
                               capture_output=True, text=True, check=True).stdout
        fields = dict(line.split("=") for line in shown.split())
        return int(fields["X"]), int(fields["Y"]), 1

    def move(self, x, y):
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], check=True)

    def button(self, down, count):
        subprocess.run(["xdotool", "mousedown" if down else "mouseup", "1"], check=True)

    def clipboard(self):
        return subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, timeout=5).stdout.decode()


class Windows:
    KEYS = {"Home": 0x24, "End": 0x23, "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28,
            "Prior": 0x21, "Next": 0x22, "Delete": 0x2E, "BackSpace": 0x08, "Tab": 0x09, "Escape": 0x1B,
            "Return": 0x0D, "backslash": 0xDC, "F1": 0x70, "period": 0xBE, "space": 0x20}
    MODS = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12}
    # Sin la marca extendida, estas teclas llegan como las del teclado numérico.
    EXTENDED = {"Home", "End", "Left", "Up", "Right", "Down", "Prior", "Next", "Delete"}

    def __init__(self):
        from ctypes import wintypes

        class Key(ctypes.Structure):
            _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                        ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

        class Mouse(ctypes.Structure):
            _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG), ("data", wintypes.DWORD),
                        ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

        class Payload(ctypes.Union):
            _fields_ = [("key", Key), ("mouse", Mouse)]

        class Input(ctypes.Structure):
            _fields_ = [("kind", wintypes.DWORD), ("data", Payload)]

        self.Key, self.Mouse, self.Input, self.Point = Key, Mouse, Input, wintypes.POINT
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        # Sin esta marca, Windows devuelve coordenadas escaladas a este proceso.
        self.user.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        self.user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        self.user.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        self.user.GetDpiForWindow.argtypes = [wintypes.HWND]
        self.callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self.user.EnumWindows.argtypes = [self.callback, wintypes.LPARAM]
        self.user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user.IsWindowVisible.argtypes = [wintypes.HWND]
        self.user.SetForegroundWindow.argtypes = [wintypes.HWND]
        self.user.GetForegroundWindow.restype = wintypes.HWND
        self.user.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        self.user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user.SendInput.argtypes = [wintypes.UINT, ctypes.c_void_p, ctypes.c_int]
        self.user.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
        self.dword = wintypes.DWORD

    def owner(self, window):
        pid = self.dword()
        self.user.GetWindowThreadProcessId(window, ctypes.byref(pid))
        return pid.value

    def focus(self, pid):
        def window():
            found = []

            def visit(handle, _):
                if (self.owner(handle) == pid and self.user.IsWindowVisible(handle)
                        and self.user.GetWindowTextLengthW(handle)):
                    found.append(handle)
                return True

            self.user.EnumWindows(self.callback(visit), 0)
            return found[0] if found else None

        target = wait(window, "La ventana no apareció")

        def activate():
            if self.focused(pid):
                return True
            # Windows solo cede el primer plano al proceso que recibió la última entrada.
            self.send([(0x12, 0), (0x12, 2)])
            self.user.SetForegroundWindow(target)
            time.sleep(0.2)
            return self.focused(pid)

        wait(activate, "Otra ventana conserva el primer plano")

    def focused(self, pid):
        window = self.user.GetForegroundWindow()
        return bool(window) and self.owner(window) == pid

    def front(self):
        window = self.user.GetForegroundWindow()
        if not window:
            return "ninguna ventana"
        title, kind = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(200)
        self.user.GetWindowTextW(window, title, 200)
        self.user.GetClassNameW(window, kind, 200)
        return f"{title.value} ({kind.value})"

    def title(self, pid):
        return self.front()

    def send(self, events):
        batch = (self.Input * len(events))()
        for item, (code, flags) in zip(batch, events):
            item.kind = 1
            item.data.key = self.Key(code, self.user.MapVirtualKeyW(code, 0), flags, 0, 0)
        if self.user.SendInput(len(batch), batch, ctypes.sizeof(self.Input)) != len(batch):
            raise OSError(ctypes.get_last_error(), "SendInput no aceptó las teclas")

    def control(self, down):
        self.send([(self.MODS["ctrl"], 0 if down else 2)])

    def under_control(self, name):
        self.press([], name)

    def press(self, mods, name):
        code = self.KEYS.get(name) or ord(name.upper())
        extended = 1 if name in self.EXTENDED else 0
        held = [self.MODS[mod] for mod in mods]
        self.send([(mod, 0) for mod in held] + [(code, extended), (code, extended | 2)]
                  + [(mod, 2) for mod in reversed(held)])

    def origin(self, pid):
        window = self.user.GetForegroundWindow()
        point = self.Point(0, 0)
        self.user.ClientToScreen(window, ctypes.byref(point))
        return point.x, point.y, self.user.GetDpiForWindow(window) / 96

    def mouse(self, x, y, flags):
        item = self.Input()
        item.kind = 0
        item.data.mouse = self.Mouse(x, y, 0, flags, 0, 0)
        if self.user.SendInput(1, ctypes.byref(item), ctypes.sizeof(self.Input)) != 1:
            raise OSError(ctypes.get_last_error(), "SendInput no aceptó el ratón")

    def move(self, x, y):
        width, height = self.user.GetSystemMetrics(0), self.user.GetSystemMetrics(1)
        # El centro de cada píxel evita caer en el anterior al normalizar a 65536.
        self.mouse((x * 65536 + 32768) // width, (y * 65536 + 32768) // height, 0x8001)

    def button(self, down, count):
        self.mouse(0, 0, 2 if down else 4)

    def clipboard(self):
        command = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"
        return subprocess.run(["powershell", "-NoProfile", "-Command", command],
                              capture_output=True, timeout=30).stdout.decode("utf8").removesuffix("\r\n")


class Mac:
    KEYS = {"Left": 123, "Right": 124, "Down": 125, "Up": 126, "Delete": 117, "BackSpace": 51, "Tab": 48,
            "Escape": 53, "bracketleft": 33, "bracketright": 30, "1": 18, "k": 40, "n": 45, "q": 12,
            "Return": 36, "p": 35, "backslash": 42, "2": 19, "5": 23, "0": 29, "g": 5,
            "period": 47, "F1": 122, "space": 49, "a": 0, "b": 11, "d": 2, "e": 14, "i": 34,
            "l": 37, "m": 46, "o": 31, "t": 17,
            "c": 8, "r": 15, "s": 1, "v": 9, "w": 13, "x": 7, "y": 16, "z": 6}
    MODS = {"shift": (56, 1 << 17), "ctrl": (59, 1 << 18), "alt": (58, 1 << 19), "cmd": (55, 1 << 20)}

    def __init__(self):
        self.graphics = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        self.foundation = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.graphics.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
        self.graphics.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
        self.graphics.CGEventSetFlags.argtypes = [ctypes.c_void_p, ctypes.c_uint64]
        self.graphics.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
        self.graphics.CGPreflightPostEventAccess.restype = ctypes.c_bool
        self.foundation.CFRelease.argtypes = [ctypes.c_void_p]

        class Point(ctypes.Structure):
            _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

        self.Point, self.position = Point, Point(0, 0)
        self.held = False
        self.graphics.CGEventCreateMouseEvent.restype = ctypes.c_void_p
        self.graphics.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, Point, ctypes.c_uint32]
        self.graphics.CGEventSetIntegerValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int64]
        if not self.graphics.CGPreflightPostEventAccess():
            raise PermissionError("macOS no permite enviar teclas desde este proceso")

    def script(self, text):
        return subprocess.run(["osascript", "-e", f'tell application "System Events" to {text}'],
                              capture_output=True, text=True, timeout=20)

    def focus(self, pid):
        wait(lambda: self.script(f"count windows of (first process whose unix id is {pid})").stdout.strip()
             not in ("", "0"), "La ventana no apareció", 40)

        def activate():
            self.script(f"set frontmost of (first process whose unix id is {pid}) to true")
            time.sleep(0.2)
            return self.focused(pid)

        wait(activate, "Otra ventana conserva el primer plano", 40)

    def focused(self, pid):
        shown = self.script("get unix id of first process whose frontmost is true")
        return shown.stdout.strip() == str(pid)

    def front(self):
        shown = self.script("get name of first process whose frontmost is true")
        return shown.stdout.strip() or shown.stderr.strip()[:200]

    def title(self, pid):
        shown = self.script(f"get name of windows of (first process whose unix id is {pid})")
        return shown.stdout.strip() or shown.stderr.strip()[:200]

    def send(self, code, down, flags):
        event = self.graphics.CGEventCreateKeyboardEvent(None, code, down)
        if not event:
            raise OSError("CoreGraphics no creó el evento de teclado")
        self.graphics.CGEventSetFlags(event, flags)
        self.graphics.CGEventPost(0, event)
        self.foundation.CFRelease(event)
        time.sleep(0.02)

    def control(self, down):
        code, flags = self.MODS["ctrl"]
        self.send(code, down, flags if down else 0)

    def under_control(self, name):
        flags = self.MODS["ctrl"][1]
        self.send(self.KEYS[name], True, flags)
        self.send(self.KEYS[name], False, flags)

    def press(self, mods, name):
        flags = 0
        for mod in mods:
            code, flag = self.MODS[mod]
            flags |= flag
            self.send(code, True, flags)
        code = self.KEYS[name]
        self.send(code, True, flags)
        self.send(code, False, flags)
        for mod in reversed(mods):
            code, flag = self.MODS[mod]
            flags &= ~flag
            self.send(code, False, flags)

    def origin(self, pid):
        shown = self.script(f"get position of window 1 of (first process whose unix id is {pid})")
        x, y = map(int, shown.stdout.split(","))
        # Accesibilidad mide desde el marco. La barra de título ocupa 28 puntos.
        return x, y + 28, 1

    def mouse(self, kind, count):
        event = self.graphics.CGEventCreateMouseEvent(None, kind, self.position, 0)
        if not event:
            raise OSError("CoreGraphics no creó el evento de ratón")
        self.graphics.CGEventSetIntegerValueField(event, 1, count)
        self.graphics.CGEventPost(0, event)
        self.foundation.CFRelease(event)
        time.sleep(0.02)

    def move(self, x, y):
        self.position = self.Point(x, y)
        self.mouse(6 if self.held else 5, 1 if self.held else 0)

    def button(self, down, count):
        self.held = down
        self.mouse(1 if down else 2, count)

    def clipboard(self):
        return subprocess.run(["pbpaste"], capture_output=True, timeout=10,
                              env=dict(LANG="en_US.UTF-8")).stdout.decode("utf8")


DRIVERS = {"Linux": X11, "Windows": Windows, "Darwin": Mac}
