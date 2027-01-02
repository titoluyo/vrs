import json
from pathlib import Path
import unittest
from unittest.mock import patch

from pause_report import report
from transition_pauses import Observer

ROOT = Path(__file__).parent / "phase76g/compare-groups"


class PauseTests(unittest.TestCase):
    def test_counter_deltas_and_gaps_reset_between_keys(self):
        observer = Observer()
        with patch.object(observer, "counters", side_effect=[(1, 2), (4, 6), (9, 10), (12, 10)]), \
                patch("transition_pauses.monotonic_ns", side_effect=[1, 3, 11, 30, 32]):
            observer.begin(1)
            observer.poll()
            observer.poll()
            observer.finish()
            observer.begin(1)
            observer.poll()
            observer.finish()
        self.assertEqual(observer.samples, [
            dict(thread_ns=3, queued_ns=4, max_gap_ns=8, polls=2),
            dict(thread_ns=3, queued_ns=0, max_gap_ns=2, polls=1),
        ])

    def test_pilot_binary_theme_and_worst_keys(self):
        for profile, expected in (("xcb", "21.12 12 15.963"), ("wayland", "84.86 15 55.5")):
            data = json.loads((ROOT / "pauses" / f"{profile}.json").read_bytes())
            original = json.loads((ROOT / profile / "metadata.json").read_bytes())
            self.assertEqual(data["metadata"]["qt"], original["binaries"]["qt"])
            self.assertEqual(data["metadata"]["aurora"], original["aurora"])
            self.assertEqual(data["metadata"].get("config"), original.get("config"))
            self.assertIn(expected, "\n".join(report(data)))

    def test_corrupt_or_partial_runs_are_rejected(self):
        for mutate in (
            lambda r: r.pop(),
            lambda r: r[1].update(profile="new"),
            lambda r: r[2]["trace"].pop(),
            lambda r: r[3]["trace"][0].update(polls=False),
            lambda r: r[4]["trace"][20].update(queued_ns=-1),
            lambda r: r[5]["samples_ms"].pop(),
        ):
            data = json.loads((ROOT / "pauses/xcb.json").read_bytes())
            mutate(data["rows"])
            with self.assertRaises(ValueError):
                list(report(data))
