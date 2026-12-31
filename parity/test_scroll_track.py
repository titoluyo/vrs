"""P05. El gesto debe conservar la selección y llegar a la línea de referencia."""

import json
from pathlib import Path
import unittest

from scroll_track import validate


def read(name):
    folder = Path(__file__).parent / "phase76g/scroll/track"
    return json.loads((folder / f"{name}.json").read_text("utf8"))


class ScrollTrackTest(unittest.TestCase):
    def test_jump_and_drag(self):
        validate(read("ref"))
        validate(read("after"))
        with self.assertRaisesRegex(ValueError, "middle"):
            validate(read("before"))
        with self.assertRaisesRegex(ValueError, "thumb"):
            validate(read("margin"))

    def test_gesture_preserves_focus_file_and_selection(self):
        for key, value in (("focus", False), ("title", "b.txt — VRS"), ("selection", "")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "hold"):
                states = read("after")
                states[2][key] = value
                validate(states)

    def test_requires_return_to_first_line(self):
        with self.assertRaises(ValueError):
            validate(read("after")[:-1])
