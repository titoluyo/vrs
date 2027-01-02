from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from save_trial import close_reference, mac_selection, selection_ready, measure, pair, saved, send, wait_title


class SaveTrialTests(unittest.TestCase):
    def test_no_input_without_focus_or_after_exit(self):
        driver = Mock()
        app = Mock(pid=22)
        for status, focus in ((None, False), (0, True)):
            app.poll.return_value = status
            driver.focused.return_value = focus
            with self.assertRaises(RuntimeError):
                send(driver, app, "Windows", "x")
        driver.press.assert_not_called()

    def test_wait_checks_contents_even_at_matching_size(self):
        path = Mock()
        path.stat.return_value.st_size = 3
        path.read_bytes.side_effect = [PermissionError(), b"xyz", b"abc"]
        app = Mock()
        app.poll.return_value = None
        with patch("save_trial.sleep"):
            saved(app, path, b"abc")
        self.assertEqual(path.read_bytes.call_count, 3)
        app.poll.return_value = 0
        with self.assertRaises(RuntimeError):
            saved(app, path, b"abc")

    def test_reuse_of_one_profile_in_both_processes(self):
        base = Path("case")
        with patch("save_trial.measure", return_value={}) as observed:
            rows = pair(None, "Windows", None, "code", Path("Code.exe"), base,
                        b"short", {}, None)
        self.assertEqual(rows, [{"profile": "new"}, {"profile": "reuse"}])
        first, second = observed.call_args_list
        self.assertEqual(first, second)
        self.assertIn("--user-data-dir=" + str(base / "profile"), first.args[3])
        self.assertNotIn("--no-sandbox", first.args[3])

    def test_private_reference_closes_the_original_window_without_typing(self):
        driver = Mock()
        app = Mock(pid=12)
        app.poll.return_value = None
        driver.owner.return_value = 12
        driver.user.GetForegroundWindow.return_value = 999
        gui = Mock()
        gui.GetWindowText.return_value = "a.txt - Visual Studio Code"
        with patch.dict("sys.modules", win32gui=gui, win32con=Mock(WM_CLOSE=16)):
            self.assertFalse(close_reference(driver, app, 20, "a.txt"))
            gui.PostMessage.assert_called_once_with(20, 16, 0, 0)
            gui.PostMessage.reset_mock()
            for status, owner, title in [(0, 12, "a.txt"), (None, 13, "a.txt"), (None, 12, "b.txt")]:
                app.poll.return_value = status
                driver.owner.return_value = owner
                gui.GetWindowText.return_value = title
                with self.assertRaises(RuntimeError):
                    close_reference(driver, app, 20, "a.txt")
            gui.PostMessage.assert_not_called()
            driver.press.assert_not_called()

    def test_mac_requires_a_fresh_selection_in_a_disposable_session(self):
        app = Mock(pid=11)
        app.poll.return_value = None
        driver = Mock()
        driver.focused.return_value = True
        driver.clipboard.side_effect = ["VRS", "0"]
        with patch.dict("os.environ", RUNNER_ENVIRONMENT="self-hosted"):
            with self.assertRaises(RuntimeError):
                selection_ready(driver, app, True, "Darwin")
            driver.press.assert_not_called()
        with (patch.dict("os.environ", RUNNER_ENVIRONMENT="github-hosted"),
              patch("save_trial.sleep"), patch("save_trial.subprocess.run") as clear):
            self.assertEqual(selection_ready(driver, app, True, "Darwin"), 2)
            self.assertEqual(clear.call_count, 2)
            driver.press.assert_called_with([], "Left")
            driver.clipboard.side_effect = ["VRS"] * 3
            with self.assertRaises(TimeoutError):
                selection_ready(driver, app, False, "Darwin")

    def test_mac_checks_selection_again_after_startup(self):
        app = Mock(pid=22)
        app.poll.return_value = None
        driver = Mock()
        driver.focused.return_value = True
        with patch("save_trial.sleep"), patch("save_trial.selection_ready", side_effect=[1, 2]):
            self.assertEqual(mac_selection(driver, app, True), {"selection_attempts": 1, "repeat_attempts": 2})
        self.assertEqual([call.args for call in driver.press.call_args_list], [([], "Escape"), (["cmd"], "1")])
        driver.reset_mock()
        with patch("save_trial.sleep"), patch("save_trial.selection_ready", side_effect=[1, TimeoutError()]):
            with self.assertRaises(TimeoutError):
                mac_selection(driver, app, False)
        driver.press.assert_not_called()

    def test_wait_for_document_state_with_focus(self):
        app = Mock(pid=32)
        app.poll.return_value = None
        driver = Mock()
        driver.focused.return_value = True
        driver.title.side_effect = ["a.txt", "*b.txt", "● a.txt", "*a.txt", "a.txt"]
        with patch("native_input.time.sleep"):
            wait_title(driver, app, "a.txt", True)
            wait_title(driver, app, "a.txt", False)
        self.assertEqual(driver.title.call_count, 5)
        driver.focused.return_value = False
        with self.assertRaises(RuntimeError):
            wait_title(driver, app, "a.txt", True)
        driver.press.assert_not_called()

    def test_timeout_reports_the_step_without_file_contents(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            (base / "project").mkdir()
            app = Mock(pid=11)
            app.poll.return_value = None
            driver = Mock()
            driver.title.return_value = "a.txt"
            driver.focused.return_value = True
            tree = Mock()
            with (patch("save_trial.sleep"), patch("save_trial.editor", return_value=nullcontext(app)),
                  patch("save_trial.saved", side_effect=TimeoutError("sin guardar"))):
                with self.assertRaises(TimeoutError) as raised:
                    pair(driver, "Linux", None, "code", Path("code"), base, b"contenido", {}, Mock(return_value=tree))
            self.assertEqual(str(raised.exception), "code · new · Guardado de x · original · 9 bytes")
            tree.stop.assert_called_once()

    def test_close_must_preserve_final_bytes(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "a.txt"
            app = Mock(pid=11, returncode=0)
            app.poll.return_value = None
            driver = Mock()
            driver.title.return_value = "a.txt"
            driver.focused.return_value = True
            tree = Mock(peak=30, count=2, max_gap=0.05)
            tree.idle.return_value = 0
            writes = iter((b"xa", b"a", b"za"))

            def press(mods, key):
                if key == "s":
                    path.write_bytes(next(writes))
                if key == "w":
                    app.poll.return_value = 0
                    path.write_bytes(b"bad")

            driver.press.side_effect = press
            with patch("save_trial.sleep"), patch("save_trial.editor", return_value=nullcontext(app)):
                with self.assertRaisesRegex(RuntimeError, "Cierre"):
                    measure(driver, "Windows", None, ["editor"], path.parent, {},
                            path, b"a", Mock(return_value=tree))
            self.assertEqual(driver.focused.call_count, 9)
            tree.stop.assert_called_once()
