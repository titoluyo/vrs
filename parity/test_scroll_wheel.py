import json
from pathlib import Path
import unittest

from scroll_report import check, compare, metrics, stage_report, timings
from scroll_wheel import DIRECTIONS, OFFSETS


def recording(profile, filename="wheel.json"):
    path = Path(__file__).parent / "phase76g" / "scroll" / profile / filename
    return json.loads(path.read_text("utf8"))


class WheelTests(unittest.TestCase):
    def test_confirms_every_step_and_returns_to_origin(self):
        offset = 0
        for button, expected in zip(DIRECTIONS, OFFSETS, strict=True):
            offset += {5: 3, 4: -3}[button]
            self.assertEqual(offset, expected)
        self.assertEqual(offset, 0)

    def test_installed_builds_and_documents_match(self):
        x11, wayland = recording("x11"), recording("wayland")
        self.assertEqual(x11["display"], "xcb")
        self.assertEqual(wayland["display"], "wayland")
        for key in ("binaries", "documents", "probe", "monitor"):
            self.assertEqual(x11[key], wayland[key])
        for data in (x11, wayland):
            self.assertEqual(len(list(compare(data))), 15)
            self.assertEqual(sum(len(row["samples_ms"]) for row in data["rows"]), 800)

    def test_second_series_uses_the_same_probe_and_inputs(self):
        for profile in ("x11", "wayland"):
            first = recording(profile)
            second = recording(profile, "repeat.json")
            self.assertEqual(check(first), check(second))
            self.assertNotEqual(first.pop("rows"), second.pop("rows"))
            self.assertEqual(first, second)

    def test_rejects_changed_target_in_a_single_process(self):
        data = recording("x11")
        data["rows"][-1]["frames"] = "0" * 64
        with self.assertRaises(ValueError):
            check(data)

    def test_rejects_mixed_profiles_and_dropped_pairs(self):
        data = recording("wayland")
        data["config"] = "xwayland enable"
        with self.assertRaises(ValueError):
            check(data)
        data = recording("x11")
        data["rows"].pop(1)
        with self.assertRaises(ValueError):
            check(data)

    def test_rejects_bad_sample(self):
        for values in ([2] * 19, [1] * 19 + [float("nan")], [0] * 20):
            data = recording("x11")
            data["rows"][0]["samples_ms"] = values
            with self.assertRaises(ValueError):
                check(data)

    def test_stages_cover_the_same_positions_and_inputs(self):
        for profile in ("x11", "wayland"):
            original = recording(profile)
            report = recording(profile, "stages.json")
            self.assertEqual(report["documents"], original["documents"])
            self.assertEqual(report["display"], original["display"])
            self.assertEqual(len(list(stage_report(report))), 50)
            for row, baseline in zip(report["rows"], original["rows"], strict=True):
                self.assertEqual(row["frames"], baseline["frames"])

    def test_rejects_partial_trace_or_disagreement_with_display(self):
        report = recording("x11", "stages.json")
        row = report["rows"][0]
        event = row["stages"][0]
        for key, value in (
            ("clipped", 1), ("row", 2), ("wait_ns", -1), ("paint_ns", 10**12)
        ):
            saved = event[key]
            event[key] = value
            with self.assertRaises(ValueError):
                list(timings(row))
            event[key] = saved
        row["stages"].pop()
        with self.assertRaises(ValueError):
            list(timings(row))
        del row["stages"]
        with self.assertRaises(ValueError):
            check(report)

    def test_nearest_rank_p95_and_median_peak(self):
        rows = [
            dict(rss_kib=1024, samples_ms=list(range(1, 21))),
            dict(rss_kib=3072, samples_ms=list(range(21, 41))),
        ]
        self.assertEqual(metrics(rows), (20.5, 38, 2))
