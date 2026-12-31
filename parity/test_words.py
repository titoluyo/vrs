"""Comprueba la traza de edición y el control anterior a la corrección."""

import hashlib
import json
from pathlib import Path
import unittest

from words import TEXT, validate


def trace(name):
    path = Path(__file__).parent / "phase76g/words" / f"{name}.json"
    return json.loads(path.read_text("utf8"))


class WordTest(unittest.TestCase):
    def test_fixture_and_reference(self):
        self.assertEqual(hashlib.sha256(TEXT.encode()).hexdigest(), trace("initial")["alpha.txt"])
        states = trace("reference")
        self.assertEqual([s["key"] for s in states],
                         ["Right"] * 8 + ["Left"] * 8 + ["Delete"] * 7 + ["Undo"]
                         + ["BackSpace"] * 7 + ["Undo"])
        self.assertTrue(all(s["focus"] and s["alpha"] for s in states))
        self.assertEqual([s["value"] for s in states if s["key"] == "Undo"], [TEXT, TEXT])
        validate(states)
        with self.assertRaises(ValueError):
            validate(trace("before"))

    def test_reject_missing_steps_changed_focus_or_line_endings(self):
        with self.assertRaises(ValueError):
            validate(trace("reference")[:-1])
        for index, key, value in [(0, "focus", False), (5, "alpha", False),
                                  (8, "value", ""), (-1, "value", TEXT.replace("\r", ""))]:
            with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                states = trace("reference")
                states[index][key] = value
                validate(states)
