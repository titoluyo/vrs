"""P03 y P05. Orden visible, historial por grupo y cambios de foco."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fixture import prepare
from tab_keys import validate
from tab_order import setup

ROOT = Path(__file__).parent / "phase76g/tab-keys"


class TabKeysTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "sessions.json").read_bytes())

    def test_visible_and_recent_order_in_both_groups(self):
        with TemporaryDirectory() as temp:
            project = prepare(Path(temp) / "session")
            setup(project)
            self.assertEqual(json.loads((project.parent / "initial.json").read_bytes()), self.data["files"])
        for app in ("code", "qt", "rescue", "old"):
            states = self.data["states"][app]
            if app == "old":
                with self.assertRaisesRegex(ValueError, "next"):
                    validate(states)
                self.assertEqual(states[0]["clipboard"], "b")
            else:
                validate(states)
                self.assertEqual("".join(s["clipboard"] for s in states), "dbadaaeaeabdaeadb")
            trace = (json.dumps(states, indent=2) + "\n").encode()
            for profile in ("x11", "wayland"):
                names = ("ref1", "ref2", "ref3") if app == "code" else (app,)
                for name in names:
                    self.assertEqual(self.data[profile][name]["trace"], sha256(trace).hexdigest())
                if app != "rescue":
                    png = ROOT / f"{profile}-{app}.png"
                    self.assertEqual(self.data[profile][names[0]]["to_left"], sha256(png.read_bytes()).hexdigest())

    def test_wrong_destination_or_lost_focus_fails(self):
        states = self.data["states"]["qt"]
        for change in (dict(focus=False), dict(clipboard="e"), dict(title="e.txt — VRS"), dict(step="next")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate([*states[:-1], {**states[-1], **change}])
        with self.assertRaises(ValueError):
            validate(states[:-1])
