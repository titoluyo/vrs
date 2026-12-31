"""Contratos de la traza P04 al quitar rutas recientes."""

import json
from pathlib import Path
import unittest

from quick_forget import validate


def recorded(version):
    path = Path(__file__).parent / "phase76g" / "history-action" / f"{version}.json"
    return json.loads(path.read_text("utf8"))


class QuickForgetTest(unittest.TestCase):
    def test_removal_and_open_beside_are_distinct(self):
        validate(recorded("reference"))
        validate(recorded("qt"))
        before = recorded("before")
        with self.assertRaisesRegex(ValueError, "fresh"):
            validate(before)
        # Aislar el clic aunque la lista de inicio también haya cambiado.
        before[0] = recorded("qt")[0]
        with self.assertRaisesRegex(ValueError, "inactive"):
            validate(before)

    def test_lost_selection_focus_or_unsaved_text_is_detected(self):
        for step, field, value in (
            ("inactive", "rows", 3), ("reopened", "selected", [1]),
            ("current", "selected", [0]), ("after", "focus", False),
            ("empty", "visible", False), ("restored", "title", "zz-ash.txt — VRS"),
            ("end", "clipboard", "ash"), ("pine-again", "clipboard", "xash"),
        ):
            with self.subTest(step=step, field=field), self.assertRaises(ValueError):
                trace = recorded("qt")
                next(s for s in trace if s["step"] == step)[field] = value
                validate(trace)
