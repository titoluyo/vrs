"""Trazas de la posición por vista y del salto desde la barra de estado."""

import json
from pathlib import Path
import unittest

from PIL import Image
from fixture import digest
from status_position import check

ROOT = Path(__file__).with_name("phase76g") / "status"


def load(name):
    return json.loads((ROOT / name / "states.json").read_text("utf8"))


class StatusPosition(unittest.TestCase):
    def test_cancel_then_enter_returns_to_line_picker(self):
        control = load("ref1")
        for name in ("ref1", "ref2", "ref3", "qt"):
            with self.subTest(run=name):
                result = load(name)
                check(result)
                self.assertEqual(result["project"], control["project"])
                self.assertEqual(result["clipboard"], control["clipboard"])
                if name != "qt":
                    self.assertEqual(result["binary"], control["binary"])
                for step, expected in result["captures"].items():
                    path = ROOT / name / (step + ".png")
                    self.assertEqual(digest(path), expected)
                    with Image.open(path) as image:
                        self.assertEqual(image.size, (610, 32))

    def test_reject_unexpected_copy_missing_capture_and_wrong_line(self):
        for step in ("cancel", "jump"):
            sample = load("qt")
            sample["clipboard"][step] = "a"
            with self.assertRaises(ValueError):
                check(sample)
        sample = load("qt")
        del sample["captures"]["reverse"]
        with self.assertRaises(ValueError):
            check(sample)
