"""El orden y el foco deben poder comprobarse por el contenido copiado."""

import json
from pathlib import Path
import unittest

from order_shortcut import validate


def trace(name):
    file = Path(__file__).parent / "phase76g" / "priority" / f"{name}.json"
    return json.loads(file.read_text("utf8"))


class ShortcutOrderTest(unittest.TestCase):
    def test_order_and_focus(self):
        validate(trace("reference"), code=True)
        validate(trace("qt"), code=False)
        with self.assertRaises(ValueError):
            validate(trace("before"), code=False)

    def test_distinguish_catalogues_after_clearing(self):
        with self.assertRaises(ValueError):
            validate(trace("qt"), code=True)
        rows = trace("qt")
        rows[2] = rows[1]
        with self.assertRaises(ValueError):
            validate(rows, code=False)

    def test_detect_missing_focus_stale_text_or_wrong_first_row(self):
        for i, name, value in ((0, "clipboard", ""), (1, "clipboard", "{}"),
                               (2, "focus", False), (3, "clipboard", "File: Save"),
                               (4, "title", "b.txt — VRS"), (4, "clipboard", "pendiente")):
            with self.subTest(index=i, field=name), self.assertRaises(ValueError):
                states = trace("qt")
                states[i][name] = value
                validate(states, code=False)
