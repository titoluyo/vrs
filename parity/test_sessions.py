"""Verificar los recorridos automatizados sin abrir ventanas."""

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).parent / "phase76g/sessions"
HOSTS = {"windows-server": ("Windows", "windows", "x86_64"),
         "macos-arm64": ("Darwin", "cocoa", "arm64"),
         "macos-intel": ("Darwin", "cocoa", "x86_64")}


class SessionTests(unittest.TestCase):
    def test_reports(self):
        for path in ROOT.glob("*.json"):
            with self.subTest(path.stem):
                data = json.loads(path.read_bytes())
                system, qpa, arch = HOSTS[path.stem]
                self.assertEqual((data["mode"], data["input"]), ("automated", "system"))
                self.assertEqual((data["system"], data["qpa"], data["runtime"]["qt_arch"]), (system, qpa, arch))
                self.assertEqual(data["runtime"]["system_arch"], arch)
                self.assertFalse(data["runtime"].get("translated", False))
                self.assertEqual(set(data["cases"]), {"words", "tabs", "mouse", "clipboard", "recovery"})
                for case in data["cases"].values():
                    self.assertTrue(case["passed"] and case["steps"])
                    self.assertFalse(any(step["exit_code"] for step in case["steps"]))
                for name in ("clipboard", "recovery"):
                    steps = data["cases"][name]["steps"]
                    self.assertEqual([s["product"] for s in steps], ["vrs-qt", "vrs-desktop", "vrs-qt"])
                    self.assertTrue(all(a["after"] == b["before"] for a, b in zip(steps, steps[1:])))

    def test_server_is_not_windows_11(self):
        data = json.loads((ROOT / "windows-server.json").read_bytes())
        self.assertFalse(data["runtime"]["host_os"]["windows_11"])
        self.assertTrue(data["software_graphics"])


if __name__ == "__main__":
    unittest.main()
