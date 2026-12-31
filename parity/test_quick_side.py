"""Ctrl+1 y Ctrl+2 deben recuperar archivos de grupos distintos."""

from pathlib import Path
import unittest
from unittest.mock import patch

from quick_regions import measure
from quick_side import EXPECTED, SAMPLES, validate


class QuickSideTest(unittest.TestCase):
    def setUp(self):
        self.states = [
            dict(step=step, title=name + " — VRS", focus=True, clipboard=SAMPLES[name])
            for step, name in EXPECTED.items()
        ]

    def test_visible_file_is_not_enough_without_both_groups(self):
        validate(self.states)
        self.states[2].update(title="bravo.txt — VRS", clipboard="teclado")
        with self.assertRaisesRegex(ValueError, "left"):
            validate(self.states)

    def test_close_must_reveal_previous_right_tab_with_focus(self):
        for field, value in (("focus", False), ("clipboard", "origen"), ("title", "alpha.txt")):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "close"):
                validate([*self.states[:4], {**self.states[4], field: value}, *self.states[5:]])

    def test_check_last_group_even_if_all_prior_steps_pass(self):
        with self.assertRaises(ValueError):
            validate(self.states[:-1])

    @patch("quick_regions.read")
    def test_measure_rejects_incomplete_control_before_reading_images(self, read):
        read.side_effect = [{}] * 6 + [self.states, self.states, self.states, self.states[:-1]]
        with self.assertRaises(ValueError):
            next(measure(Path("old"), Path("new"), list(map(Path, "abc")), side=True))
