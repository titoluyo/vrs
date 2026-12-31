"""Resultados del motor IBus Cangjie 5. No necesita IBus en CI."""

import hashlib
import json
from pathlib import Path
import unittest

from PIL import Image

from compare import difference
from ime import ENGINE, ORIGINAL, verify_scrolled

ROOT = Path(__file__).with_name("phase76g") / "ime"
PROFILES = ("code", "before", "qt", "wayland")


class TestInputMethod(unittest.TestCase):
    def test_composition_after_scrolling(self):
        reports = json.loads((ROOT.parent / "ime-scroll/vertical.json").read_bytes())
        self.assertEqual(set(reports), {"before", "beforewayland", "qt", "wayland", "code"})
        original = ORIGINAL + "".join(f"{i:03} texto\r\n" for i in range(3, 201))
        suffix = original.removeprefix("foo")
        for name, report in reports.items():
            with self.subTest(name=name):
                control = name.startswith("before")
                self.assertEqual(report["app"], "code" if name == "code" else "qt")
                self.assertEqual(report["profile"], "wayland" if name.endswith("wayland") else "x11")
                self.assertEqual(report["engine"], ENGINE)
                expected = dict.fromkeys(
                    ("selected", "scrolled", "candidates", "cancel", "again", "undo"), original
                )
                if name == "code":
                    expected["cancel"] = suffix
                expected["commit"] = "曰" + suffix
                self.assertEqual(report["files"], {
                    step: hashlib.sha256(value.encode()).hexdigest() for step, value in expected.items()
                })
                self.assertEqual(len(report["measurements"]), 1 if control else 3)
                for metrics in report["measurements"]:
                    sample = dict(report, difference_percent=metrics)
                    if control:
                        with self.assertRaisesRegex(ValueError, "fila de composición"):
                            verify_scrolled(sample)
                    else:
                        verify_scrolled(sample)
        self.assertEqual(reports["qt"]["binary"], reports["wayland"]["binary"])
        self.assertEqual(reports["before"]["binary"], reports["beforewayland"]["binary"])
        self.assertNotEqual(reports["qt"]["binary"], reports["before"]["binary"])

    def test_scrolled_checks_both_gestures_and_cancel(self):
        valid = dict(scroll=18, again=18, candidate=0, suffix=0, cancel=0)
        for name in valid:
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify_scrolled(dict(app="qt", difference_percent={**valid, name: 0 if valid[name] else 1}))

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
