"""Contrastar la repetición de páginas con las aperturas del control."""

import json
from pathlib import Path
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from steady_pages import compare, page_positions, trials
from steady_report import check_resources, check_samples, report

ROOT = Path(__file__).parent / "phase76g" / "steady"


class PageTests(unittest.TestCase):
    def test_control_and_candidate_repeat_identical_documents(self):
        self.check_series("pages")

    def test_sequential_pages_match_index_and_viewport(self):
        self.check_series("forward")

    def test_first_segment_uses_same_control_and_route(self):
        self.check_series("first-span")

    def check_series(self, name):
        binaries = set()
        for qpa in ("xcb", "wayland"):
            data = json.loads((ROOT / name / f"{qpa}.json").read_bytes())
            control = json.loads((ROOT / "isolated" / f"{qpa}.json").read_bytes())
            info = data["metadata"]
            if name == "pages":
                self.assertEqual(info["control"], control["metadata"])
            if name == "first-span":
                baseline = json.loads((ROOT / "forward" / f"{qpa}.json").read_bytes())
                self.assertEqual(info["control"], baseline["metadata"]["candidate"])
                for row, old in zip(data["rows"], baseline["rows"], strict=True):
                    self.assertEqual(page_positions(row), page_positions(old))
            self.assertEqual(info["control"]["qpa"], qpa)
            self.assertEqual(info["control"]["scope"], "process")
            positions = {}
            self.assertNotEqual(info["control"]["binary"], info["candidate"]["binary"])
            self.assertEqual(info["candidate"] | {"binary": info["control"]["binary"]}, info["control"])
            binaries.add((info["control"]["binary"], info["candidate"]["binary"]))
            reference = {(r["line_bytes"], r["aurora"]): r for r in control["rows"] if r["kib"] == 10240}
            self.assertEqual(len(data["rows"]), 24)
            for row, (repeat, width, aurora, variant) in zip(data["rows"], trials(), strict=True):
                self.assertEqual((row["round"], row["variant"]), (repeat + 1, variant))
                check_resources(row, "process")
                original = reference[width, aurora]
                for field in ("line_bytes", "kib", "document", "aurora", "qpa", "qt", "arch", "scale", "width", "height"):
                    self.assertEqual(row[field], original[field])
                check_samples(row["samples"], row["kib"] * 1024)
                if name != "pages":
                    path = page_positions(row)
                    self.assertEqual(positions.setdefault(width, path), path)
                    self.assertEqual(len(path[1]), 20 if width == 128 else 3)
                else:
                    self.assertNotIn("first_rows", row)
                    self.assertEqual(len(row["samples"]), 42)
            for variant in ("control", "candidate"):
                rows = [r for r in data["rows"] if r["variant"] == variant]
                self.assertEqual(len(list(report(rows))), 4)
        self.assertEqual(len(binaries), 1)

    def test_single_binary_retains_all_candidate_trials(self):
        expected = [t for t in trials() if t[3] == "candidate"]
        self.assertEqual(len(expected), 12)
        self.assertEqual(list(trials(with_control=False)), expected)

    def test_single_binary_checks_every_page_against_the_first_path(self):
        fixture = json.loads((ROOT / "forward/xcb.json").read_bytes())
        rows = [r for r in fixture["rows"] if r["variant"] == "candidate"]
        binary = {"candidate": Path(__file__)}
        with redirect_stdout(StringIO()), patch("steady_pages.measure", side_effect=rows) as run:
            result = compare(binary, "xcb", forward=True)
            self.assertEqual(result["rows"], rows)
            self.assertEqual(run.call_count, 12)
            self.assertEqual(set(result["metadata"]), {"candidate"})
            for call in run.call_args_list:
                self.assertEqual(call.kwargs, dict(isolated=True, forward=True))
        rows[1]["first_rows"][0] += 1
        with redirect_stdout(StringIO()), patch("steady_pages.measure", side_effect=rows):
            with self.assertRaisesRegex(ValueError, "recorrido"):
                compare(binary, "xcb", forward=True)

    def test_forward_rejects_wrong_positions_or_incomplete_series(self):
        row = dict(page_rows=34, first_rows=[17, 51, 85], samples=[{}] * 25, kib=10240, line_bytes=65536)
        self.assertEqual(page_positions(row), (34, [17, 51, 85]))
        for change in (dict(page_rows=0), dict(page_rows=True), dict(page_rows=100),
                       dict(first_rows=[17, 51]), dict(first_rows=[17, 51, 51]),
                       dict(first_rows=[17, 51, 103]), dict(first_rows=[17, 51, 68]),
                       dict(first_rows=[17, 51, 85.0]), dict(samples=[{}] * 24)):
            with self.subTest(fields=change.keys()), self.assertRaises(ValueError):
                page_positions(row | change)
