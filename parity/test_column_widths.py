"""P01. Comprobar la sonda de anchuras con la referencia y ambas versiones."""

import json
from pathlib import Path
import unittest

from column_widths import edges, validate


def read(name):
    path = Path(__file__).parent / "phase76g" / "columns" / f"{name}.json"
    return json.loads(path.read_text("utf8"))


class ColumnWidthsTest(unittest.TestCase):
    def test_resize_after_drag(self):
        validate(read("ref"))
        validate(read("after"))
        with self.assertRaisesRegex(ValueError, "wide"):
            validate(read("before"))

    def test_requires_focus_file_and_selection(self):
        for key, value in (("focus", False), ("title", "b.txt — VRS"), ("copy", "")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                states = read("after")
                states[-1][key] = value
                validate(states)

    def test_recorded_edges_match_screenshots(self):
        root = Path(__file__).parent / "phase76g" / "columns"
        for profile in ("x11", "wayland"):
            for name in ("ref", "before", "after"):
                with self.subTest(profile=profile, name=name):
                    shot = root / profile / f"{name}.png"
                    narrow = next(s for s in read(name) if s["step"] == "narrow")
                    self.assertEqual(list(edges(shot)), narrow["edges"])

    def test_measurement_on_standard_reference_without_drag(self):
        path = Path(__file__).parent / "linux" / "ref1" / "P01"
        self.assertEqual(edges(path / "820.png"), (820, 305, 519))
        self.assertEqual(edges(path / "1280.png"), (1280, 305, 979))
