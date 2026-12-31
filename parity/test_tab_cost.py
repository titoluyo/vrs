"""Verificar las muestras conservadas sin lanzar aplicaciones."""

import json
from pathlib import Path
import unittest

from tab_cost import summarize


def samples(name="cost"):
    path = Path(__file__).parent / f"phase76g/tab-reader/{name}.jsonl"
    return [json.loads(line) for line in path.read_text("utf8").splitlines()]


class TabCostTests(unittest.TestCase):
    def test_measurements(self):
        for rows, repeat in ((samples(), False), (samples("repeat"), True)):
            groups = list(summarize(rows, repeat))
            self.assertEqual(len(groups), 2 if repeat else 12)
            for _, _, median, p95, rss in groups:
                self.assertLessEqual(median, p95)
                self.assertGreater(rss, 0)

    def test_reject_missing_samples_wrong_order_or_inactive_reader(self):
        rows = samples()
        for changed in (rows[:-1], rows[::-1], rows + rows):
            with self.assertRaises(ValueError):
                list(summarize(changed))
        for key, value in (("reader", False), ("ns", [1]), ("retained", 8), ("rss_kib", 0)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                list(summarize([dict(rows[0], **{key: value}), *rows[1:]]))
