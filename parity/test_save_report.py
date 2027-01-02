import json
from pathlib import Path
import unittest

from reference_archive import ARCHIVES
from save_report import report

ROOT = Path(__file__).parent / "phase76g/save-trial"


class SaveReportTests(unittest.TestCase):
    def test_both_linux_sessions_use_the_same_packages(self):
        packages = json.loads((ROOT.parent / "debian13/groups/packages.json").read_bytes())
        for qpa in ("xcb", "wayland"):
            data = json.loads((ROOT / f"{qpa}.json").read_bytes())
            self.assertEqual(len(list(report(data))), 7)
            self.assertEqual(data[0]["qpa"], qpa)
            self.assertEqual(data[0]["binary"], packages["vrs-desktop"]["binary"])
            self.assertEqual(data[2]["binary"], packages["vrs-qt"]["binary"])

    def test_bad_save_or_missing_samples_are_rejected(self):
        for mutate in (
            lambda data: data.pop(),
            lambda data: data[2].update(binary=data[0]["binary"]),
            lambda data: data[1].update(qpa="windows"),
            lambda data: data[1]["rows"][1].update(final="a" * 64),
            lambda data: data[1]["rows"][1].update(profile="new"),
            lambda data: data[2]["rows"][0].update(peak_kib=0),
            lambda data: data[0]["rows"][0].update(selection_attempts=4),
            lambda data: data[1]["rows"][0].update(dirty_ms=[1, 2, 100000]),
            lambda data: data[2]["rows"][1].update(idle_pct=float("nan")),
            lambda data: data[0]["rows"][0].update(first_save_ms=500),
            lambda data: data[0]["rows"][0]["saves_ms"].pop(),
        ):
            data = json.loads((ROOT / "wayland.json").read_bytes())
            mutate(data)
            with self.assertRaises(ValueError):
                list(report(data))

    def test_rotations_require_three_matching_rounds_and_document(self):
        for mutate in (
            lambda data: data["rounds"].pop(),
            lambda data: data.update(kib=1024),
            lambda data: data["rounds"][1].reverse(),
            lambda data: data["rounds"][2][0].update(binary="c" * 64),
            lambda data: data["rounds"][1][0].update(qpa="wayland"),
        ):
            rounds = []
            for i in range(3):
                records = json.loads((ROOT / "xcb.json").read_bytes())
                rounds.append(records[i:] + records[:i])
            data = dict(kib=100, width=128, rounds=rounds)
            self.assertEqual(len([line for line in report(data) if not line.startswith("Revisar")]), 31)
            mutate(data)
            with self.assertRaises(ValueError):
                list(report(data))

    def test_document_sizes_use_the_same_linux_executables(self):
        for qpa in ("xcb", "wayland"):
            baseline = json.loads((ROOT / f"{qpa}.json").read_bytes())
            for label, kib, width in (
                ("rotated", 100, 128), ("medium", 1024, 128), ("long", 10240, 65536),
                ("100-65536", 100, 65536), ("1024-65536", 1024, 65536),
                ("10240-128-selected", 10240, 128),
            ):
                data = json.loads((ROOT / f"{qpa}-{label}.json").read_bytes())
                self.assertEqual((data["kib"], data["width"]), (kib, width))
                self.assertGreaterEqual(len(list(report(data))), 31)
                for turn in data["rounds"]:
                    for item in turn:
                        for row in item["rows"]:
                            self.assertEqual("dirty_ms" in row, label.endswith("selected"))
                            self.assertEqual("selection_attempts" in row, label.endswith("selected"))
                for pilot, first in zip(baseline, data["rounds"][0], strict=True):
                    self.assertEqual(first["binary"], pilot["binary"])
                    self.assertEqual(first["qpa"], qpa)

    def test_alert_only_when_all_qt_samples_exceed_the_control(self):
        data = json.loads((ROOT / "xcb-rotated.json").read_bytes())
        for turn in data["rounds"]:
            for item in turn:
                item["rows"][0]["idle_pct"] = 20 if item["editor"] == "qt" else 10
        self.assertTrue(any(line.startswith("Revisar new CPU") for line in report(data)))
        data["rounds"][0][2]["rows"][0]["idle_pct"] = 10
        self.assertFalse(any(line.startswith("Revisar new CPU") for line in report(data)))

    def test_native_architectures_do_not_interchange_receipts(self):
        for runner, other in (("macos-15", "macos-15-intel"), ("macos-15-intel", "macos-15")):
            data = json.loads((ROOT / f"{runner}.json").read_bytes())
            self.assertEqual(data["labels"], [runner])
            self.assertEqual(len(list(report(data))), 7)
            with self.assertRaises(ValueError):
                list(report(data | {"labels": [other]}))

    def test_mac_requires_both_selections_and_reference_title(self):
        for editor, key in ((0, "selection_attempts"), (1, "dirty_ms"), (2, "repeat_attempts")):
            data = json.loads((ROOT / "macos-15.json").read_bytes())
            self.assertEqual(len(list(report(data))), 7)
            data["records"][editor]["rows"][0].pop(key)
            with self.assertRaises(ValueError):
                list(report(data))

    def test_windows_client_unresolved_intervals_remain_visible(self):
        data = json.loads((ROOT / "windows-11-arm.json").read_bytes())
        self.assertEqual(data["labels"], ["windows-11-arm"])
        self.assertEqual(sum(line.count("sin_resolver") for line in report(data)), 2)
        code = data["records"][1]
        self.assertTrue(all(row["focused_at_close"] for row in code["rows"]))
        code["rows"][0]["saves_ms"][1] = -1
        with self.assertRaises(ValueError):
            list(report(data))

    def test_windows_server_is_not_windows_client(self):
        records = json.loads((ROOT / "xcb.json").read_bytes())
        for item in records:
            item.update(reference=ARCHIVES["win32-x64-archive"]["sha256"], index="a" * 64,
                        qpa="windows", arch="x86_64", isolated_desktop=False)
        job = dict(records=records, index="a" * 64, labels=["windows-latest"], conclusion="success")
        self.assertEqual(len(list(report(job))), 7)
        for change in (dict(labels=["windows-11-arm"]), dict(index="b" * 64), dict(conclusion="failure")):
            with self.assertRaises(ValueError):
                list(report(job | change))
