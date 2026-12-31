"""Señales del botón de cierre y cambios pendientes en una pestaña inactiva."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

from PIL import Image, ImageChops

from compare import difference
from fixture import digest
from tab_hover import STEPS, check_indicator, validate

ROOT = Path(__file__).parent / "phase76g/tab-hover"


class TabHoverTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "sessions.json").read_bytes())

    def test_closing_b_preserves_d_and_undo_on_a(self):
        for app in ("code", "old", "qt"):
            states = self.data["states"][app]
            validate(states)
            self.assertEqual([s["clipboard"] for s in states if "clipboard" in s], ["d", "xa", "a"])
            trace = (json.dumps(states, indent=2) + "\n").encode()
            for profile in ("x11", "wayland"):
                for key in (("ref1", "ref2", "ref3") if app == "code" else (app,)):
                    self.assertEqual(self.data[profile][key]["trace"], sha256(trace).hexdigest())

    def test_wrong_document_focus_or_content_fails(self):
        states = self.data["states"]["qt"]
        for change in (dict(title="b.txt - VRS"), dict(focus=False), dict(clipboard="a")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate([*states[:-2], {**states[-2], **change}, states[-1]])
        with self.assertRaises(ValueError):
            validate(states[:-1])

    def test_inactive_close_and_dirty_dot(self):
        for profile in ("x11", "wayland"):
            for suffix in ("csv", "png"):
                self.assertEqual(self.data[profile][suffix], digest(ROOT / f"{profile}.{suffix}"))
            with (ROOT / f"{profile}.csv").open(encoding="utf8") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual([r["state"] for r in rows], list(STEPS))
            with Image.open(ROOT / f"{profile}.png") as image:
                self.assertEqual(image.size, (4 * 264, 32 * len(STEPS)))
                for i, row in enumerate(rows):
                    ref, old, qt, diff = [
                        image.crop((x, i * 32, x + 264, (i + 1) * 32))
                        for x in range(0, image.width, 264)
                    ]
                    step = row["state"]
                    check_indicator(step, ref)
                    check_indicator(step, qt)
                    if step == "label":
                        with self.assertRaisesRegex(ValueError, "label"):
                            check_indicator(step, old)
                    self.assertEqual(difference(old, ref), float(row["before_pct"]))
                    self.assertEqual(difference(qt, ref), float(row["after_pct"]))
                    self.assertEqual(diff, ImageChops.difference(qt, ref))
