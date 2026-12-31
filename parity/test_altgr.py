"""Comprobar las trazas del teclado sin X11, Wine ni un teclado español."""

import json
from pathlib import Path
import unittest

from altgr import EDITED, ORIGINAL, STEPS, check

ROOT = Path(__file__).with_name("phase76g") / "altgr"


class SpanishKeyboard(unittest.TestCase):
    def test_samples(self):
        for profile in ("x11", "sway", "wine"):
            apps = ("egui", "qt") if profile == "wine" else ("egui", "qt", "code")
            for app in apps:
                with self.subTest(profile=profile, app=app):
                    paths = sorted(ROOT.glob(f"{profile}-{app}-*.json"))
                    self.assertEqual(len(paths), 3)
                    runs = [json.loads(path.read_text("utf8")) for path in paths]
                    self.assertEqual(runs, [runs[0]] * 3)
                    sample = runs[0]
                    check(sample)
                    self.assertEqual(sample["app"], app)
                    self.assertEqual(sample["profile"], profile)
                    self.assertRegex(sample["sha256"], r"^[0-9a-f]{64}$")
                    self.assertEqual(sample["saved"]["replace"], "@")
                    self.assertEqual(sample["saved"]["undo"], EDITED)
                    self.assertEqual(sample["saved"]["ctrl_alt"], EDITED + "aa")

    def test_each_save_is_observable(self):
        previous = ORIGINAL
        for _, expected in STEPS.values():
            self.assertNotEqual(previous, expected)
            previous = expected

    def test_reject_stale_bytes_lost_selection_eol_change_and_crash(self):
        data = {name: expected for name, (_, expected) in STEPS.items()}
        for name, wrong in (("ascii", ORIGINAL), ("alt", "2a"),
                            ("ctrl_alt", "2Eaa"), ("undo", EDITED.replace("\r", ""))):
            with self.subTest(step=name), self.assertRaises(ValueError):
                check(dict(saved={**data, name: wrong}, exit=0))
        with self.assertRaises(ValueError):
            check(dict(saved=data, exit=1))
