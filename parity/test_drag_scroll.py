"""Contrastar los gestos registrados sin depender del ritmo del temporizador de CI."""

import json
from pathlib import Path
import unittest

from drag_scroll import validate


def report():
    return json.loads((Path(__file__).parent / "phase76g/mouse-words/drag.json").read_bytes())


class DragScrollTest(unittest.TestCase):
    def test_control_and_three_references_per_profile(self):
        data = report()
        self.assertEqual(len(set(data["binaries"].values())), 4)
        for profile, runs in (("x11", (1, 2, 4)), ("wayland", (1, 2, 3))):
            cases = data["profiles"][profile]
            with self.subTest(profile=profile):
                candidates = [f"{build}{n}" for build in ("interval32-", "after") for n in (1, 2, 3)]
                for name in [f"ref{n}" for n in runs] + candidates:
                    validate(cases[name])
                with self.assertRaisesRegex(ValueError, "vertical"):
                    validate(cases["before"])
                with self.assertRaisesRegex(ValueError, "horizontal"):
                    validate(cases["after1"][:2] + cases["before"][2:])

    def test_line_copy_is_not_proof_of_dragging(self):
        # Con la selección vacía, Ctrl+C también puede copiar la primera fila entera.
        with self.assertRaisesRegex(ValueError, "vertical"):
            validate(report()["profiles"]["x11"]["ref3"])

    def test_keep_anchor_focus_and_order(self):
        for key, value in (("prefix", False), ("focus", False), ("edge", "down"), ("breaks", 1)):
            with self.subTest(key=key):
                states = report()["profiles"]["wayland"]["after1"]
                states[-1][key] = value
                with self.assertRaises(ValueError):
                    validate(states)
