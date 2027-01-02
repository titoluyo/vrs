"""Perfil de medición de Windows 11 aislado y controles de procedencia."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from growth_report import report
from growth_windows import Frame, run
from memory_growth import open_target
from memory_notices import notices
from save_receipt import FIELDS, INPUT, verify

ROOT = Path(__file__).parent / "phase76g/save-trial"


class WindowsGrowthTests(unittest.TestCase):
    def test_frame_requires_the_same_window_and_pid(self):
        frame = Frame.__new__(Frame)
        frame.user = Mock()
        frame.user.GetForegroundWindow.return_value = 81
        frame.owner = Mock(return_value=37)
        frame.gui = Mock()
        frame.gui.GetWindowRect.return_value = (-20, 40, 940, 680)
        with patch.dict("sys.modules", win32con=Mock(SWP_NOMOVE=2, SWP_NOZORDER=4, SWP_NOACTIVATE=16)):
            frame.resize(37)
        frame.gui.SetWindowPos.assert_called_once_with(81, 0, 0, 0, 960, 640, 22)
        self.assertEqual(frame.size(37), (960, 640))
        with self.assertRaises(RuntimeError):
            frame.size(42)
        frame.user.GetForegroundWindow.return_value = 82
        with self.assertRaises(RuntimeError):
            frame.size(37)

    @patch.dict("os.environ", RUNNER_ENVIRONMENT="github-hosted", RUNNER_OS="Windows")
    def test_no_default_desktop(self):
        with self.assertRaisesRegex(RuntimeError, "privado"):
            run(None, None, None, None)

    @patch("memory_growth.sleep")
    @patch("memory_growth.subprocess.run")
    def test_verify_clipboard_before_copying(self, seed, sleep):
        driver, app = Mock(), Mock(pid=37)
        app.poll.return_value = None
        driver.clipboard.side_effect = ["z", "VRS", "z"]
        driver.title.side_effect = ["a.txt", "z.txt"]
        with self.assertRaisesRegex(RuntimeError, "portapapeles"):
            open_target(driver, app, "Windows")
        self.assertNotIn("Return", [c.args[1] for c in driver.press.call_args_list])
        open_target(driver, app, "Windows")
        self.assertEqual(seed.call_count, 2)
        self.assertEqual(driver.press.call_args.args, ([], "Return"))

    def test_require_480_readings_from_isolated_windows(self):
        host = json.loads((ROOT / "windows-11-arm.json").read_bytes())
        job = {k: host[k] for k in FIELDS}
        data = json.loads((ROOT / "memory/growth/xcb-checked.json").read_bytes())
        data.update(qpa="windows", arch="x86_64", isolated_desktop=True,
                    software_graphics=True, index=host["index"])
        messages = [INPUT, "Dos pares idénticos y arranque de Qt 6.8.2 · SHA-256 de packages.json "
                    + host["index"], *notices(data)]
        notes = [dict(annotation_level="notice", message=m) for m in messages]
        saved = data | job
        verify(saved, job, notes)
        for change in (dict(labels=["windows-latest"]), dict(isolated_desktop=False),
                       dict(software_graphics=False), dict(query_verified=False), dict(arch="arm64")):
            with self.assertRaises(ValueError):
                list(report(saved | change))
        saved["rows"][-1]["after"]["rss_kib"][-1] += 1
        with self.assertRaises(ValueError):
            verify(saved, job, notes)
