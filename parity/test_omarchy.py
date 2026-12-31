"""Verificar los resultados de Hyprland sin abrir ventanas."""

import json
from pathlib import Path
import unittest

from steady_report import check

ROOT = Path(__file__).parent / "phase76g/omarchy"


def load(name):
    return json.loads((ROOT / name).read_bytes())


class OmarchyTests(unittest.TestCase):
    def test_steady_series(self):
        data = load("steady.json")
        check(data)
        self.assertEqual({(r["qpa"], r["scale"]) for r in data["rows"]}, {("wayland", 1.25)})
        self.assertEqual({r["scale"] for r in load("avance.json")["rows"]}, {1.25})

    def test_monitor_round_trip(self):
        rows = [json.loads(line) for line in (ROOT / "monitores.jsonl").read_text("utf8").splitlines()]
        self.assertEqual([(r["screen"], r["scale"]) for r in rows], [("A", 1.25), ("B", 1), ("A", 1.25)])
        self.assertFalse(any(r["mixedErrors"] or r["offsetErrors"] for r in rows))

    def test_recovery_restores_bytes(self):
        for profile in load("recuperacion.json").values():
            for steps in profile.values():
                self.assertEqual([s["product"] for s in steps], ["vrs-qt", "vrs-desktop", "vrs-qt"])
                self.assertFalse(any(s["exit_code"] for s in steps))
                self.assertTrue(all(a["after"] == b["before"] for a, b in zip(steps, steps[1:])))
            self.assertEqual(profile["recovery"][0]["after"], profile["recovery"][-1]["after"])
            self.assertEqual(profile["clipboard"][0]["before"], profile["clipboard"][-1]["after"])
