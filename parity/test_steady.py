"""Validar las muestras portátiles sin abrir ventanas ni requerir psutil."""

import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from steady import measure, metadata, observe
from steady_report import check, check_resources, latency, report, schedule

ROOT = Path(__file__).parent / "phase76g" / "steady"


RECEIPT_PROBE = """
import sys, time
from pathlib import Path
print("first", flush=True)
print("idle", flush=True)
for _ in range(500):
    if Path(sys.argv[1]).exists():
        print(sys.argv[2])
        break
    time.sleep(0.01)
else:
    sys.exit(1)
"""


def read(name="xcb"):
    return json.loads((ROOT / f"{name}.json").read_bytes())


class SteadyTests(unittest.TestCase):
    def test_same_binary_and_files_in_both_backends(self):
        control = read()
        for backend in ("xcb", "wayland"):
            data = read(backend)
            check(data)
            metadata = data["metadata"]
            self.assertEqual(metadata["qpa"], backend)
            self.assertEqual(control["metadata"] | {"qpa": backend}, metadata)
            self.assertEqual(len(list(report(data["rows"]))), 13)
            self.assertEqual(sum(len(row["samples"]) for row in data["rows"]), 1272)
            self.assertEqual([r["document"] for r in control["rows"]], [r["document"] for r in data["rows"]])

    def test_isolated_series_match_documents_and_backend(self):
        control = read("isolated/xcb")
        for backend in ("xcb", "wayland"):
            data = read(f"isolated/{backend}")
            check(data)
            self.assertEqual(control["metadata"] | {"qpa": backend}, data["metadata"])
            self.assertEqual(data["metadata"]["scope"], "process")
            self.assertEqual(sum(len(row["samples"]) for row in data["rows"]), 1272)
            self.assertEqual([r["document"] for r in data["rows"]], [r["document"] for r in read(backend)["rows"]])
            self.assertEqual(len(list(report(data["rows"]))), 13)

    def test_process_units_and_invalid_counters(self):
        counters = dict(peak_kib=1536, cpu_us=5000, elapsed_ns=1_000_000_000)
        row = dict(process=counters, kib=100, line_bytes=128, aurora=False, first_ms=10, samples=[])
        check_resources(row, "process")
        title, line = report([row])
        self.assertNotIn("intervalo", title)
        self.assertEqual(line.split()[-2:], ["0.5", "1.5"])
        for edited in (None, {}, counters | {"elapsed_ns": 30}, counters | {"peak_kib": 0},
                       counters | {"cpu_us": False}, counters | {"cpu_us": -1}):
            with self.subTest(edited=edited), self.assertRaises(ValueError):
                check_resources({"process": edited}, "process")

    def test_reject_mixed_monitoring(self):
        data = read()
        row = data["rows"][0]
        for scope in ("invalid", "process"):
            with self.assertRaises(ValueError):
                check(dict(data, metadata=data["metadata"] | {"scope": scope}))
        for scope in ("tree", "process"):
            with self.assertRaises(ValueError):
                check_resources(row | {"process": dict(peak_kib=1536, cpu_us=0, elapsed_ns=10**9)}, scope)

    def test_isolated_metadata_and_receipt_without_monitor(self):
        with TemporaryDirectory() as tmp, patch("steady.Tree") as tree, patch.dict(sys.modules, psutil=None):
            info = metadata(Path(__file__), "xcb", isolated=True)
            self.assertEqual(info["scope"], "process")
            self.assertNotIn("psutil", info)
            receipt = Path(tmp) / "allow.done"
            cmd = [sys.executable, "-c", RECEIPT_PROBE, receipt,
                   json.dumps(dict(process=dict(cpu_us=5, peak_kib=4567, elapsed_ns=1001000010)))]
            row = observe(cmd, None, receipt, monitor=False)
            tree.assert_not_called()
            check_resources(row, "process")
            self.assertTrue(receipt.exists())
            self.assertGreater(row["first_ms"], 0)

    def test_isolated_launch_and_wrong_probe_mode(self):
        def observed(cmd, env, receipt, *, monitor):
            self.assertFalse(monitor)
            self.assertEqual(cmd[:2], ["test", "--isolated"])
            self.assertEqual(receipt, Path(str(cmd[2]) + ".done"))
            return dict(qpa="windows", aurora=False, document=hashlib.sha256(cmd[2].read_bytes()).hexdigest())

        with patch("steady.observe", side_effect=observed), self.assertRaisesRegex(ValueError, "modo"):
            measure("test", "windows", 128, 100, False, isolated=True)

    def test_monitor_control_repeats_the_same_large_file(self):
        data = read("control")
        reference = read()
        original = next(r for r in reference["rows"]
                        if r["kib"] == 10240 and r["line_bytes"] == 128 and r["aurora"])
        self.assertEqual(data["metadata"], reference["metadata"])
        self.assertEqual([r["monitor"] for r in data["rows"]], [True, False, False, True] * 2)
        for row in data["rows"]:
            for key in ("arch", "qt", "qpa", "scale", "width", "height", "document", "aurora"):
                self.assertEqual(row[key], original[key])
            self.assertEqual(row["monitor"], "rss_kib" in row)
            self.assertEqual(len(row["samples"]), 42)
            for group in (row["samples"][2:22], row["samples"][22:]):
                p50, p95 = latency(group)
                self.assertTrue(0 < p50 <= p95)

    def test_rounds_and_theme_order(self):
        trials = list(schedule())
        self.assertEqual(len(set(trials)), 36)
        for width in (128, 65536):
            for size in (100, 1024, 10240):
                themes = [theme for _, w, k, theme in trials if (w, k) == (width, size)]
                first = themes[0]
                self.assertEqual(themes, [first, not first, not first, first, first, not first])

    def test_elapsed_to_paint_and_no_page_samples(self):
        samples = [dict(key_ns=i * 1000000, wait_ns=1000000, paint_ns=2000000) for i in range(1, 61)]
        self.assertEqual(latency(samples), (33.5, 60.0))
        self.assertEqual(latency([]), ("—", "—"))

    def test_incomplete_or_mixed_series(self):
        data = read()
        first, second, *rest = data["rows"]
        for rows in ([first, *rest], [second, first, *rest], [first, first, *rest]):
            with self.assertRaises(ValueError):
                check(dict(data, rows=rows))
        for changes in (dict(qpa="wayland"), dict(arch="arm64"), dict(qt="6.10.3"),
                        dict(width=999), dict(scale=1.5), dict(aurora=False), dict(document="0" * 64),
                        dict(cpu_pct=float("nan")), dict(rss_kib=0), dict(rss_samples=1),
                        dict(first_ms=0), dict(max_gap_ms=-1), dict(samples=second["samples"][:-1])):
            with self.subTest(fields=changes.keys()), self.assertRaises(ValueError):
                check(dict(data, rows=[first, second | changes, *rest]))

    def test_incomplete_index_and_invalid_timing(self):
        data = read()
        samples = data["rows"][0]["samples"]
        original = samples[2]
        for changes in (dict(indexed=98304), dict(key_ns=False), dict(paint_ns=-1),
                        dict(key_ns=0, wait_ns=0, paint_ns=0)):
            samples[2] = original | changes
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check(data)

    def test_verification_waits_for_resources(self):
        with TemporaryDirectory() as tmp, patch("steady.Tree") as tree:
            receipt = Path(tmp) / "allow.done"
            monitor = tree.return_value
            monitor.peak, monitor.count, monitor.max_gap = 120, 5, 0.062

            def idle():
                monitor.stop.assert_called_once()
                self.assertFalse(receipt.exists())
                return 0.5

            monitor.idle.side_effect = idle
            cmd = [sys.executable, "-c", RECEIPT_PROBE, receipt, json.dumps(dict(done=True))]
            row = observe(cmd, None, receipt)
            self.assertTrue(row["done"])
            self.assertEqual((row["cpu_pct"], row["rss_kib"], row["max_gap_ms"]), (0.5, 120, 62))

    def test_aborted_probe_never_gets_a_receipt(self):
        with TemporaryDirectory() as tmp, patch("steady.Tree") as tree:
            receipt = Path(tmp) / "allow.done"
            with self.assertRaisesRegex(ValueError, "idle"):
                observe([sys.executable, "-c", "print('first')"], None, receipt)
            tree.return_value.stop.assert_called_once()
            tree.return_value.idle.assert_not_called()
            self.assertFalse(receipt.exists())

    def test_launch_checks_mapping_and_original_file(self):
        def observed(cmd, env, receipt, *, monitor):
            self.assertTrue(monitor)
            self.assertEqual(receipt, Path(str(cmd[1]) + ".done"))
            self.assertNotIn("DISPLAY", env)
            self.assertEqual(env["QT_QPA_PLATFORM"], "wayland")
            content = cmd[1].read_bytes()
            return dict(qpa="wayland", aurora=False, document=hashlib.sha256(content).hexdigest())

        def changed(cmd, env, receipt, *, monitor):
            result = observed(cmd, env, receipt, monitor=monitor)
            cmd[1].write_bytes(b"")
            return result

        with patch("steady.observe", side_effect=observed):
            measure("test", "wayland", 128, 100, False)
            with self.assertRaisesRegex(ValueError, "tema"):
                measure("test", "wayland", 128, 100, True)
        with patch("steady.observe", side_effect=changed), self.assertRaisesRegex(ValueError, "archivo"):
            measure("test", "wayland", 128, 100, False)
