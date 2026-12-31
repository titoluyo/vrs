"""Comprobar la identidad del botón de cierre sin escritorio ni AT-SPI en CI."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_close import check


ROOT = Path(__file__).parent / "phase76g" / "close-identity"


class CloseIdentityTest(unittest.TestCase):
    def test_names_do_not_prove_identity(self):
        before = json.loads((ROOT / "before.json").read_bytes())
        after = json.loads((ROOT / "after.json").read_bytes())
        self.assertFalse(check(before))
        self.assertTrue(check(after))
        self.assertEqual(dict(before, same_survivor=True, reused_removed=False), after)
        for change in [
            dict(same_survivor=False), dict(reused_removed=True), dict(missing_during_close=1),
            dict(remaining=after["initial"]), dict(saved=["uno", "xdos"]),
        ]:
            with self.subTest(change=change):
                self.assertFalse(check(dict(after, **change)))

    def test_every_recorded_close_matches_the_expected_trace(self):
        runs = json.loads((ROOT / "runs.json").read_bytes())
        for profile in ("x11", "wayland"):
            for tag in ("control", "after1", "after2", "after3"):
                trace = ROOT / ("before.json" if tag == "control" else "after.json")
                record = runs[profile][tag]
                self.assertEqual(record["sha256"], sha256(trace.read_text("utf8").encode()).hexdigest())
                self.assertEqual(record["missing_during_close"], 0)
                self.assertEqual(record["invalid_text"], 0)
