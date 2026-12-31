"""La copia sin selección no debe ocultar un fallo en la numeración."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

import line_numbers as probe

ROOT = Path(__file__).parent / "phase76g/mouse-words/numbers"


class LineNumbersTest(unittest.TestCase):
    def test_three_controls_per_profile_and_exact_text(self):
        data = json.loads((ROOT / "sessions.json").read_bytes())
        self.assertEqual(len(set(data["binaries"].values())), 3)
        original = sha256((probe.TEXT + "fin\r\n" * 150).encode()).hexdigest()
        for profile in ("x11", "wayland"):
            for case in ("ref1", "ref2", "ref3", "before", "after"):
                with self.subTest(profile=profile, case=case):
                    sample = data["profiles"][profile][case]
                    trace = "before.json" if case == "before" else "reference.json"
                    contents = (ROOT / trace).read_text("utf8")
                    self.assertEqual(sample["states"], sha256(contents.encode()).hexdigest())
                    self.assertEqual(sample["file"], original)
                    if case != "before":
                        probe.validate(json.loads(contents))

    def test_clipboard_alone_cannot_show_selection(self):
        before, after = [json.loads((ROOT / name).read_bytes()) for name in ("before.json", "reference.json")]
        self.assertEqual(before[0]["clipboard"], after[0]["clipboard"])
        for name, expected in (("before", []), ("after", [1]), ("ref1", [1])):
            self.assertEqual(probe.highlights(ROOT / f"{name}.png"), expected)
        with self.assertRaisesRegex(ValueError, "single"):
            probe.validate(before)
        reverse = next(row for row in after if row["name"] == "reverse")
        reverse["highlighted"].append(3)
        with self.assertRaisesRegex(ValueError, "reverse"):
            probe.validate(after)
