from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from varied import order, varied
from varied_report import report as column_report
from PIL import Image
from transition import APPS, CASES, Tree, changed, document, schedule
from sway_session import CONFIG
from transition_pilot import read_pilot, report as pilot_report
from transition_report import PROFILES, check, compare, display_profile, metrics, report


def sample(shift=0):
    return dict(
        edit_ms=300,
        samples_ms=list(range(1 + shift, 21 + shift)),
        page_ms=22,
        cpu_pct=0,
        rss_kib=1024,
    )


class TreeTests(unittest.TestCase):
    def test_monitor_finishes_last_read_and_accepts_a_closed_process(self):
        process = Mock()
        process.children.return_value = []
        read = Event()

        def memory():
            read.set()
            return SimpleNamespace(rss=4096)

        process.memory_info.side_effect = memory
        psutil = SimpleNamespace(Process=lambda _: process, NoSuchProcess=ProcessLookupError)
        with patch.dict("sys.modules", psutil=psutil), ThreadPoolExecutor(1) as executor:
            tree = Tree(1, executor)
            self.assertTrue(read.wait(timeout=5))
            tree.stop()
            self.assertEqual(tree.peak, 4)
            tree.stop()
            self.assertTrue(tree.measurement.done())
            process.children.side_effect = ProcessLookupError
            self.assertEqual(tree.read(lambda p: p.memory_info().rss), {})

    def test_monitor_propagates_failed_measurement(self):
        process = Mock()
        process.children.side_effect = PermissionError("lectura denegada")
        psutil = SimpleNamespace(Process=lambda _: process, NoSuchProcess=ProcessLookupError)
        with patch.dict("sys.modules", psutil=psutil), ThreadPoolExecutor(1) as executor:
            tree = Tree(1, executor)
            self.assertIsInstance(tree.measurement.exception(timeout=5), PermissionError)
            with self.assertRaises(PermissionError):
                tree.stop()


