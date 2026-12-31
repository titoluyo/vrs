import io
import unittest
from pathlib import Path

from check_state import verify_state
from keyboard_regions import report


class KeyboardRegions(unittest.TestCase):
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
