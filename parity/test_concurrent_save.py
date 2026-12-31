"""Comprueba las trazas de guardados concurrentes en dos procesos de VRS."""

from collections import Counter
import json
from pathlib import Path
import unittest

from concurrent_save import EDITS, check


class TestConcurrentSave(unittest.TestCase):
    def test_identical_load_and_one_success_per_pair(self):
        base = Path(__file__).parent / "phase76g" / "concurrency"
        binaries = set()
        for platform in ("win", "release"):
            for variant in ("old", "new"):
                result = json.loads((base / f"{platform}-{variant}.json").read_text("utf8"))
                self.assertEqual(platform == "win", "wine" in result)
                binaries.add(result["binary"])
                pairs = result["samples"]
                self.assertEqual(
                    Counter((pair["mib"], pair["first"]) for pair in pairs),
                    Counter({(size, first): 6 for size in (1, 10) for first in EDITS}),
                )
                if variant == "old":
                    self.assertTrue(any(len(p["accepted"]) == 2 for p in pairs))
                else:
                    for pair in pairs:
                        self.assertTrue(check(pair), pair)
        self.assertEqual(len(binaries), 4)

    def test_inconsistent_results_never_pass(self):
        row = dict(accepted=["甲"], rejected={"乙": "SaveBusy"}, on_disk="甲")
        self.assertTrue(check(row))
        for change in (
            dict(accepted=["甲", "乙"]),
            dict(accepted=[]),
            dict(on_disk="乙"),
            dict(rejected={"乙": "PermissionDenied"}),
            dict(rejected={"甲": "ExternalChange"}),
            dict(rejected={}),
        ):
            self.assertFalse(check({**row, **change}))
