"""La línea copiada por defecto no acredita una selección con el ratón."""

import hashlib
import json
from pathlib import Path
import unittest

import mouse_words as mouse

ROOT = Path(__file__).parent / "phase76g/mouse-words"


class MouseSelectionTest(unittest.TestCase):
    def test_gestures_and_real_clipboard(self):
        report = json.loads((ROOT / "sessions.json").read_bytes())
        self.assertEqual(len(set(report["binaries"].values())), 3)
        file_hash = hashlib.sha256((mouse.TEXT + "fin\r\n" * 150).encode()).hexdigest()
        mouse.validate(mouse.reference())
        for profile in ("x11", "wayland"):
            for label in ("ref1", "ref2", "ref3", "before", "after"):
                with self.subTest(profile=profile, label=label):
                    row = report["sessions"][profile][label]
                    expected = "before" if label == "before" else "reference"
                    # Las trazas de Linux usan LF incluso si Git convierte los archivos al extraerlos.
                    trace = (ROOT / f"{expected}.json").read_text("utf8").encode()
                    self.assertEqual(row["states"], hashlib.sha256(trace).hexdigest())
                    self.assertEqual(row["file"], file_hash)
                    self.assertEqual(row["line_pixels"] > 0, label != "before")
                    if profile == "x11" and label in ("ref1", "before", "after"):
                        self.assertEqual(row["line_pixels"], mouse.line_pixels(ROOT / f"{label}.png"))

    def test_reject_character_drag_or_lost_focus(self):
        old = json.loads((ROOT / "before.json").read_bytes())
        self.assertEqual(old[-2]["clipboard"], "fé.foo")
        for key, value in (("focus", False), ("clipboard", old[-2]["clipboard"])):
            states = mouse.reference()
            states[-2][key] = value
            with self.assertRaises(ValueError):
                mouse.validate(states)
