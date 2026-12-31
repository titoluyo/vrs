import unittest

from report import DESIGN, percentile, points, summarize


def samples():
    for size in (100, 200):
        for app in DESIGN:
            for i in range(6):
                yield dict(
                    app=app,
                    size=size,
                    run=i,
                    idle_mib=1,
                    end_mib=2,
                    start_ms=i + 1,
                    insert_ms=list(range(1, 11)),
                    undo_ms=[2] * 10,
                )


class ReportTests(unittest.TestCase):
    def test_equal_weight(self):
        self.assertEqual(
            [points(x, 1) for x in (1, 2, 4, 8, 16, 32)], [5, 4, 3, 2, 1, 1]
        )

    def test_nearest_rank(self):
        self.assertEqual(percentile(range(1, 61), 0.95), 57)
        sizes, data = summarize(list(samples()))
        self.assertEqual(sizes, [100, 200])
        self.assertEqual(data[100, "egui"], [1, 2, 3.5, 5.5, 10, 2])

    def test_incomplete_or_duplicate(self):
        rows = list(samples())
        with self.assertRaises(ValueError):
            summarize(rows[1:])
        with self.assertRaises(ValueError):
            summarize(rows + rows[:1])
        rows[0]["insert_ms"].pop()
        with self.assertRaises(ValueError):
            summarize(rows)
