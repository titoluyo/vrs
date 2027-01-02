import json
from pathlib import Path
import unittest
from unittest.mock import Mock, call, patch

from switch_trial import exercise, ready_reference, switch, SwitchTimeout
from fixture import prepare
from tempfile import TemporaryDirectory
from native_input import Mac, Windows, shortcut


class SwitchTests(unittest.TestCase):
    def setUp(self):
        self.driver = Mock()
        self.app = Mock(pid=17)
        self.app.poll.return_value = None

    @patch("switch_trial.sleep")
    def test_hold_then_cancel_before_control_is_released(self, sleep):
        switch(self.driver, self.app, self.driver.observe, cancel=True)
        self.assertEqual(self.driver.mock_calls, [
            call.focused(17), call.control(True), call.focused(17),
            call.under_control("Tab"), call.observe(), call.focused(17),
            call.under_control("Escape"), call.control(False),
        ])

    @patch("switch_trial.sleep")
    def test_lost_focus_or_failed_observation_releases_control(self, sleep):
        self.driver.focused.side_effect = [True, True, False]
        with self.assertRaises(RuntimeError):
            switch(self.driver, self.app, self.driver.observe, cancel=True)
        self.driver.under_control.assert_called_once_with("Tab")
        self.driver.control.assert_called_with(False)
        self.driver.focused.side_effect = None
        self.driver.observe.side_effect = ValueError
        with self.assertRaises(ValueError):
            switch(self.driver, self.app, self.driver.observe, cancel=False)
        self.driver.control.assert_called_with(False)

    @patch("switch_trial.editor")
    @patch("switch_trial.sleep")
    @patch("switch_trial.send")
    @patch("switch_trial.wait_title")
    def test_cancel_timeout_reports_only_public_checkpoint(self, title, send, sleep, editor):
        editor.return_value.__enter__.return_value = self.app
        self.driver.title.return_value = "c.txt — privado"
        title.side_effect = [None] * 6 + [TimeoutError("privado")]
        with TemporaryDirectory() as tmp:
            root = prepare(Path(tmp) / "case")
            with self.assertRaisesRegex(SwitchTimeout, "cancel · se esperaba a.txt · 6/8 pasos completos · activo c.txt") as error:
                exercise(root, ["vrs"], "Windows", self.driver, {}, "desktop", False)
            self.assertNotIn("privado", str(error.exception))
            self.driver.control.assert_called_with(False)
            self.assertEqual(send.call_count, 2)

    @patch("switch_trial.editor")
    @patch("switch_trial.sleep")
    @patch("switch_trial.send")
    @patch("switch_trial.wait_title")
    @patch("switch_trial.child_processes", return_value=["child"])
    @patch("switch_trial.check_exit")
    @patch("switch_trial.close_reference")
    def test_windows_reference_observes_actual_file_without_assuming_cancellation(
            self, close, check, children, title, send, sleep, editor):
        editor.return_value.__enter__.return_value = self.app
        self.driver.user.GetForegroundWindow.return_value = 19
        self.driver.owner.return_value = self.app.pid
        self.app.returncode = 0

        def finish(*args):
            self.app.poll.return_value = 0
            return True

        close.side_effect = finish
        for up, step, name in [(False, "escape", "b.txt"), (True, "return-row", "a.txt")]:
            self.app.poll.return_value = None
            self.driver.title.side_effect = ["c.txt", "c.txt", name + " — privado"]
            with TemporaryDirectory() as tmp:
                root = prepare(Path(tmp) / "case")
                result = exercise(root, [Path(__file__)], "Windows", self.driver,
                                  {"QT_QPA_PLATFORM": "windows"}, "desktop", True, return_row=up)
            self.assertEqual(result["steps"][-2:], [dict(step=step, file=name), dict(step="undo", file=name)])
            self.assertNotIn("privado", str(result))
            self.driver.under_control.assert_called_with("Up" if up else "Escape")
            close.assert_called_with(self.driver, self.app, 19, name)
            children.assert_called_with(self.app.pid)
            check.assert_called_with(["child"])

    def test_only_recover_original_reference_window_before_input(self):
        self.driver.owner.return_value = self.app.pid
        self.driver.user.GetForegroundWindow.side_effect = [0, 19]
        ready_reference(self.driver, self.app, 19)
        self.driver.focus.assert_called_once_with(self.app.pid)
        self.driver.user.GetForegroundWindow.side_effect = [0, 20]
        with self.assertRaisesRegex(RuntimeError, "Cambió la ventana"):
            ready_reference(self.driver, self.app, 19)
        self.driver.reset_mock()
        self.driver.owner.return_value = 18
        with self.assertRaisesRegex(RuntimeError, "arranque"):
            ready_reference(self.driver, self.app, 19)
        self.driver.focus.assert_not_called()

    def test_control_is_not_command_on_mac(self):
        driver = Mock(KEYS=Mac.KEYS, MODS=Mac.MODS)
        Mac.control(driver, True)
        Mac.under_control(driver, "Tab")
        Mac.under_control(driver, "Escape")
        Mac.control(driver, False)
        flag = 1 << 18
        self.assertEqual(driver.send.call_args_list, [
            call(59, True, flag), call(48, True, flag), call(48, False, flag),
            call(53, True, flag), call(53, False, flag), call(59, False, 0)])
        self.assertEqual(shortcut("Darwin", "ctrl+Next"), (["cmd", "shift"], "bracketright"))

    def test_windows_keeps_control_down_across_two_batches(self):
        driver = Mock(MODS=Windows.MODS)
        Windows.control(driver, True)
        Windows.under_control(driver, "Tab")
        Windows.control(driver, False)
        self.assertEqual(driver.mock_calls, [call.send([(17, 0)]), call.press([], "Tab"), call.send([(17, 2)])])

    def test_three_editors_match_logical_states_on_both_desktops(self):
        root = Path(__file__).parent / "phase76g"
        for profile in ("xcb", "wayland"):
            for editor in ("qt", "egui", "code"):
                path = f"{profile}/{editor}.json"
                data = json.loads((root / "switch" / path).read_bytes())
                baseline = json.loads((root / "quick" / path).read_bytes())
                self.assertEqual(data["binary"], baseline["binary"])
                self.assertEqual(data["qpa"], profile)
                self.assertEqual([s["step"] for s in data["steps"]],
                                 ["C", "A", "before", "held", "released", "held-again", "cancel", "undo"])
                self.assertEqual([s["file"] for s in data["steps"]], [f"{c}.txt" for c in "cabbaaaa"])
