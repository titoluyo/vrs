import io
import unittest
from pathlib import Path

from check_state import verify_state
from keyboard_regions import report


class KeyboardRegions(unittest.TestCase):
    def test_shortcut_size_reports_use_the_correct_display(self):
        root = Path(__file__).parent / "phase76g" / "shortcut-size"
        for profile in ("x11", "wayland"):
            folder = root / profile
            actual = io.StringIO()
            report(folder / "before", folder / "after", actual, wayland=profile == "wayland")
            self.assertEqual(actual.getvalue(), (root / f"{profile}.csv").read_text("utf8"))

    def test_p06_metrics_and_recorded_input(self):
        base = Path(__file__).parent
        stage = base / "phase76g"
        after = stage / "keyboard"
        actual = io.StringIO()
        report(stage / "standalone/flow", after, actual)
        self.assertEqual(actual.getvalue(), (after / "keyboard.csv").read_text("utf8"))
        for n in range(1, 4):
            with self.subTest(control=n):
                self.assertEqual(
                    verify_state(after, base / "linux" / f"ref{n}", qt_input=True), 46
                )
