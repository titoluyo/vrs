import json
from pathlib import Path
import unittest

from atspi_commands import validate


class CommandsTest(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "phase76g/command-reader/report.json"
        self.report = json.loads(path.read_text(encoding="utf8"))

    def check_report(self):
        validate(self.report["states"], self.report["announcements"], self.report["positions"])

    def test_selection_and_speech(self):
        self.check_report()

    def test_hidden_focus(self):
        states = self.report["states"]
        states["other"]["focus"].append(states["choice"]["focus"][1])
        with self.assertRaisesRegex(ValueError, "other"):
            self.check_report()

    def test_lost_selection(self):
        self.report["states"]["last"]["views"][0]["selected"] = ""
        with self.assertRaisesRegex(ValueError, "last"):
            self.check_report()

    def test_unwanted_status_speech(self):
        self.report["positions"] = 1
        with self.assertRaisesRegex(ValueError, "barra"):
            self.check_report()

    def test_repeated_and_missing_row(self):
        messages = self.report["announcements"]
        messages.insert(1, messages[0])
        with self.assertRaisesRegex(ValueError, "secuencia"):
            self.check_report()
        del messages[:2]
        with self.assertRaisesRegex(ValueError, "secuencia"):
            self.check_report()
