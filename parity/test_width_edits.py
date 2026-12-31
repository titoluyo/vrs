"""Verificar las muestras de edición y el rango horizontal sin cronometrar en CI."""

import hashlib
import json
from pathlib import Path
import unittest

from varied import varied
from width_edits import document, summarize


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

    def test_row_scan_preserves_ranges_before_and_after_undo(self):
        root = ROOT.parent / "rows/scan"
        digest = hashlib.sha256(varied()).hexdigest()
        binaries = json.loads((root / "x11.json").read_bytes())["binaries"]
        self.assertNotEqual(binaries["before"], binaries["after"])
        reversed_pair = {"before": binaries["after"], "after": binaries["before"]}
        for run in range(10):
            profile = "x11" if run == 0 else "wayland"
            name = profile if run < 2 else f"{profile}-{run}"
            with self.subTest(name=name):
                data = json.loads((root / f"{name}.json").read_bytes())
                self.assertEqual(data["platform"], profile)
                self.assertEqual(data["document"], digest)
                self.assertEqual(data["binaries"], reversed_pair if run >= 6 else binaries)
                result = summarize(data["rounds"])
                for build in ("before", "after"):
                    self.assertEqual(result[build]["stable"], 48)

    def test_index_ticks_and_line_navigation_use_the_same_control(self):
        root = ROOT.parent / "rows"
        control = json.loads((root / "scan/wayland.json").read_bytes())["binaries"]["after"]
        timer = json.loads((root / "keys/timer.json").read_bytes())["binaries"]["after"]
        candidate = json.loads((root / "keys/end.json").read_bytes())["binaries"]["after"]
        self.assertEqual(len({control, timer, candidate}), 3)
        for name, first, second in [
            ("timer", control, timer), ("end", timer, candidate),
            ("wayland", control, candidate), ("reverse", candidate, control),
            ("x11", control, candidate), ("table", control, candidate),
        ]:
            with self.subTest(name=name):
                record = json.loads((root / "keys" / f"{name}.json").read_bytes())
                self.assertEqual(record["binaries"], dict(before=first, after=second))
                self.assertEqual(record["platform"], "x11" if name == "x11" else "wayland")
                table = name == "table"
                data = document(False, table=table)
                self.assertEqual(record["document"], hashlib.sha256(data).hexdigest())
                result = summarize(record["rounds"], indented=table)
                for build in ("before", "after"):
                    self.assertEqual(result[build]["stable"], 48)

    def test_indented_line_keeps_tab_stop(self):
        data = document(True)
        self.assertEqual(data, b"\t" + varied()[1:])
        self.check_stops(data, ("tab-x11", "tab-wayland", "isolated-x11", "isolated-wayland"))

    def test_table_keeps_tab_stops(self):
        data = document(False, table=True)
        self.assertEqual(data, document(True).replace(b" ", b"\t"))
        self.check_stops(data, ("table-x11", "table-wayland"))

    def check_stops(self, data, names):
        binaries = None
        for name in names:
            profile = name.split("-")[1]
            with self.subTest(name=name):
                record = load(name)
                self.assertEqual(record["platform"], profile)
                self.assertEqual(record["document"], hashlib.sha256(data).hexdigest())
                if binaries is None:
                    binaries = record["binaries"]
                self.assertEqual(record["binaries"], binaries)
                self.assertNotEqual(binaries["before"], binaries["after"])
                result = summarize(record["rounds"], indented=True)
                for build in ("before", "after"):
                    self.assertEqual(result[build]["stable"], 48)
                with self.assertRaises(ValueError):
                    summarize(record["rounds"])
                for group in record["rounds"]:
                    for sample in group["samples"]:
                        sample[3] += 1
                        sample[4] += 1
                with self.assertRaises(ValueError):
                    summarize(record["rounds"], indented=True)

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
