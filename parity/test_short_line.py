"""Verificar el resultado de guardar y reabrir la misma línea corta."""

import json
from pathlib import Path
import unittest

from short_line import compare_frames

ROOT = Path(__file__).parent / "phase76g/hscroll"


class ShortLineTest(unittest.TestCase):
    def test_only_the_control_keeps_the_horizontal_bar(self):
        hashes = set()
        for trial, bounds, count in (("before", [53, 754, 979, 768], 926 * 14),
                                     ("after", None, 0)):
            report = json.loads((ROOT / trial / "report.json").read_bytes())
            hashes.add(report["binary"])
            for profile in ("x11", "wayland"):
                with self.subTest(trial=trial, profile=profile):
                    result = compare_frames(ROOT / trial / profile)
                    self.assertEqual(result, report[profile])
                    self.assertEqual(result, {"bounds": bounds, "different_pixels": count})
        self.assertEqual(len(hashes), 2)
