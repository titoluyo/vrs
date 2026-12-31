"""Regresión de Ctrl+Tab sin escritorio, bus de accesibilidad ni sintetizador."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_cycle import check


ROOT = Path(__file__).parent / "phase76g" / "cycle-reader"


def read(name):
    return json.loads((ROOT / name).read_text("utf8"))


class CycleReaderTest(unittest.TestCase):
    def test_repeated_keys_announce_the_selected_path_once(self):
        self.assertFalse(check(read("before.json")))
        after = read("../quick-pending/cycle.json")
        self.assertTrue(check(after))
        for messages in (after["messages"][:-1], after["messages"] * 2,
                         [entry.split(", unsaved")[0] for entry in after["messages"]]):
            self.assertFalse(check(dict(after, messages=messages)))
        self.assertFalse(check(dict(after, defunct=1)))
        self.assertFalse(check(dict(after, missing={"ListItem": 1})))

    def test_escape_keeps_the_dirty_file_and_the_same_group(self):
        for field, value in (("cancel", False), ("selected", 0),
                             ("editor", ["Editor de texto nota.txt b, grupo 0", "uno"]),
                             ("editor", ["Editor de texto nota.txt a, grupo 0", "xdos"]),
                             ("editor", ["Editor de texto nota.txt b, grupo 3", "xdos"])):
            with self.subTest(field=field, value=value):
                data = read("../quick-pending/cycle.json")
                data["cases"][-1][field] = value
                self.assertFalse(check(data))
        self.assertFalse(check(dict(read("../quick-pending/cycle.json"), saved=["uno", "xdos"])))

    def test_profiles_and_voice_share_one_trace(self):
        data = read("runs.json")
        self.assertNotEqual(data["before"]["binary"], data["after"]["binary"])
        digest = sha256((ROOT / "after.json").read_bytes()).hexdigest()
        for platform in ("x11", "wayland"):
            before = data["before"]["runs"]
            after = data["after"]["runs"]
            for n in (1, 2, 3):
                key = f"{platform}-{n}"
                self.assertGreater(before[key]["missing"]["ListItem"], 0)
                self.assertEqual(before[key]["announcements"], 0)
                self.assertEqual(after[key]["sha256"], digest)
                self.assertEqual(after[key]["announcements"], 3)
                self.assertEqual(after[key]["missing"], {})
                self.assertEqual(after[key]["defunct"], 0)
            voice = after[f"voice-{platform}"]
            self.assertEqual(voice["sha256"], digest)
            self.assertEqual(len(voice["samples"]), 3)
            self.assertTrue(all(n > 0 for n in voice["samples"]))

    def test_keyboard_and_mouse_match_all_three_references(self):
        actual = read("recent.json")
        self.assertEqual(actual["binary"], read("runs.json")["after"]["binary"])
        for n in (1, 2, 3):
            control = read(f"../recent/ref{n}.json")
            self.assertEqual(actual["project"], control["project"])
            self.assertEqual(actual["states"], control["states"])
