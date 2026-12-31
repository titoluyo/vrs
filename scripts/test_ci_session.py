"""Controles del recorrido automático sin ventanas ni entrada real."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import ci_session as session
from native_input import Mac, Windows, shortcut
import native_recovery as recovery


def keys():
    for _, steps in session.session_cases().values():
        for _, sequence, _ in steps:
            yield from ("ctrl+Home", *sequence, "ctrl+s", "ctrl+shift+w")


class Driver:
    def __init__(self, events, active=True):
        self.events, self.active = events, active

    def focus(self, pid):
        self.events.append("focus")

    def focused(self, pid):
        return self.active

    def front(self):
        return "otra"

    def press(self, mods, name):
        self.events.append("+".join([*mods, name]))


class App:
    args = ["vrs-qt"]
    pid = 7

    def __init__(self, events, code=0):
        self.events, self.code, self.killed = events, code, False

    __enter__ = lambda self: self
    __exit__ = lambda self, *error: None
    returncode = property(lambda self: self.code)

    def poll(self):
        return self.code if self.events and self.events[-1].endswith("shift+w") else None

    def kill(self):
        self.killed = True


class SessionTests(unittest.TestCase):
    def operate(self, app, driver, system="Linux", sequence=("x",)):
        with patch.object(subprocess, "Popen", return_value=app), patch.object(session.time, "sleep"):
            session.operator(driver, system)(["vrs-qt"], Path(), {}, sequence)

    def test_every_key_has_a_native_code(self):
        for key in keys():
            with self.subTest(key=key):
                mods, name = shortcut("Darwin", key)
                self.assertIn(name, Mac.KEYS)
                self.assertLessEqual(set(mods), set(Mac.MODS))
                mods, name = shortcut("Windows", key)
                self.assertTrue(name in Windows.KEYS or len(name) == 1 and name.isalnum())
                self.assertLessEqual(set(mods), set(Windows.MODS))

    def test_mac_shortcuts_match_the_guide(self):
        for key, expected in (("ctrl+s", (["cmd"], "s")), ("ctrl+Tab", (["ctrl"], "Tab")),
                              ("ctrl+Next", (["cmd", "shift"], "bracketright")),
                              ("ctrl+BackSpace", (["alt"], "BackSpace")), ("x", ([], "x"))):
            self.assertEqual(shortcut("Darwin", key), expected)
        with self.assertRaises(ValueError):
            shortcut("Linux", "hyper+x")

    def test_types_the_full_sequence_after_focus(self):
        events = []
        self.operate(App(events), Driver(events))
        self.assertEqual(events, ["focus", "ctrl+Home", "x", "ctrl+s", "ctrl+shift+w"])

    def test_never_types_into_another_window(self):
        events = []
        app = App(events)
        with self.assertRaisesRegex(RuntimeError, "primer plano"):
            self.operate(app, Driver(events, active=False))
        self.assertEqual(events, ["focus"])
        self.assertTrue(app.killed)

    def test_reports_a_failed_exit(self):
        events = []
        with self.assertRaises(subprocess.CalledProcessError):
            self.operate(App(events, 3), Driver(events))

    def test_a_failed_case_keeps_the_others_and_is_not_guided(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            binary, desktop = root / "prefix/bin/vrs-qt", root / "vrs-desktop"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"qt")
            desktop.write_bytes(b"egui")
            diagnostic = dict(binary=recovery.digest(binary), modules={}, system="Linux", runtime={})
            expected = {name: iter([step[2] for step in case[1]]) for name, case in session.session_cases().items()}

            def operator(driver, system):
                def operate(command, home, env, sequence):
                    name = home.parent.name
                    text = next(expected[name])
                    command[1].write_bytes(b"" if name == "tabs" else text.encode())
                return operate

            with (patch.dict(os.environ, DISPLAY=":test"), patch.object(session, "operator", operator),
                  patch.object(recovery, "smoke", return_value=diagnostic), patch("builtins.print")):
                report = session.run(root / "prefix", desktop, root / "out", "Linux", "xcb")
        self.assertEqual(report["mode"], "automated")
        self.assertEqual([name for name, case in report["cases"].items() if not case["passed"]], ["tabs"])


if __name__ == "__main__":
    unittest.main()
