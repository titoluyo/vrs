import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from fixture import prepare
from quick_trial import QuickOpen
from native_input import Mac, Windows, shortcut
from scenarios import quick_open


class QuickTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = prepare(Path(tmp.name) / "case")
        self.driver = Mock()
        self.ui = QuickOpen(self.driver, "Darwin", Mock(), self.root)

    def test_filter_requires_two_distinct_copies_and_focus(self):
        self.ui.key = Mock()
        for focused, values in [(False, ["t", "c.txt"]), (True, ["t", "t"]),
                                (True, ["c.txt", "c.txt"]), (True, ["t", ">c.txt"])]:
            self.driver.focused.return_value = focused
            self.driver.clipboard.side_effect = values
            with self.assertRaises(ValueError):
                self.ui.check_filter()
        self.ui.query = "explorador"
        self.driver.clipboard.side_effect = ["r", ">explorador"]
        self.ui.check_filter()

    @patch("quick_trial.wait_title")
    def test_focus_requires_changes_then_undo_and_unchanged_project(self, title):
        self.ui.key = Mock()
        self.ui.snap("cancel")
        self.assertEqual([c.args[2:] for c in title.call_args_list],
                         [("a.txt", False), ("a.txt", True), ("a.txt", False)])
        self.assertEqual([c.args for c in self.ui.key.call_args_list], [("z",), ("ctrl+z",)])
        (self.root / "src/c.txt").write_bytes(b"z")
        with self.assertRaises(ValueError):
            self.ui.snap("open")
        self.assertEqual(len(self.ui.steps), 1)

    def test_keys_for_each_platform(self):
        self.ui.key = Mock()
        self.ui.snap = Mock()
        for app in ("qt", "vrs"):
            quick_open(self.ui, app)
        for call in self.ui.key.call_args_list:
            for key in call.args:
                self.assertIn(shortcut("Darwin", key)[1], Mac.KEYS)
                name = shortcut("Windows", key)[1]
                self.assertTrue(len(name) == 1 or name in Windows.KEYS)

    def test_linux_steps(self):
        base = Path(__file__).parent / "phase76g/quick"
        reference = json.loads((base / "xcb/code.json").read_bytes())["steps"]
        self.assertEqual([row["step"] for row in reference],
                         ["A", "query-cancel", "cancel", "query-open", "open", "palette", "filtered", "action"])
        self.assertEqual([r["step"] for r in reference if r.get("edit_undo")], ["A", "cancel", "open", "action"])
        for qpa in ("xcb", "wayland"):
            for name in ("code", "qt", "egui"):
                data = json.loads((base / qpa / f"{name}.json").read_bytes())
                self.assertEqual(data["qpa"], qpa)
                expected = [r | {"filter": "explorador"} if name == "egui" and r["step"] == "filtered"
                            else r for r in reference]
                self.assertEqual(data["steps"], expected)
