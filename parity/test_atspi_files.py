"""Regresiones de Ctrl+P verificables en CI sin instalar Orca."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_files import check, observe

ROOT = Path(__file__).parent / "phase76g" / "quick-reader"


class QuickReaderTest(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / "qt.json").read_text("utf8"))

    def test_controls_and_repeated_runs(self):
        results = json.loads((ROOT / "runs.json").read_text("utf8"))
        self.assertNotEqual(results["qt"]["binary"], results["before"]["binary"])
        for product, count in (("before", 0), ("qt", 5)):
            state = (ROOT / f"{product}.json").read_text("utf8")
            digest = sha256(state.encode("utf8")).hexdigest()
            for n in range(1, 4):
                for mode in ("x11", "wayland"):
                    run = results[product]["runs"][f"{mode}-{n}"]
                    self.assertEqual(run["sha256"], digest)
                    self.assertEqual(run["messages"], count)
                    self.assertTrue(run["speech_server_absent"])
                    if mode == "wayland":
                        self.assertIn("wl_keyboard", run["protocol"][-1])

    def test_side_button_follows_selection_and_cannot_open_a_missing_row(self):
        record = json.loads((ROOT / "button.json").read_text("utf8"))
        self.assertTrue(check(record, button=True))
        self.assertFalse(check(self.record, button=True))
        self.assertFalse(check(dict(record, action="Focus"), button=True))
        for position in (1, 2):
            with self.subTest(position=position):
                rows = record["buttons"].copy()
                rows[position] = rows[0]
                self.assertFalse(check(dict(record, buttons=rows), button=True))

    def test_live_selection_notifications_in_both_input_modes(self):
        controls = json.loads((ROOT / "controls.json").read_text("utf8"))
        for mode, evidence in (("key", "qt.json"), ("press", "button.json")):
            digest = sha256((ROOT / evidence).read_text("utf8").encode("utf8")).hexdigest()
            for platform in ("x11", "wayland"):
                for attempt in (1, 2, 3):
                    key = f"{mode}-{platform}-{attempt}"
                    with self.subTest(run=key):
                        record = controls["runs"][key]
                        self.assertEqual(record["sha256"], digest)
                        self.assertGreaterEqual(record["selections"], 5)
                        for field in ("missing_path", "index_of_child", "defunct"):
                            self.assertEqual(record[field], 0)
                        self.assertTrue(record["speech_server_absent"])
                        if platform == "wayland":
                            self.assertIn("wl_keyboard", record["protocol"][-1])

    def test_focus_and_selected_file_are_both_required(self):
        self.assertTrue(check(self.record))
        self.assertFalse(check(json.loads((ROOT / "before.json").read_text("utf8"))))
        self.assertFalse(check(dict(self.record, after_cancel=["otra vista", "dos"])))
        self.record["rows"][1][1] = "a/nota.txt"
        self.assertFalse(check(self.record))

    def test_repeated_or_late_announcement_fails(self):
        speech = self.record["speech"]
        speech["messages"].append(speech["messages"][-1])
        self.assertFalse(check(self.record))
        speech["messages"].pop()
        speech["announcements"] += 1
        self.assertFalse(check(self.record))

    def test_log_requires_speech_output_and_ignores_key_echo(self):
        log = """00:00 - EVENT MANAGER: Dequeued object:announcement for [text: 'Search files by name']
00:00 - SPEECH OUTPUT: 'n' {}
00:00 - SPEECH OUTPUT: '2 of 2, b/nota.txt' {}
00:00 - SPEECH OUTPUT: 'dos.' {}
"""
        expected = dict(messages=["2 of 2, b/nota.txt"], announcements=1, content=True)
        self.assertEqual(observe(log), expected)
        orca51 = log.replace("name']", "name' (0x7f78b519bc40)]").replace("'dos.'", "'dos'")
        self.assertEqual(observe(orca51), expected)
        self.assertFalse(observe(log.replace("SPEECH OUTPUT", "DESCRIPTION"))["messages"])
