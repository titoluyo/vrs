"""Regresión de los cierres de Ctrl+Tab sin necesitar un bus AT-SPI."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_recent import check


ROOT = Path(__file__).parent / "phase76g" / "recent-close"


def read(name):
    return json.loads((ROOT / name).read_text("utf8"))


class RecentCloseTest(unittest.TestCase):
    def test_same_label_sequence_cannot_hide_a_reused_button(self):
        before, after = read("before.json"), read("after.json")
        self.assertFalse(check(before))
        self.assertTrue(check(after))
        self.assertEqual(dict(before, reused=False), after)
        for key, value in (
            ("buttons", after["buttons"][:-1]), ("selection", [1, 1, 1]),
            ("action", "Focus"), ("tabs", []), ("saved", ["uno", "xdos"]),
            ("editor", ["Editor de texto nota.txt, grupo 0", "dos"]),
        ):
            with self.subTest(key=key):
                self.assertFalse(check({**after, key: value}))

    def test_mouse_and_keyboard_keep_the_reference_states(self):
        actual = read("recent.json")
        self.assertEqual(actual["binary"], read("runs.json")["after"])
        for n in (1, 2, 3):
            ref = read(f"../recent/ref{n}.json")
            self.assertEqual(actual["project"], ref["project"])
            self.assertEqual(actual["states"], ref["states"])

    def test_profiles_agree_on_the_close_and_the_three_announcements(self):
        data = read("runs.json")

        def digest(name):
            return sha256((ROOT / name).read_text("utf8").encode()).hexdigest()

        for platform in ("x11", "wayland"):
            runs = data[platform]
            self.assertEqual(runs["control"]["trace"], digest("before.json"))
            for name in ("after1", "after2"):
                self.assertEqual(runs[name]["trace"], digest("after.json"))
                self.assertEqual(runs[name]["missing_from_button"], 0)
            self.assertGreater(runs["pilot"]["missing"]["Button"], 0)
            for n in (1, 2, 3):
                trial = runs[f"cycle{n}"]
                self.assertEqual(trial["trace"], digest("../quick-pending/cycle.json"))
                self.assertEqual(trial["missing"], {})
