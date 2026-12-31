"""P02 y P03. Identidad del archivo por título, foco y contenido copiado."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fixture import prepare
from tab_order import setup, validate

ROOT = Path(__file__).parent / "phase76g/tab-order"


class TabOrderTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "sessions.json").read_bytes())

    def test_same_files_and_order_across_profiles(self):
        with TemporaryDirectory() as temp:
            root = prepare(Path(temp) / "session")
            setup(root)
            self.assertEqual(json.loads((root.parent / "initial.json").read_bytes()), self.data["files"])
        for app in ("code", "qt", "rescue", "old", "egui"):
            states = self.data["states"][app]
            if app in ("old", "egui"):
                with self.assertRaisesRegex(ValueError, "third"):
                    validate(states)
                self.assertEqual(states[9]["clipboard"], "d")
            else:
                validate(states)
                self.assertEqual([s["clipboard"] for s in states if "clipboard" in s],
                                 ["b", "g", "g", "e", "d"])
            trace = (json.dumps(states, indent=2) + "\n").encode()
            for profile in ("x11", "wayland"):
                for name in (("ref1", "ref2", "ref3") if app == "code" else (app,)):
                    self.assertEqual(self.data[profile][name]["trace"], sha256(trace).hexdigest())
                if app in ("code", "old", "qt"):
                    png = ROOT / f"{profile}-{app}.png"
                    key = "ref1" if app == "code" else app
                    self.assertEqual(self.data[profile][key]["insert"], sha256(png.read_bytes()).hexdigest())

    def test_missing_or_unexpected_observations_fail(self):
        states = self.data["states"]["qt"]
        for change in (dict(focus=False), dict(clipboard="b"), dict(title="b.txt — VRS"), dict(step="third")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate([*states[:-1], {**states[-1], **change}])
        missing = dict(states[-1])
        del missing["clipboard"]
        with self.assertRaises(ValueError):
            validate([*states[:-1], missing])
        with self.assertRaises(ValueError):
            validate(states[:-1])
