"""El portapapeles no detecta una marca ausente ni un punto que permanece al deseleccionar."""

import hashlib
import json
from pathlib import Path
import unittest

import selected_spaces as spaces

ROOT = Path(__file__).parent / "phase76g/selected-spaces"


class SelectionSpacesTest(unittest.TestCase):
    def test_marks_follow_selection(self):
        spaces.validate_marks(ROOT)
        self.assertTrue(spaces.continuous(ROOT / "ref1.png"))
        self.assertFalse(spaces.continuous(ROOT / "before.png"))
        self.assertEqual(spaces.marks(ROOT / "all.png"), spaces.marks(ROOT / "ref1.png"))
        self.assertEqual([sum(group) for group in spaces.marks(ROOT / "before.png")], [0, 0])
        self.assertEqual([sum(group) for group in spaces.marks(ROOT / "partial.png")], [3, 0])

    def test_clipboard_focus_and_disk(self):
        trace = (ROOT / "states.json").read_text("utf8")
        states = json.loads(trace)
        spaces.validate(states)
        report = json.loads((ROOT / "sessions.json").read_bytes())
        self.assertEqual(len(set(report["binaries"].values())), 3)
        for profile in ("x11", "wayland"):
            for label in ("ref1", "ref2", "ref3", "before", "after"):
                with self.subTest(profile=profile, label=label):
                    row = report["profiles"][profile][label]
                    self.assertEqual(row["file"], hashlib.sha256(spaces.TEXT.encode()).hexdigest())
                    self.assertEqual(row["states"], hashlib.sha256(trace.encode()).hexdigest())
                    for key, counts in spaces.EXPECTED.items():
                        self.assertEqual(row["counts"][key], [0, 0] if label == "before" else list(counts))
        states[2]["clipboard"] = spaces.TEXT.expandtabs()
        with self.assertRaises(ValueError):
            spaces.validate(states)
