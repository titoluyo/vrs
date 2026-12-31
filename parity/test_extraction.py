import unittest
from extraction import CASES, ROUNDS, metrics, report, schedule


class ExtractionTests(unittest.TestCase):
    def test_balanced_order(self):
        runs = list(schedule())
        self.assertEqual(len(runs), len(CASES) * ROUNDS * 2)
        for case in CASES:
            labels = [label for _, label, w, k in runs if (w, k) == case]
            self.assertEqual(labels, ["before", "after", "after", "before"] * 2)

    def test_quantile_pools_keystrokes_and_median_uses_each_peak(self):
        rows = [
            dict(edit_ms=6, rss_kib=200, samples_ms=list(range(1, 21))),
            dict(edit_ms=4, rss_kib=300, samples_ms=list(range(21, 41))),
        ]
        self.assertEqual(metrics(rows), (5, 20.5, 38, 250))

    def test_incomplete_series_rejected(self):
        with self.assertRaises(ValueError):
            list(report([]))
