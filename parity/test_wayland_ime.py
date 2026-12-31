"""Evidencia de la sesión privada de Sway. No requiere servidor de ventanas."""

import hashlib
import json
from pathlib import Path
import unittest

from PIL import Image

from wayland_ime import (
    FIRST, IDEOGRAPH, LONG, edge_rectangles, file_hash, short_context, verify_commits, verify_edge,
    verify_tabs, verify_vertical,
)

ROOT = Path(__file__).parent / "phase76g" / "textv3"


def read(profile):
    return json.loads((ROOT / f"{profile}.json").read_text("utf8"))


class TestWaylandIme(unittest.TestCase):
    def test_input_method_stays_active_across_tabs(self):
        control, new, other = [read(f"../ime-tabs/{name}") for name in ("control", "new", "other")]
        with self.assertRaisesRegex(ValueError, "inactivo"):
            verify_tabs(control["records"])
        for sample in (new, other):
            verify_tabs(sample["records"])
            self.assertEqual(sample["ime"], control["ime"])
            self.assertNotEqual(sample["editor"], control["editor"])
        self.assertEqual(control["library_hash"], new["library_hash"])
        self.assertNotEqual(new["library_hash"], other["library_hash"])

    def test_preedit_returns_to_hidden_selection(self):
        control, current, other = [
            read(f"../ime-scroll/vertical-{name}") for name in ("before", "after", "other")
        ]
        with self.assertRaisesRegex(ValueError, "Cursor provisional"):
            verify_vertical(control["records"])
        for sample in (current, other):
            verify_vertical(sample["records"])
            self.assertEqual(sample["ime"], control["ime"])
            self.assertEqual(sample["editor"], current["editor"])
            self.assertEqual(sample["records"], current["records"])
        self.assertNotEqual(control["editor"], current["editor"])
        self.assertNotEqual(current["library_hash"], other["library_hash"])
        self.assertEqual(control["library_hash"], current["library_hash"])
        for key, value in (("cancel-rect", None), ("scrolled", [FIRST, 0, 0])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_vertical({**current["records"], key: value})

    def test_preedit_beside_scrollbar(self):
        previous, current, other = [read(f"../ime-scroll/{name}") for name in ("before", "after", "other")]
        self.assertNotEqual(previous["editor"], current["editor"])
        self.assertEqual(other["editor"], current["editor"])
        self.assertNotEqual(other["library_hash"], current["library_hash"])
        self.assertEqual(other["records"], current["records"])
        with self.assertRaisesRegex(ValueError, "Cursor al borde"):
            verify_edge(previous["records"])
        verify_edge(current["records"])
        evidence = read("../ime-scroll/checks")
        for name, trial in zip(("before", "after", "other"), (previous, current, other), strict=True):
            path = ROOT.parent / "ime-scroll" / f"{name}.json"
            self.assertEqual(evidence[name], [hashlib.sha256(path.read_bytes()).hexdigest()] * 3)
            records = trial["records"]
            verify_commits(records)
            self.assertEqual(records["edge-file"], file_hash(FIRST))
            self.assertEqual(records["edge"], short_context([LONG.encode()[-4000:].decode(), 4000, 4000]))
        for name in ("x11", "wayland", "run1", "run2", "run3"):
            samples = read(f"../ime-scroll/{name}")["samples"]
            self.assertEqual(len(samples), 7 if name.startswith("run") else 4)
            for sample in samples:
                self.assertEqual(sample.get("exit", 0), 0)
                self.assertLess(sample["preeditX"], sample["logicalWidth"])
                self.assertEqual(sample["preeditX"], sample["restoredX"])
                self.assertGreater(sample["preeditScroll"], 0)

    def test_rectangles_follow_wayland_events(self):
        trace = """
        .set_cursor_rectangle(970, 110, 2, 19)
        .preedit_string("日", 3, 3)
        .set_cursor_rectangle(971, 110, 1, 19)
        .preedit_string("", 0, 0)
        .set_cursor_rectangle(970, 110, 2, 19)
        .set_cursor_rectangle(123, 110, 2, 19)
        """
        self.assertEqual(edge_rectangles(trace), {
            "edge-rect": [970, 110, 2, 19], "candidate-rect": [971, 110, 1, 19],
            "cancel-rect": [970, 110, 2, 19],
        })
        with self.assertRaises(ValueError):
            edge_rectangles(trace.replace(".set_cursor_rectangle(971, 110, 1, 19)", ""))

    def test_recorded_trials(self):
        for name, trials in read("runs").items():
            result = (ROOT / f"{name}.json").read_text("utf8")
            self.assertEqual(len(trials), 3)
            for trial in trials:
                self.assertEqual(trial["sha256"], hashlib.sha256(result.encode()).hexdigest())
        old, current, other = map(read, ["control", "new", "other"])
        self.assertEqual(old["editor"], read("../edits/runs")["binary"])
        self.assertEqual(current["editor"], read("checks")["wayland"]["meta"]["binary"])
        self.assertEqual(current["editor"], other["editor"])
        self.assertEqual(current["library_hash"], old["library_hash"])
        self.assertNotEqual(current["library_hash"], other["library_hash"])
        for candidate, source in ((current, "system"), (other, "other")):
            runtime = read(f"../runtime/way-{source}")[0]["library_sha256"]
            self.assertEqual(candidate["library_hash"], runtime[candidate["library"]])
        self.assertEqual(current["records"], other["records"])
        self.assertEqual(current["ime"], other["ime"])
        self.assertEqual(current["ime"], old["ime"])
        for profile in ("qt", "wayland"):
            result = read(f"ibus-{profile}")
            self.assertEqual(result["binary"], current["editor"])
            self.assertEqual(result["steps"], read(f"../ime/{profile}-1/run")["steps"])

    def test_ibus_preserves_suffix_and_cancelled_selection(self):
        def region(path, name, rect):
            with Image.open(path / f"{name}.png") as image:
                return image.convert("RGB").crop(rect).tobytes()

        for platform in ("qt", "wayland"):
            for n in range(1, 4):
                folder = ROOT / "ibus" / f"{platform}-{n}"
                for first, second, rect in (
                    ("candidates", "commit", (141, 92, 231, 107)),
                    ("selected", "cancel", (117, 92, 240, 107)),
                ):
                    self.assertEqual(region(folder, first, rect), region(folder, second, rect))

    def test_undo_and_surrounding_bytes(self):
        for name in ("control", "new", "other"):
            result = read(name)
            records = result["records"]
            for step in ("cancel-file", "undo-file", "final-file"):
                self.assertEqual(records[step], file_hash(FIRST))
            self.assertEqual(records["commit-file"], file_hash("曰 café 🌍"))
            self.assertEqual(records["amend-file"], file_hash("foo café 月"))
            self.assertIn("delete_surrounding_text(4, 0)", result["protocol"])
            self.assertIn('("曰 café 🌍", 3, 3)', result["contexts"])
            self.assertIn('("foo café 月", 13, 13)', result["contexts"])
        self.assertEqual(read("control")["records"]["selected"], [FIRST, 0, 0])
        records = read("new")["records"]
        for stage in ("selected", "preview", "cancelled", "restored"):
            self.assertEqual(records[stage], [FIRST, 3, 0])
        self.assertEqual(records["end"], [FIRST, 14, 14])
        self.assertEqual(records["undone"], [FIRST, 14, 10])
        self.assertEqual(records["back"], [FIRST, 0, 0])

    def test_consecutive_commits(self):
        def trial(name):
            return read(f"../composition/{name}")

        control, current, other = map(trial, ("control", "new", "other"))
        self.assertEqual(control["editor"], read("../concurrency/packages")["vrs-qt"]["binary"])
        self.assertEqual(current["editor"], other["editor"])
        self.assertNotEqual(current["editor"], control["editor"])
        self.assertEqual(current["records"], other["records"])
        self.assertEqual(control["contexts"], current["contexts"])
        with self.assertRaisesRegex(ValueError, "committed, amended"):
            verify_commits(control["records"])
        for candidate in (current, other):
            verify_commits(candidate["records"])
        for result in (control, current, other):
            self.assertEqual(result["protocol"].count('commit_string("曰")'), 3)
            records = result["records"]
            self.assertEqual(records["following-file"], file_hash("曰曰 café 🌍"))
            self.assertEqual(records["appended-file"], file_hash("foo café 月曰"))
            for key, value in read("new")["records"].items():
                if key.endswith("-file") or key.startswith("long-"):
                    self.assertEqual(records[key], value)
        for name, trials in trial("runs").items():
            ibus = name.startswith("ibus-")
            self.assertEqual(len(trials), 3 if ibus else 4)
            data = (ROOT.parent / "composition" / f"{name}.json").read_bytes()
            self.assertEqual({r["sha256"] for r in trials}, {hashlib.sha256(data).hexdigest()})
            if ibus:
                self.assertEqual(trial(name)["binary"], current["editor"])
                self.assertEqual(trial(name)["steps"], read(name)["steps"])
            else:
                self.assertEqual(trial(name)["library_hash"], read(name)["library_hash"])

    def test_replacement_at_stationary_cursor(self):
        control = read("../stationary/control")
        current = read("../stationary/new")
        trials = read("../stationary/trials")
        self.assertEqual(control["editor"], read("../composition/new")["editor"])
        self.assertEqual(control["contexts"], current["contexts"])
        with self.assertRaisesRegex(ValueError, "amended, undone"):
            verify_commits(control["records"], IDEOGRAPH)
        verify_commits(current["records"], IDEOGRAPH)
        self.assertEqual(current["records"]["final-file"], file_hash(IDEOGRAPH))
        self.assertEqual(current["records"]["amend-file"], file_hash("foo café 月"))
        for name, trial in trials.items():
            expected = control if name == "control" else current
            self.assertEqual(trial["editor"], expected["editor"])
            self.assertEqual(len(trial["sha256"]), 3)
            self.assertEqual(len(set(trial["sha256"])), 1)
            if name in ("control", "new", "other"):
                self.assertFalse(trial["moved"])
                self.assertEqual(trial["published"], name != "control")
                self.assertEqual(trial["library_hash"], read(name)["library_hash"])
            if name in ("control", "new"):
                data = (ROOT.parent / "stationary" / f"{name}.json").read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), trial["sha256"][0])

    def test_long_line_in_both_directions(self):
        records = read("new")["records"]
        head = LONG.encode()[:3997].decode()
        tail = LONG.encode()[-4000:].decode()
        self.assertEqual(records["long-start"], short_context([head, 0, 0]))
        self.assertEqual(records["long-forward"], short_context([tail, 4000, 0]))
        self.assertEqual(records["long-backward"], short_context([head, 0, 3997]))
        for invalid in ([LONG, 0, 0], ["🌍", -1, 0], ["🌍", 4, 5],
                        ["🌍", 3, 4], ["🌍", 0, 2]):
            with self.assertRaises(ValueError):
                short_context(invalid)
