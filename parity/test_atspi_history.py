"""Regresión de la retirada de rutas sin requerir Orca ni un escritorio en CI."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_history import check


ROOT = Path(__file__).parent / "phase76g" / "history-reader"


class HistoryReaderTest(unittest.TestCase):
    def setUp(self):
        self.trace = json.loads((ROOT.parent / "quick-pending" / "history.json").read_text("utf8"))

    def test_incomplete_and_wrong_announcements(self):
        self.assertTrue(check(self.trace))
        self.assertFalse(check(json.loads((ROOT / "before.json").read_text("utf8"))))
        for field, value in (
            ("announcements", 5), ("messages", self.trace["messages"][:-1]),
            ("messages", self.trace["messages"][::-1]), ("buttons", self.trace["buttons"][2:] * 2),
            ("actions", ["Press", "Focus"]), ("missing_paths", 1), ("rows", self.trace["rows"][::-1]),
        ):
            with self.subTest(field=field):
                self.assertFalse(check({**self.trace, field: value}))

    def test_unsaved_editor_and_files_must_remain_intact(self):
        for field, value in (
            ("editor", ["Editor de texto nota.txt b, grupo 0", "dos"]),
            ("editor", ["Editor de texto nota.txt a, grupo 0", "xdos"]),
            ("restored", ["Editor de texto nota.txt b, grupo 3", "xdos"]),
            ("saved", ["uno", "xdos"]),
        ):
            with self.subTest(field=field):
                self.assertFalse(check({**self.trace, field: value}))

    def test_repeated_activations_and_speech(self):
        data = json.loads((ROOT / "runs.json").read_text("utf8"))
        voice = json.loads((ROOT / "voice.json").read_text("utf8"))
        self.assertEqual(voice["messages"], self.trace["messages"])
        self.assertEqual(voice["binary"], data["qt"]["binary"])
        self.assertNotEqual(data["before"]["binary"], data["qt"]["binary"])
        for version in ("before", "qt"):
            digest = sha256((ROOT / f"{version}.json").read_bytes()).hexdigest()
            for platform in ("x11", "wayland"):
                for n in (1, 2, 3):
                    record = data[version]["runs"][f"{platform}-{n}"]
                    self.assertEqual(record["sha256"], digest)
                    self.assertTrue(record["speech_server_absent"])
                    self.assertEqual(record["invalid_text"], 0)
                    if platform == "wayland":
                        self.assertIn("wl_keyboard", record["protocol"][-1])
                if version == "qt":
                    speech = voice["runs"][platform]
                    self.assertEqual(speech["sha256"], digest)
                    for field in ("samples", "peak"):
                        self.assertEqual(len(speech[field]), len(voice["messages"]))
                        self.assertTrue(all(n > 0 for n in speech[field]))
