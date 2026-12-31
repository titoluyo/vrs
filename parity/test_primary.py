"""Comprobar la identidad del editor y el cambio de lado en los perfiles de Linux."""

import json
from pathlib import Path
import unittest

from primary import STEPS, validate


class PrimaryTest(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "phase76g/primary/sessions.json"
        self.runs = json.loads(path.read_bytes())

    def test_both_profiles_and_three_controls(self):
        for profile in ("x11", "wayland"):
            runs = self.runs[profile]
            self.assertEqual(set(runs), {"ref1", "ref2", "ref3", "qt"})
            for name, states in runs.items():
                with self.subTest(profile=profile, name=name):
                    validate(states)

    def test_restart_remembers_the_profile_on_both_backends(self):
        path = Path(__file__).parent / "phase76g/primary/restart.json"
        samples = json.loads(path.read_bytes())
        expected = [
            ("first", "initial", "left"), ("first", "changed", "right"),
            ("second", "initial", "right"), ("second", "changed", "left"),
            ("third", "initial", "left"),
        ]
        for profile in ("x11", "wayland"):
            runs = samples[profile]
            self.assertEqual(set(runs), {"ref1", "ref2", "ref3", "qt"})
            for name, states in runs.items():
                with self.subTest(profile=profile, name=name):
                    for record, step in zip(states, expected, strict=True):
                        self.assertEqual((record["project"], record["step"], record["side"]), step)
                        self.assertEqual(record["colors"], [[c] * 3 for c in STEPS[step[2]]])
                        self.assertRegex(record["png"], "^[0-9a-f]{64}$")

    def test_reject_wrong_side_focus_selection_or_file(self):
        states = self.runs["x11"]["qt"]
        for field, value in (("colors", states[0]["colors"]), ("focus", False),
                             ("clipboard", "002"), ("title", "b.txt — VRS")):
            changed = [states[0], {**states[1], field: value}, *states[2:]]
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(changed)
        with self.assertRaises(ValueError):
            validate(states[:-1])
