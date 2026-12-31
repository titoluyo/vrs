"""Verificar las muestras de edición y el rango horizontal sin cronometrar en CI."""

import hashlib
import json
from pathlib import Path
import unittest

from varied import varied
from width_edits import summarize


ROOT = Path(__file__).parent / "phase76g/row-widths"


def load(profile):
    return json.loads((ROOT / f"{profile}.json").read_bytes())


class WidthEditsTest(unittest.TestCase):
    def test_same_binaries_document_and_ranges(self):
        document = hashlib.sha256(varied()).hexdigest()
        binaries = load("x11")["binaries"]
        self.assertNotEqual(binaries["before"], binaries["after"])
        for profile in ("x11", "wayland"):
            with self.subTest(profile=profile):
                data = load(profile)
                self.assertEqual(data["platform"], profile)
                self.assertEqual(data["binaries"], binaries)
                self.assertEqual(data["document"], document)
                result = summarize(data["rounds"])
                self.assertEqual(result["before"]["stable"], 0)
                self.assertEqual(result["after"]["stable"], 48)

    def test_reject_temporary_or_final_range_change(self):
        for position in (3, 4, 5, 6):
            with self.subTest(position=position):
                rounds = load("x11")["rounds"]
                rounds[1]["samples"][0][position] -= 1
                with self.assertRaises(ValueError):
                    summarize(rounds)

    def test_reject_incomplete_pair(self):
        rounds = load("wayland")["rounds"]
        rounds[0]["samples"].pop()
        with self.assertRaises(ValueError):
            summarize(rounds)
