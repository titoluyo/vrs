"""Coherencia del ensayo del índice sin imponer umbrales de otra máquina."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest

from reader_cost import summarize

ROOT = Path(__file__).parent / "phase76g"


def read(path):
    return json.loads((ROOT / path).read_text("utf8"))


class TestAccessCost(unittest.TestCase):
    def test_line_queries_have_the_same_documents_and_all_timings(self):
        data = read("reader-lines/results.json")
        stats = list(summarize(data))
        self.assertEqual([row[1] for row in stats], ["corta", "larga"] * 3)
        for _, _, p50, p95, new50, new95 in stats:
            self.assertLessEqual(p50, p95)
            self.assertLessEqual(new50, new95)
        first = data["runs"][0]["rows"][0]
        first["units"] += 1
        with self.assertRaisesRegex(ValueError, "documentos"):
            list(summarize(data))
        first["units"] -= 1
        first["lineNs"].pop()
        with self.assertRaisesRegex(ValueError, "incompleta"):
            list(summarize(data))

    def test_neighbor_queries_measure_both_directions_on_the_same_documents(self):
        data = read("reader-lines/adjacent.json")
        inputs = [row[:2] for row in summarize(read("reader-lines/results.json"))]
        for key in ("lineNs", "previousNs", "nextNs"):
            with self.subTest(key=key):
                self.assertEqual([row[:2] for row in summarize(data, key)], inputs)
                samples = data["runs"][-1]["rows"][-1][key]
                samples[-1] = 0
                with self.assertRaisesRegex(ValueError, "incompleta"):
                    list(summarize(data, key))

    def test_text_queries_match_the_line_trials(self):
        inputs = [row[:2] for row in summarize(read("reader-lines/results.json"))]
        for name, fields in (
            ("characters", ("characterNs", "beforeCharNs", "afterCharNs")),
            ("words", ("wordNs", "beforeWordNs", "afterWordNs")),
            ("paragraphs", ("paragraphNs", "beforeParagraphNs", "afterParagraphNs")),
        ):
            data = read(f"reader-lines/{name}.json")
            self.assertNotEqual(data["binaries"]["before"], data["binaries"]["after"])
            self.assertEqual([r["version"] for r in data["runs"]], ["before", "after", "after", "before"] * 2)
            for key in ("lineNs", *fields):
                with self.subTest(name=name, key=key):
                    self.assertEqual([row[:2] for row in summarize(data, key)], inputs)

    def test_previous_character_follow_up(self):
        data = read("reader-lines/characters-repeat.json")
        self.assertNotEqual(data["binaries"]["sdk"], data["binaries"]["candidate"])
        self.assertEqual([row["kind"] for row in data["samples"]], ["sdk", "candidate", "candidate", "sdk"] * 6)
        for row in data["samples"]:
            self.assertEqual(len(row["ns"]), 32)
            self.assertTrue(all(t > 0 for t in row["ns"]))

    def test_same_input_and_partial_index(self):
        inputs = None
        for turn in range(1, 5):
            for variant in ("before", "after"):
                sample = read(f"units/samples/{turn}-{variant}.json")
                self.assertEqual([row["width"] for row in sample["edits"]], [128, 65536])
                current = []
                for row in sample["queries"]:
                    self.assertTrue(0 < row["indexed"] < row["bytes"])
                    self.assertTrue(0 < row["units"] < row["bytes"])
                    for key in ("countNs", "rangeNs", "selectionNs", "imeNs"):
                        self.assertEqual(len(row[key]), 32)
                    current.append((row["bytes"], row["units"], row["indexed"], row["wide"]))
                self.assertEqual([item[-1] for item in current], [False, True] * 3)
                if inputs is None:
                    inputs = current
                self.assertEqual(inputs, current)

    def test_balanced_follow_up_trials(self):
        initial = read("units/samples/1-before.json")
        for name, count, field, profiles in (
            ("first", 20, "bytes", [r["bytes"] for r in initial["queries"]]),
            ("extra", 12, "width", [128, 65536]),
        ):
            data = read(f"units/samples/{name}.json")
            expected = Counter(
                (run, variant, profile)
                for run in range(1, count + 1)
                for variant in ("before", "after")
                for profile in profiles
            )
            self.assertEqual(
                Counter((r["run"], r["variant"], r[field]) for r in data), expected
            )

    def test_reader_keeps_selection_and_geometry(self):
        data = read("units/orca.json")
        for platform in ("x11", "wayland"):
            self.assertEqual(data["binary"], read(f"units/{platform}/meta.json")["binary"])
            for mode in ("normal", "reader"):
                row = data["runs"][f"{mode}-{platform}"]
                self.assertEqual(len(row["outputs"]), 5 if mode == "normal" else 1)
                for name, digest in row["outputs"].items():
                    source = ROOT / ("scale/reveal/candidate.json" if mode == "reader" else f"orca/{name}")
                    text = source.read_text("utf8").encode("utf8")
                    self.assertEqual(hashlib.sha256(text).hexdigest(), digest)
