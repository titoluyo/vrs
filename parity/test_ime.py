"""Resultados del motor IBus Cangjie 5. No necesita IBus en CI."""

import json
from pathlib import Path
import unittest

from PIL import Image

from compare import difference
from ime import ENGINE, ORIGINAL

ROOT = Path(__file__).with_name("phase76g") / "ime"
PROFILES = ("code", "before", "qt", "wayland")


class TestInputMethod(unittest.TestCase):
    def test_saved_text(self):
        hashes = {}
        suffix = ORIGINAL.removeprefix("foo")
        for profile in PROFILES:
            for n in (1, 2, 3):
                with self.subTest(profile=profile, n=n):
                    meta = json.loads(
                        (ROOT / f"{profile}-{n}/run.json").read_text("utf8")
                    )
                    self.assertEqual(meta["engine"], ENGINE)
                    self.assertEqual(meta["app"], "code" if profile == "code" else "qt")
                    self.assertEqual(
                        meta["profile"], "wayland" if profile == "wayland" else "x11"
                    )
                    self.assertEqual(
                        meta["binary"], hashes.setdefault(profile, meta["binary"])
                    )
                    self.assertEqual(
                        meta["steps"],
                        [
                            dict(step="selected", file=ORIGINAL),
                            dict(step="candidates", file=ORIGINAL),
                            dict(
                                step="cancel",
                                file=suffix if profile == "code" else ORIGINAL,
                            ),
                            dict(step="commit", file="曰" + suffix),
                            dict(step="undo", file=ORIGINAL),
                        ],
                    )
        self.assertEqual(hashes["qt"], hashes["wayland"])
        self.assertEqual(len(set(hashes.values())), 3)

    def test_preview_preserves_suffix(self):
        for profile in PROFILES:
            for n in (1, 2, 3):
                with self.subTest(profile=profile, n=n):
                    folder = ROOT / f"{profile}-{n}"

                    def crop(name, rect):
                        with Image.open(folder / f"{name}.png") as image:
                            self.assertEqual(image.size, (500, 360))
                            return image.convert("RGB").crop(rect)

                    suffix = (141, 92, 231, 107)
                    changed = difference(
                        crop("candidates", suffix), crop("commit", suffix)
                    )
                    self.assertEqual(
                        changed,
                        round(100 * 816 / 1350, 5) if profile == "before" else 0,
                    )
                    line = (117, 92, 240, 107)
                    canceled = difference(crop("selected", line), crop("cancel", line))
                    self.assertEqual(canceled == 0, profile != "code")
                    left, top = {"before": (162, 110), "qt": (137, 110)}.get(
                        profile, (0, 0)
                    )
                    panel = crop("candidates", (left, top, left + 106, top + 229))
                    counts = {color: n for n, color in panel.getcolors(106 * 229)}
                    self.assertEqual(counts[(246, 245, 244)], 21892)
