import unittest
from pathlib import Path

from check_line_numbers import measure


BASE = Path(__file__).resolve().parent


class LineNumbers(unittest.TestCase):
    def test_reference_units_do_not_shift_with_the_tens_digit(self):
        for root in (BASE / "linux", BASE / "phase76g/sway"):
            for sample in range(1, 4):
                with self.subTest(root=root, sample=sample):
                    self.assertEqual(measure(root / f"ref{sample}"), [0] * 8)

    def test_detects_the_previous_integer_rounding(self):
        differences = measure(BASE / "phase76g/standalone/flow")
        self.assertTrue(all(differences))
