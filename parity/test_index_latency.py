"""Dos fases con el mismo número de teclas y una entrega de pintura por tecla."""

import json
from pathlib import Path
import unittest

from index_latency import phases, read, summary


def example():
    return {
        "mode": "latency", "keys": 40, "paints": 42, "width": 128,
        "qpa": "xcb", "qt": "6.8.2", "open_ms": 5, "complete_ms": 1000,
        "samples": [
            dict(indexed=(1000 if n < 20 else 10 * 1024 * 1024) + n % 2,
                 key_ns=(n + 1) * 1000000, wait_ns=1000000, paint_ns=2000000)
            for n in range(40)
        ],
    }


class IndexLatencyTests(unittest.TestCase):
    def test_single_run_and_nearest_rank(self):
        first, second = summary(read([json.dumps(example())]))
        self.assertEqual(first, ("xcb", "6.8.2", 128, "local", "durante", 20, 10.5, 1, 2, 13.5, 22))
        self.assertEqual(second[4:], ("después", 20, 30.5, 1, 2, 33.5, 42))

    def test_missing_or_misclassified_paint(self):
        run = example()
        run["samples"].pop()
        with self.assertRaises(ValueError):
            list(phases(run))
        for n, field, value in ((0, "wait_ns", -1), (18, "indexed", 10 * 1024 * 1024),
                                (21, "indexed", 10 * 1024 * 1024)):
            with self.subTest(key=n):
                run = example()
                run["samples"][n][field] = value
                with self.assertRaises(ValueError):
                    list(phases(run))

    def test_paired_series(self):
        root = Path(__file__).parent / "phase76g/rows/latency"
        binaries = None
        for name, qpa in (("x11", "xcb"), ("wayland", "wayland")):
            all_runs = []
            for suffix in ("", "-reverse"):
                with self.subTest(profile=qpa, suffix=suffix):
                    lines = (root / f"{name}{suffix}.jsonl").read_bytes().splitlines()
                    header = json.loads(lines[0])
                    self.assertNotEqual(header["before"], header["after"])
                    if binaries is None:
                        binaries = header
                    self.assertEqual(header, binaries)
                    runs = list(read(lines))
                    labels = ("after", "before") if suffix else ("before", "after")
                    expected = [
                        (w, n, label)
                        for w in (128, 65536) for n in range(1, 5)
                        for label in (labels if n % 2 else reversed(labels))
                    ]
                    self.assertEqual([(r["width"], r["round"], r["build"]) for r in runs], expected)
                    self.assertTrue(all(r["qpa"] == qpa and r["cpu_ms"] > 0 for r in runs))
                    self.assertEqual([row[5] for row in summary(runs)], [80] * 8)
                    all_runs.extend(runs)
            self.assertEqual([row[5] for row in summary(all_runs)], [160] * 8)
