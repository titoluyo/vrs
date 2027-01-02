"""Reproducir las entradas históricas sin enviar teclas ni abrir ventanas."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from compare import events, trace
from scenarios import CASES, play
from x11 import LinuxScenario

ROOT = Path(__file__).parent


class ScenarioTests(unittest.TestCase):
    def test_unknown_profiles_stop_before_input(self):
        ui = Mock()
        for case, app in (("P07", "code"), ("P01", "unknown")):
            with self.assertRaises(ValueError):
                play(case, app, ui)
        self.assertFalse(ui.mock_calls)

    @patch("x11.sleep")
    @patch("x11.xd")
    def test_preserves_recorded_steps_and_events(self, xd, sleep):
        sway = ROOT / "phase76g/sway"
        profiles = [(ROOT / "linux", "phase7/glow", "phase76e/x11"), (sway, "phase76g/sway/egui", "phase76g/sway/qt")]
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            for refs, egui, qt in profiles:
                runs = [("vrs", ROOT / egui), ("qt", ROOT / qt)]
                runs.extend(("code", refs / f"ref{n}") for n in range(1, 4))
                for app, directory in runs:
                    with self.subTest(directory=directory):
                        count = 0
                        for case in CASES:
                            expected = trace(directory / case)
                            screen = Mock(window="private")
                            screen.focused.return_value = True
                            screen.clipboard.return_value = "BASE"
                            ui = LinuxScenario(case, app, screen, out / "empty", out)
                            titles = [step["title"] for step in expected.values()]
                            screen.title.side_effect = lambda: titles[len(ui.trace)]
                            play(case, app, ui)
                            rows = json.loads((out / "trace.json").read_bytes())
                            self.assertEqual([row["step"] for row in rows], list(expected))
                            self.assertEqual(list(map(events, rows)), list(map(events, expected.values())))
                            self.assertEqual(screen.capture.call_count, len(rows))
                            self.assertEqual(screen.seed.call_count, int(case == "P06"))
                            self.assertEqual(ui.events, [])
                            count += len(rows)
                        self.assertEqual(count, 46)
