"""Comprueba las aperturas sucesivas de Ctrl+P sin lanzar un lector en CI."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from quick_pending import check, inspect


ROOT = Path(__file__).parent / "phase76g"
TRACE = ROOT / "close-identity" / "after.json"


class PendingReaderTest(unittest.TestCase):
    def test_pending_results_preserve_announcements_and_accessible_rows(self):
        runs = json.loads((ROOT / "quick-pending" / "runs.json").read_text("utf8"))
        self.assertNotEqual(runs["before"], runs["after"])
        digest = sha256(TRACE.read_text("utf8").encode()).hexdigest()
        for platform in ("x11", "wayland"):
            for n in (1, 2, 3):
                before = runs[platform][f"control{n}"]
                after = runs[platform][f"after{n}"]
                self.assertEqual(before["trace"], digest)
                self.assertEqual(after["trace"], digest)
                self.assertEqual(before["messages"], after["messages"])
                self.assertGreater(before["missing"]["ListItem"], 0)
                self.assertFalse(check(before))
                self.assertTrue(check(after))

    def test_detects_missing_or_repeated_speech_and_stale_objects(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "files.json").write_bytes(TRACE.read_bytes())
            (folder / "qt.log").write_text(
                "qt.accessibility.cache: insert - id: 71 iface: QAccessibleInterface(0x12 role=ListItem)\n"
                "Could not find accessible on path: /org/a11y/atspi/accessible/71\n"
                "Received text event for invalid interface\n", encoding="utf8")
            (folder / "orca.log").write_text(
                "SPEECH OUTPUT: '1 of 1, a/nota.txt'\n"
                "Dequeued object:state-changed:selected for [DEAD]\n"
                "SPEECH OUTPUT: '1 of 1, b/nota.txt'\n", encoding="utf8")
            record = inspect(folder)
        self.assertEqual(record["missing"], {"ListItem": 1})
        self.assertEqual(record["defunct"], 1)
        self.assertEqual(record["invalid_text"], 1)
        clean = dict(record, missing={}, defunct=0, invalid_text=0)
        self.assertTrue(check(clean))
        for key in ("missing", "defunct", "invalid_text"):
            self.assertFalse(check({**clean, key: record[key]}))
        spoken = clean["messages"]
        for messages in (spoken[:-1], spoken[::-1], spoken * 2):
            self.assertFalse(check(dict(clean, messages=messages)))
