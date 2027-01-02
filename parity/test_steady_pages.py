"""Contrastar la repetición de páginas con las aperturas del control."""

import json
from pathlib import Path
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from forward_report import check, page_positions, report as forward_summary, trials
from steady_pages import compare
from steady_report import check_resources, check_samples, report

ROOT = Path(__file__).parent / "phase76g" / "steady"


class PageTests(unittest.TestCase):
    def test_control_and_candidate_repeat_identical_documents(self):
        self.check_series("pages")

    def test_sequential_pages_match_index_and_viewport(self):
        self.check_series("forward")

    def test_first_segment_uses_same_control_and_route(self):
        self.check_series("first-span")

    def test_integrated_editor_matches_first_segment_route(self):
        self.check_series("after-groups")

    def test_repeated_wayland_keeps_the_same_setup(self):
        directory = ROOT / "after-groups"
        original = json.loads((directory / "wayland.json").read_bytes())
        repeat = json.loads((directory / "wayland-repeat.json").read_bytes())
        check(repeat)
        self.assertEqual(repeat["metadata"], original["metadata"])
        for before, after in zip(original["rows"], repeat["rows"], strict=True):
            self.assertEqual(page_positions(before), page_positions(after))

    def check_series(self, name):
        binaries = set()
        for qpa in ("xcb", "wayland"):
            data = json.loads((ROOT / name / f"{qpa}.json").read_bytes())
            control = json.loads((ROOT / "isolated" / f"{qpa}.json").read_bytes())
            info = data["metadata"]
            if name == "pages":
                self.assertEqual(info["control"], control["metadata"])
            else:
                check(data)
            previous = {"first-span": "forward", "after-groups": "first-span"}
            if name in previous:
                baseline = json.loads((ROOT / previous[name] / f"{qpa}.json").read_bytes())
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

    def test_forward_report_reproduces_first_visit_and_subsequent_pages(self):
        data = json.loads((ROOT / "first-span/xcb.json").read_bytes())
        lines = list(forward_summary(data))
        self.assertEqual(len(lines), 7)
        self.assertIn("128 base candidate 15.804 76 30.774 38.595 47.66", lines)
        self.assertIn("65536 base candidate 38.293 8 71.672 90.244 53.44", lines)

    def test_forward_report_checks_one_or_two_binaries(self):
        solo = json.loads((ROOT.parent / "omarchy/avance.json").read_bytes())
        self.assertEqual(len(list(forward_summary(solo))), 4)
        for modify in (
            lambda d: d["rows"].pop(),
            lambda d: d["rows"][1].update(variant="control"),
            lambda d: d["rows"][1].update(scale=2),
            lambda d: d["rows"][1].update(document="0" * 64),
            lambda d: d["rows"][1].update(first_rows=[1, *d["rows"][1]["first_rows"][1:]]),
            lambda d: d["rows"][1]["samples"][22].update(indexed=1),
            lambda d: d["metadata"]["control"].update(binary="invalid"),
            lambda d: d["metadata"]["control"].update(qpa="wayland"),
            lambda d: d["metadata"].update(control=d["metadata"]["candidate"]),
        ):
            data = json.loads((ROOT / "first-span/xcb.json").read_bytes())
            modify(data)
            with self.assertRaises(ValueError):
                check(data)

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
