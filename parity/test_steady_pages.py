"""Contrastar la repetición de páginas con las aperturas del control."""

import json
from pathlib import Path
import unittest

from steady_pages import trials
from steady_report import check_resources, report

ROOT = Path(__file__).parent / "phase76g" / "steady"


class PageTests(unittest.TestCase):
    def test_control_and_candidate_repeat_identical_documents(self):
        binaries = set()
        for qpa in ("xcb", "wayland"):
            data = json.loads((ROOT / "pages" / f"{qpa}.json").read_bytes())
            control = json.loads((ROOT / "isolated" / f"{qpa}.json").read_bytes())
            info = data["metadata"]
            self.assertEqual(info["control"], control["metadata"])
            self.assertNotEqual(info["control"]["binary"], info["candidate"]["binary"])
            self.assertEqual(info["candidate"] | {"binary": info["control"]["binary"]}, info["control"])
            binaries.add(info["candidate"]["binary"])
            reference = {(r["line_bytes"], r["aurora"]): r for r in control["rows"] if r["kib"] == 10240}
            self.assertEqual(len(data["rows"]), 24)
            for row, (repeat, width, aurora, variant) in zip(data["rows"], trials(), strict=True):
                self.assertEqual((row["round"], row["variant"]), (repeat + 1, variant))
                check_resources(row, "process")
                original = reference[width, aurora]
                for field in ("line_bytes", "kib", "document", "aurora", "qpa", "qt", "arch", "scale", "width", "height"):
                    self.assertEqual(row[field], original[field])
                self.assertEqual(len(row["samples"]), 42)
                self.assertEqual([s["indexed"] for s in row["samples"][2:]],
                                 [s["indexed"] for s in original["samples"][2:]])
            for variant in ("control", "candidate"):
                rows = [r for r in data["rows"] if r["variant"] == variant]
                self.assertEqual(len(list(report(rows))), 4)
        self.assertEqual(len(binaries), 1)
