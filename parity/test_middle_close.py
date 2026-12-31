"""Cierre con botón central y recorrido de recientes sin un escritorio en CI."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from middle_close import validate


class MiddleCloseTest(unittest.TestCase):
    def setUp(self):
        evidence = Path(__file__).parent / "phase76g/middle-close/sessions.json"
        self.data = json.loads(evidence.read_bytes())

    def test_tab_order_and_focus_on_both_backends(self):
        for profile in ("x11", "wayland"):
            sample = self.data[profile]
            trace = (json.dumps(sample["code"], indent=2) + "\n").encode()
            self.assertEqual(sample["reference_traces"], [sha256(trace).hexdigest()] * 3)
            for app in ("code", "qt", "egui"):
                with self.subTest(profile=profile, app=app):
                    validate(sample[app])
            with self.assertRaisesRegex(ValueError, "pressed"):
                validate(sample["before"])

    def test_title_alone_does_not_confirm_editor_focus_or_contents(self):
        rows = self.data["x11"]["qt"]
        for field, value in (("focus", False), ("clipboard", "uno")):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "recent"):
                validate([*rows[:5], {**rows[5], field: value}, *rows[6:]])
        with self.assertRaises(ValueError):
            validate(rows[:-1])
