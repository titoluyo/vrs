"""Validación de la alternancia, la selección y los controles de P01."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from secondary import validate

ROOT = Path(__file__).parent / "phase76g/secondary"


class SecondaryTest(unittest.TestCase):
    def setUp(self):
        self.runs = json.loads((ROOT / "sessions.json").read_bytes())

    def test_reference_and_qt_preserve_selection_on_both_desktops(self):
        for system in ("x11", "wayland"):
            profile = self.runs[system]
            refs = [name for name in profile if name.startswith("ref")]
            self.assertEqual(len(refs), 3)
            for run in [*refs, "qt"]:
                app = "code" if run in refs else "qt"
                states = self.runs["states"][app]
                validate(states)
                trace = (json.dumps(states, indent=2) + "\n").encode()
                self.assertEqual(profile[run]["trace"], sha256(trace).hexdigest())
            for run, name in [("ref1", "code"), ("old", "old"), ("qt", "qt")]:
                png = ROOT / f"{system}-{name}.png"
                self.assertEqual(profile[run]["hide"], sha256(png.read_bytes()).hexdigest())

    def test_visible_bar_or_unconfirmed_copy_fail_even_when_the_title_matches(self):
        for states in [self.runs["states"]["old"], json.loads((ROOT / "wayland-ref3.json").read_bytes())]:
            with self.assertRaises(ValueError):
                validate(states)
        states = self.runs["states"]["qt"]
        for change in [dict(focus=False), dict(visible=True), dict(color=[22] * 3),
                       dict(clipboard="BASE"), dict(title="b.txt — VRS")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate([states[0], {**states[1], **change}, *states[2:]])

    def test_reader_announces_the_two_states_in_order(self):
        reports = json.loads((ROOT / "orca.json").read_bytes())
        self.assertEqual(len(reports), 3)
        for report in reports:
            self.assertEqual(report["speech"], ["Barra lateral secundaria oculta",
                                                "Barra lateral secundaria visible"])
            self.assertEqual(report["panels"], reports[0]["panels"])
            self.assertEqual(report["tabs"], reports[0]["tabs"])
