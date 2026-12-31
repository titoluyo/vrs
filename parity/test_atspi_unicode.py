"""Regresiones de selección y anuncios sin iniciar la sesión de escritorio en CI."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atspi_unicode import check, reader_events
from reader_files import SAMPLES, verify_samples, write_samples

ROOT = Path(__file__).parent / "phase76g" / "orca" / "unicode"


def record():
    return json.loads((ROOT / "unicode.json").read_bytes())


class UnicodeSelectionTest(unittest.TestCase):
    def test_fixture_preserves_existing_files_and_detects_newlines(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_samples(root)
            verify_samples(root)
            sample = root / SAMPLES[0][0]
            changed = sample.read_bytes().replace(b"\r\n", b"\n")
            sample.write_bytes(changed)
            with self.assertRaises(ValueError):
                verify_samples(root)
            with self.assertRaises(FileExistsError):
                write_samples(root)
            self.assertEqual(sample.read_bytes(), changed)

    def test_three_rounds_per_profile(self):
        data = record()
        self.assertTrue(check(data))
        self.assertEqual([s["selection"] for s in data["states"]], [[4, 9], [5, 7], [4, 9]])
        self.assertEqual(data["states"][0], data["states"][-1])
        runs = json.loads((ROOT / "unicode-runs.json").read_bytes())
        digest = sha256((ROOT / "unicode.json").read_text("utf8").encode()).hexdigest()
        for profile in ("x11", "wayland"):
            self.assertEqual(runs[profile], [digest] * 3)

    def test_lost_selection_or_stale_announcement(self):
        data = record()
        data["states"][-1]["selected"] = ""
        self.assertFalse(check(data))
        data = record()
        data["orca"][-2] = data["orca"][2]
        self.assertFalse(check(data))
        data = record()
        data["states"][1]["selection"] = [4, 6]
        self.assertFalse(check(data))

    def test_only_collapse_repeated_selection_queries(self):
        name = "Editor de texto otro.txt, grupo 0"
        title = f"SPEECH OUTPUT: '{name} text.'"
        selected = f"AXText: Selected text of [text: '{name}'] '東京' (5-7)"
        log = "\n".join([title, selected, selected, "SPEECH OUTPUT: 'selected'", title, selected])
        self.assertEqual(reader_events(log), [[name], [name, "東京", 5, 7]] * 2)
