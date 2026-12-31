"""El texto del filtro debe proceder del teclado y el editor debe recuperarse."""

import json
from pathlib import Path
import unittest

from record_shortcut import validate


def trace(name):
    file = Path(__file__).parent / "phase76g" / "record" / f"{name}.json"
    return json.loads(file.read_text("utf8"))


class RecordShortcutTest(unittest.TestCase):
    def test_quoted_queries(self):
        validate(trace("reference"))
        validate(trace("qt"))
        with self.assertRaises(ValueError):
            validate(trace("before"))

    def test_shortcut_must_not_execute(self):
        for index, key, value in ((0, "clipboard", '"ctrl+k"'), (1, "title", "b.txt — VRS"),
                                  (2, "clipboard", '"ctrl+s ctrl+shift+p"'), (3, "focus", False),
                                  (3, "clipboard", '"ctrl+s"')):
            with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                states = trace("qt")
                states[index][key] = value
                validate(states)
        with self.assertRaises(ValueError):
            validate(trace("qt")[:-1])
