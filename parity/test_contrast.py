"""Contraste observado dentro de la primera línea del proyecto de prueba."""

import hashlib
import json
from pathlib import Path
import unittest
from PIL import Image, ImageChops

from contrast import LINE, THEME

ROOT = Path(__file__).parent / "phase76g" / "contrast"


def luminance(rgb):
    def channel(value):
        v = value / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = map(channel, rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def sample(image):
    # Interior de la línea. Excluir el cursor y los bordes de la fila.
    area = image.crop((77, 7, 298, 19))
    colors = sorted(area.getcolors(area.width * area.height), reverse=True)
    (_, bg), (_, fg) = colors[:2]
    dark, light = sorted(map(luminance, (bg, fg)))
    return bg, fg, round((light + 0.05) / (dark + 0.05), 2)


class TestContrast(unittest.TestCase):
    def test_same_palette_and_file(self):
        hashes = {}
        theme = {
            p.name: hashlib.sha256(p.read_text("utf8").encode("utf8")).hexdigest()
            for p in THEME.glob("*.json")
        }
        content = (LINE + "\r\nOtra línea\r\n").encode()
        for app in ("code", "before", "qt"):
            for n in range(1, 4):
                meta = json.loads((ROOT / f"{app}-{n}/run.json").read_text("utf8"))
                self.assertEqual(meta["theme"], theme)
                self.assertEqual(meta["text"], LINE)
                self.assertEqual(meta["file"], hashlib.sha256(content).hexdigest())
                self.assertEqual(hashes.setdefault(app, meta["binary"]), meta["binary"])
        self.assertEqual(len(set(hashes.values())), 3)

    def test_selected_colors(self):
        for step in ("line", "active", "split", "restored"):
            reference = {}
            for app in ("code", "before", "qt"):
                for n in range(1, 4):
                    with self.subTest(step=step, app=app, n=n):
                        with Image.open(ROOT / f"{app}-{n}/{step}.png") as image:
                            self.assertEqual(image.size, (1100, 64))
                            rgb = image.convert("RGB")
                        frame = rgb.crop((0, 1, 1100, 64))
                        self.assertIsNone(
                            ImageChops.difference(
                                frame, reference.setdefault(app, frame)
                            ).getbbox()
                        )
                        value = sample(rgb)
                        if app == "before":
                            if step != "line":
                                self.assertLess(value[2], 2)
                        else:
                            self.assertEqual(
                                value, reference.setdefault("colors", value)
                            )
                            self.assertGreater(value[2], 7)
