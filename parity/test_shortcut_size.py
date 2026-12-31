"""Geometría y conservación del foco, del filtro y del archivo en P06."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageDraw

from shortcut_size import outline, validate


def read(name):
    path = Path(__file__).parent / "phase76g" / "shortcut-size" / f"{name}.json"
    return json.loads(path.read_text("utf8"))


class ShortcutSizeTest(unittest.TestCase):
    def test_reference_and_candidate(self):
        validate(read("reference"))
        validate(read("qt"))
        with self.assertRaisesRegex(ValueError, "expand"):
            validate(read("before"))

    def test_resizing_must_keep_the_editor_and_restore_its_content(self):
        for row, key, value in [(2, "focus", False), (3, "copy", "inicio"), (4, "rect", None),
                                (5, "title", "b.txt — VRS"), (6, "copy", "")]:
            with self.subTest(row=row, key=key), self.assertRaises(ValueError):
                states = read("qt")
                states[row][key] = value
                validate(states)

    def test_outline_requires_two_horizontal_edges_and_two_sides(self):
        with TemporaryDirectory() as folder:
            shot = Path(folder) / "focus.png"
            frame = Image.new("RGB", (820, 600))
            draw = ImageDraw.Draw(frame)
            draw.rounded_rectangle((36, 80, 800, 109), radius=4, outline="#0078d4")
            frame.save(shot)
            self.assertEqual(outline(shot), [36, 80, 801, 110])
            for x, y in [(36, 94), (800, 94)]:
                missing = frame.copy()
                missing.putpixel((x, y), (0, 0, 0))
                missing.save(shot)
                self.assertIsNone(outline(shot))
            draw.line((36, 80, 800, 80), fill="black")
            frame.save(shot)
            self.assertIsNone(outline(shot))
