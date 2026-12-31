"""Comprobar la identificación de referencias caducadas sin Qt ni Orca."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_cache import summarize


ROOT = Path(__file__).parent / "phase76g"
INSERT = 'qt.accessibility.cache: insert - id: 71  iface: QAccessibleInterface(0x123 name="ruta" role='
WARNING = 'qt.accessibility.atspi: Could not find accessible on path: "/org/a11y/atspi/accessible/71"'


class AccessibleCacheTest(unittest.TestCase):
    def test_last_role_survives_removal_and_can_be_replaced(self):
        log = [
            INSERT + "EditableText)",
            "qt.accessibility.cache: delete - id: 71  iface: invalid",
            WARNING, WARNING,
            INSERT + 'Client obj=QWidget(0x123, name = "qt_scrollarea_viewport"))',
            WARNING,
            WARNING.replace("/71", "/72"),
        ]
        self.assertEqual(summarize(log), {"EditableText": 2, "Viewport": 1, "Unknown": 1})

    def test_empty_log_is_not_a_clean_run(self):
        with self.assertRaises(ValueError):
            summarize([])
        self.assertEqual(summarize([INSERT + "EditableText)"]), {})

    def test_same_files_and_announcements_in_recorded_runs(self):
        previous = json.loads((ROOT / "history-reader" / "runs.json").read_text("utf8"))
        trace = sha256((ROOT / "history-reader" / "qt.json").read_bytes()).hexdigest()
        data = json.loads((ROOT / "tab-reader" / "runs.json").read_text("utf8"))
        self.assertEqual(data["before"], previous["qt"]["binary"])
        self.assertNotEqual(data["before"], data["qt"])
        self.assertEqual(data["cache_before"]["missing_by_role"], {"EditableText": 42, "Viewport": 33})
        for platform in ("x11", "wayland"):
            runs = data["runs"]
            for label in ("qt-{}-1", "qt-{}-2", "qt-{}-3", "voice-{}", "cache-{}"):
                record = runs[label.format(platform)]
                self.assertEqual(record["sha256"], trace)
                self.assertEqual(record["invalid_text"], 0)
                if platform == "wayland":
                    self.assertIn("wl_keyboard", record["protocol"][-1])
            self.assertEqual(runs[f"cache-{platform}"]["missing_by_role"], {})
            self.assertEqual(len(runs[f"voice-{platform}"]["samples"]), 4)
