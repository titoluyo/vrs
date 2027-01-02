"""Controles del recorrido automático sin ventanas ni entrada real."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import ci_session as session
from native_input import Mac, Windows, shortcut
import native_recovery as recovery


def keys():
    for _, steps in session.session_cases().values():
        for _, sequence, _ in steps:
            yield from ("ctrl+Home", *(key for key in sequence if not key.startswith("Fila ")),
                        "ctrl+c", "ctrl+s", "ctrl+shift+w")


class Driver:
    def __init__(self, events, active=True):
        self.events, self.active = events, active

    def focus(self, pid):
        self.events.append("focus")

    def focused(self, pid):
        return self.active

    def front(self):
        return "otra"

    def title(self, pid):
        return "a.txt"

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
        with patch.object(subprocess, "Popen", return_value=app), patch.object(session.time, "sleep"), \
                patch("builtins.print"):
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

    def test_every_mouse_gesture_is_understood(self):
        gestures = [key for _, sequence, _ in session.session_cases()["mouse"][1]
                    for key in sequence if key.startswith("Fila ")]
        self.assertEqual(len(gestures), 5)
        for gesture in gestures:
            self.assertIsNotNone(session.GESTURE.fullmatch(gesture), gesture)

    def test_search_confirms_the_copied_word_and_drag_releases_at_the_target(self):
        events, words = [], iter(["dos café.foo", "uno", "café", "foo", "café.foo"])

        class Mouse(Driver):
            x = None
            origin = lambda self, pid: (10, 20, 2)
            clipboard = lambda self: next(words)

            def move(self, x, y):
                self.x = x

            def button(self, down, count):
                events.append((down, count, self.x))

        with tempfile.TemporaryDirectory() as folder, patch.object(session.time, "sleep"):
            path = Path(folder) / "a.txt"
            path.write_bytes("uno\r\ndos café.foo\r\n".encode())
            session.Pointer(Mouse([]), "Linux", 7, path).perform(
                "Fila 2 · doble clic en café y arrastra hasta el centro de foo")
        # café empieza en la columna 4 y foo en la 9. Escala 2 y origen 10.
        start, end = 10 + 2 * (123 + 8.4 * 6 + 5), 10 + 2 * (123 + 8.4 * 10.5)
        self.assertEqual(events[-4:], [(True, 1, round(start)), (False, 1, round(start)),
                                       (True, 2, round(start)), (False, 2, round(end))])

    @patch.object(session.time, "sleep")
    @patch.object(session.subprocess, "run")
    def test_mac_calibration_checks_the_line_before_repeated_words(self, run, sleep):
        driver = Mock()
        driver.origin.return_value = (0, 20, 2)
        driver.clipboard.side_effect = ["dos foo", "uno foo"]
        path = Mock()
        path.read_bytes.return_value = b"uno foo\r\ndos foo"
        pointer = session.Pointer(driver, "Darwin", 7, path)
        pointer.locate_row(1)
        self.assertEqual(pointer.y, 6)
        self.assertEqual(run.call_count, 2)
        self.assertEqual([call.args for call in driver.press.call_args_list],
                         [(["cmd"], "Left"), (["cmd", "shift"], "Right"), (["cmd"], "c")] * 2)

    @patch.object(session.time, "sleep")
    def test_wrong_row_stops_before_the_double_click(self, sleep):
        driver = Mock()
        driver.origin.return_value = (0, 0, 1)
        driver.clipboard.return_value = "dos foo"
        path = Mock()
        path.read_bytes.return_value = b"uno foo\r\ndos foo"
        pointer = session.Pointer(driver, "Windows", 7, path)
        with self.assertRaisesRegex(RuntimeError, "fila 1"):
            pointer.perform("Fila 1 · doble clic en foo")
        self.assertTrue(all(call.args[1] == 1 for call in driver.button.call_args_list))

    @patch.object(session.time, "sleep")
    def test_verified_double_click_is_not_replaced_by_another_gesture(self, sleep):
        for final in ("foo", "uno foo"):
            driver, path = Mock(), Mock()
            driver.origin.return_value = (0, 0, 1)
            path.read_bytes.return_value = b"uno foo"
            driver.clipboard.side_effect = ["uno foo", "foo", final]
            pointer = session.Pointer(driver, "Linux", 7, path)
            gesture = "Fila 1 · doble clic en foo"
            if final == "foo":
                pointer.perform(gesture)
            else:
                with self.assertRaisesRegex(RuntimeError, "antes de editar la fila 1"):
                    pointer.perform(gesture)
            self.assertEqual([call.args[1] for call in driver.button.call_args_list if call.args[0]], [1, 1, 2])

    @patch.object(session.time, "sleep")
    def test_triple_click_must_select_the_line_with_its_ending(self, sleep):
        for copies, valid in [(("dos  y", "dos  y\r\n"), True), (("dos  y", "dos  y\n"), True),
                              (("o",), False), (("dos  y", "dos  y"), False)]:
            driver, path = Mock(), Mock()
            driver.origin.return_value = (0, 0, 1)
            path.read_bytes.return_value = b"uno\r\ndos  y\r\ntres"
            driver.clipboard.side_effect = ["dos  y", "dos", *copies]
            pointer = session.Pointer(driver, "Linux", 7, path)
            gesture = "Fila 2 · triple clic en dos"
            if valid:
                pointer.perform(gesture)
            else:
                with self.assertRaisesRegex(RuntimeError, "fila 2 · intervalos"):
                    pointer.perform(gesture)
            self.assertEqual([c.args[1] for c in driver.button.call_args_list if c.args[0]],
                             [1, 1, 2, 1, 2, 3])
            shifts = [c.args[1] for c in driver.press.call_args_list if c.args[0] == ["shift"]]
            self.assertEqual(shifts, ["End", "Left", "Right"][:1 + len(copies)])

    def test_interrupt_before_copy_never_reads_the_clipboard(self):
        driver = Mock()
        driver.origin.return_value = (0, 0, 1)
        driver.focused.side_effect = [True, True, True, False]
        with patch.object(session.time, "sleep"), patch.object(Path, "read_bytes", return_value=b"uno"):
            with self.assertRaisesRegex(RuntimeError, "primer plano"):
                session.Pointer(driver, "Windows", 7, Path()).center(1, "uno")
        driver.press.assert_not_called()
        driver.clipboard.assert_not_called()

    def test_interrupted_drag_releases_the_button(self):
        driver = Mock()
        driver.origin.return_value = (0, 0, 1)
        driver.focused.side_effect = [True, True, True, False]
        pointer = session.Pointer(driver, "Windows", 7, Path())
        with (patch.object(session.time, "sleep"), patch.object(pointer, "locate_row"),
              patch.object(pointer, "center", side_effect=[10, 30])):
            with self.assertRaisesRegex(RuntimeError, "primer plano"):
                pointer.perform("Fila 1 · doble clic en uno y arrastra hasta el centro de dos")
        driver.button.assert_called_with(False, 2)
        driver.move.assert_called_once()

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

            def operator(driver, system, graphics=None, input_desktop=None):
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
