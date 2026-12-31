"""Evidencia del foco al alternar el editor y la barra lateral en P06."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

import selection_focus as probe

ROOT = Path(__file__).parent / "phase76g" / "selection-focus"


class SelectionFocusTest(unittest.TestCase):
    def test_selection_survives_both_round_trips(self):
        trace = (ROOT / "states.json").read_text("utf8")
        states = json.loads(trace)
        probe.validate(states)
        report = json.loads((ROOT / "sessions.json").read_bytes())
        self.assertEqual(len(set(report["binaries"].values())), 3)
        for profile in ("x11", "wayland"):
            runs = report["profiles"][profile]
            for label in ("ref1", "ref2", "ref3", "old", "qt", "checked"):
                with self.subTest(profile=profile, label=label):
                    self.assertEqual(runs[label]["trace"], sha256(trace.encode()).hexdigest())
                    colors = {step: [rgb] * 4 for step, rgb in runs[label]["background"].items()}
                    if label == "old":
                        with self.assertRaisesRegex(ValueError, "extensions"):
                            probe.validate_backgrounds(colors)
                    else:
                        probe.validate_backgrounds(colors)
        states[-1]["clipboard"] = "BASE"
        with self.assertRaisesRegex(ValueError, "back"):
            probe.validate(states)

    def test_all_rows_follow_keyboard_focus(self):
        inactive = probe.backgrounds(ROOT / "qt-extensions.png")
        active = probe.backgrounds(ROOT / "qt-return.png")
        self.assertEqual(inactive, ["#3a3d41"] * 4)
        self.assertEqual(active, ["#264f78"] * 4)
        self.assertEqual(probe.backgrounds(ROOT / "old-extensions.png"), active)
        colors = {step: inactive if step in probe.SIDE else active for step, _ in probe.STEPS}
        probe.validate_backgrounds(colors)
        colors["explorer"] = inactive[:3] + active[3:]
        with self.assertRaisesRegex(ValueError, "explorer"):
            probe.validate_backgrounds(colors)