class TransitionTests(unittest.TestCase):
    def test_display_profile_does_not_mix_measurements(self):
        self.assertEqual(display_profile(dict(pilot=None)), "Xvfb")
        metadata = dict(compositor="sway version 1.10.1", sway="a" * 64, config=CONFIG)
        self.assertIn("Wayland", display_profile(metadata))
        for change in (
            dict(config="xwayland enable"),
            dict(sway=None),
            dict(compositor=""),
            dict(pilot=[128, 100]),
        ):
            with self.assertRaises(ValueError):
                display_profile({**metadata, **change})

    def test_pilots_preserve_binaries_and_peaks_without_certifying_a_matrix(self):
        root = Path(__file__).parent / "phase76g/compare-groups"
        first, rows = read_pilot(root / "xcb")
        second, _ = read_pilot(root / "wayland")
        self.assertEqual(first, {k: v for k, v in second.items() if k not in ("sway", "compositor", "config")})
        with self.assertRaises(ValueError):
            check(rows)
        with self.assertRaises(ValueError):
            display_profile(first)
        table = [*pilot_report(root / "xcb"), "", *pilot_report(root / "wayland")]
        self.assertEqual(table, (root / "TABLA.md").read_text("utf8").splitlines())
        self.assertIn("14,69 | 340,36 | 9 |", table[9])

    def test_pilot_rejects_mismatched_pairs_and_invalid_measurements(self):
        root = Path(__file__).parent / "phase76g/compare-groups/xcb"
        meta, rows = read_pilot(root)
        for change in (dict(profile="reuse"), dict(samples_ms=[True] * 20),
                       dict(cpu_pct=False), dict(app="code"), dict(page_ms=None)):
            files = [json.dumps(value) for value in
                     (meta, [rows[0] | change, rows[1]], rows[2:4], rows[4:])]
            with patch.object(Path, "read_bytes", side_effect=files), self.assertRaises(ValueError):
                read_pilot(root)

    def test_integrated_matrix_matches_keyboard_runs_and_table(self):
        root = Path(__file__).parent / "phase76g"
        runs = {}
        for qpa, name in (("xcb", "X11"), ("wayland", "WAYLAND")):
            data = json.loads((root / f"compare-groups/serie-{qpa}.json").read_bytes())
            meta, rows = data["metadata"], data["rows"]
            for app in APPS:
                control = json.loads((root / f"quick/{qpa}/{app}.json").read_bytes())
                self.assertEqual(meta["binaries"][app], control["binary"])
            check(rows)
            self.assertEqual(list(report(rows, meta)), (root / f"GRUPOS-{name}.md").read_text("utf8").splitlines())
            self.assertEqual(sum(len(row["samples_ms"]) for row in rows), 4320)
            runs[qpa] = meta
        self.assertEqual(runs["xcb"], {k: v for k, v in runs["wayland"].items()
                                       if k not in ("sway", "compositor", "config")})

    def test_wayland_series_uses_recovery_binaries(self):
        root = Path(__file__).parent / "phase76g"
        data = json.loads((root / "wayland.json").read_text("utf8"))
        packages = json.loads((root / "runtime/packages.json").read_text("utf8"))
        meta = data["metadata"]
        self.assertIn("Wayland", display_profile(meta))
        for app, name in [("qt", "vrs-qt"), ("egui", "vrs-desktop")]:
            self.assertEqual(meta["binaries"][app], packages[name]["binary"])
        check(data["rows"])
        self.assertEqual(sum(len(row["samples_ms"]) for row in data["rows"]), 4320)

    def test_documents(self):
        for width, kib in CASES:
            data = document(width, kib)
            self.assertEqual(len(data), kib * 1024)
            self.assertIn("e\u0301 東京 🌍", data[:width].decode())
            self.assertEqual(data[width - 2 : width], b"\r\n")
            self.assertEqual(data.count(b"\r\n"), len(data) // width)
            data.decode()

    def test_distinct_long_lines(self):
        data = varied(rows=2)
        self.assertEqual(len(data), 2 * 65536)
        self.assertIn("001-0000 café e\u0301 東京 🌍", data.decode())
        self.assertTrue(data.endswith(b"\r\n"))
        self.assertNotEqual(data[512:1024], data[65536 + 512 : 65536 + 1024])

    def test_paired_qt_order(self):
        self.assertEqual([n for n, _ in order()], [1, 1, 2, 2, 3, 3, 4, 4])
        self.assertEqual(
            [label for _, label in order()], ["before", "after", "after", "before"] * 2
        )

    def test_long_columns_compare_the_same_binaries_and_probes(self):
        root = Path(__file__).parent / "phase76g/glyphs"
        x11 = json.loads((root / "x11.json").read_bytes())
        wayland = json.loads((root / "wayland.json").read_bytes())
        self.assertEqual(list(column_report(x11, wayland)),
                         (root / "TABLA.md").read_text("utf8").splitlines())
        for changes in (dict(qt="other"), dict(rows=wayland["rows"][:-1]),
                        dict(metadata=x11["metadata"])):
            with self.assertRaises(ValueError):
                list(column_report(x11, {**wayland, **changes}))
        x11["idle"]["after"][-1]["rss_kib"] = 0
        with self.assertRaises(ValueError):
            list(column_report(x11, wayland))

    def test_viewport_comparison_reuses_the_measured_glyph_cache_binary(self):
        root = Path(__file__).parent / "phase76g"
        profiles = []
        for name in ("x11.json", "wayland.json"):
            previous = json.loads((root / "glyphs" / name).read_bytes())
            current = json.loads((root / "rows" / name).read_bytes())
            self.assertEqual(current["control"], previous["qt"])
            self.assertEqual(current["metadata"], previous["metadata"])
            profiles.append(current)
        table = (root / "rows/TABLA.md").read_text("utf8").splitlines()
        self.assertEqual(list(column_report(*profiles)), table)

        extra = (root / "rows/recheck.jsonl").read_bytes().splitlines()
        header, *pairs = map(json.loads, extra)
        self.assertEqual(header, {k: profiles[1][k] for k in ("qt", "control")})
        self.assertEqual([(r["round"], r["build"]) for r in pairs],
                         [(offset + n, label) for offset in (0, 4) for n, label in order()])
        self.assertTrue(all(len(r["samples_ms"]) == 20 and r["edit_ms"] > 0 for r in pairs))

    def test_ignore_small_differences(self):
        area = Image.new("L", (300, 12), 0)
        after = area.copy()
        after.paste(255, (0, 0, 2, 12))
        self.assertFalse(changed(area, after))
        self.assertFalse(changed(area, Image.new("L", area.size, 30)))
        after.paste(255, (0, 0, 15, 12))
        self.assertTrue(changed(area, after))

    def test_rotating_order(self):
        runs = list(schedule())
        self.assertEqual(len(runs), 108)
        for width, kib in CASES:
            for theme in ("base", "aurora"):
                group = [
                    app for _, w, k, t, app in runs if (w, k, t) == (width, kib, theme)
                ]
                for i in range(3):
                    self.assertEqual(set(group[i::3]), set(APPS))

    def test_distributions(self):
        control = [sample(0), sample(20), sample(40)]
        self.assertEqual(metrics(control), (300, 30.5, 57, 22, 0, 1))
        higher = [sample(41)] * 3
        self.assertEqual(
            [k for k, _, _, flag in compare(control, higher) if flag], ["p50", "p95"]
        )
        self.assertFalse(
            any(flag for _, _, _, flag in compare(control, higher[:2] + [sample(40)]))
        )

    def test_reject_incomplete_or_invalid(self):
        rows = []
        for n, width, kib, theme, app in schedule():
            for profile in PROFILES:
                row = dict(
                    sample(),
                    round=n,
                    width=width,
                    kib=kib,
                    theme=theme,
                    app=app,
                    profile=profile,
                )
                if kib * 1024 // width <= 40:
                    row["page_ms"] = None
                rows.append(row)
        self.assertEqual(sum(line.startswith("| 100 |") for line in report(rows)), 16)
        for invalid in (rows[:-1], [rows[0], *rows[:-1]], rows[::-1]):
            with self.assertRaises(ValueError):
                check(invalid)
        for invalid in (
            dict(page_ms=None),
            dict(samples_ms=[1] * 19),
            dict(cpu_pct=float("nan")),
            dict(rss_kib=0),
        ):
            with self.assertRaises(ValueError):
                check([dict(rows[0], **invalid), *rows[1:]])
