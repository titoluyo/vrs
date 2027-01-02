import json
import subprocess
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from memory_report import report
from private_memory import bounded, measure
from save_receipt import FIELDS, INPUT, verify
from memory_trial import Cocoa, frames, private_sample, sample

ROOT = Path(__file__).parent / "phase76g/save-trial/memory"


class MemoryTests(unittest.TestCase):
    def test_balanced_order_and_equal_frame(self):
        data = json.loads((ROOT / "xcb.json").read_bytes())
        self.assertEqual([(r["editor"], round(r["median"], 2)) for r in report(data)],
                         [("egui", 97.20), ("qt", 36.76), ("egui", 96.56), ("qt", 36.77)])
        for mutate in (
            lambda s: s["rows"].reverse(),
            lambda s: s["rows"][2]["compact"].update(size=[961, 640]),
            lambda s: s["rows"][1]["normal"]["rss_kib"].pop(),
            lambda s: s["rows"][0]["normal"].update(children=-1),
            lambda s: s.update(document="0" * 64),
            lambda s: s["binaries"].update(qt=s["binaries"]["egui"]),
        ):
            data = json.loads((ROOT / "xcb.json").read_bytes())
            mutate(data)
            with self.assertRaises(ValueError):
                list(report(data))

    def test_memory_notices_match_the_recovered_pair(self):
        paths = sorted(ROOT.glob("macos-*.json"))
        self.assertEqual({p.stem for p in paths}, {"macos-15", "macos-15-intel"})
        for path in paths:
            data = json.loads(path.read_bytes())
            job = {key: data[key] for key in FIELDS}
            payload = {k: v for k, v in data.items() if k not in FIELDS}
            messages = [INPUT, "Dos pares idénticos y arranque de Qt 6.8.2 · SHA-256 de packages.json "
                        + data["index"], "VRS memory " + json.dumps(payload)]
            notes = [dict(annotation_level="notice", message=m) for m in messages]
            verify(data, job, notes)
            for bad in (notes[:-1], notes + [notes[-1]]):
                with self.assertRaises(ValueError):
                    verify(data, job, bad)
            for change in (dict(arch="unknown"), dict(conclusion="failure"),
                           dict(index="invalid"), dict(labels=["windows-latest"])):
                with self.assertRaises(ValueError):
                    list(report(data | change))
            data["rows"][1]["compact"]["rss_kib"][0] += 1
            with self.assertRaises(ValueError):
                verify(data, job, notes)

    @patch("private_memory.subprocess.check_output")
    def test_separate_reader_enforces_a_timeout(self, invoke):
        process = Mock(pid=41)
        process.memory_full_info.return_value.uss = 4096
        self.assertEqual(measure([process, process], PermissionError), 8)
        process.memory_full_info.side_effect = PermissionError
        self.assertEqual(measure([process], PermissionError), "access_denied")
        invoke.side_effect = ["512", "access_denied", subprocess.TimeoutExpired("uss", 8), "0"]
        self.assertEqual(bounded([process]), 512)
        self.assertEqual(invoke.call_args.kwargs["timeout"], 8)
        self.assertEqual(bounded([process]), "access_denied")
        self.assertEqual(bounded([process]), "timeout")
        with self.assertRaises(ValueError):
            bounded([process])

    @patch("memory_trial.bounded")
    def test_private_reading_requires_all_processes_and_stable_window(self, reader):
        driver, app, process = Mock(), Mock(pid=27), Mock()
        app.poll.return_value = None
        driver.focused.return_value = True
        driver.size.return_value = (960, 640)
        process.children.return_value = [process]
        reader.return_value = 8
        self.assertEqual(private_sample(driver, app, process), 8)
        reader.assert_called_once_with((process, process))
        process.children.side_effect = [[], [process]]
        with self.assertRaises(RuntimeError):
            private_sample(driver, app, process)
        data = json.loads((ROOT / "xcb.json").read_bytes())
        data["rows"][0]["compact"]["uss_kib"] = 512
        with self.assertRaises(ValueError):
            list(report(data))

    @patch("memory_trial.private_sample", return_value=2048)
    @patch("memory_trial.sample", side_effect=lambda *args, **kwargs: {})
    def test_cocoa_keeps_the_rss_protocol(self, reading, private):
        self.assertEqual(frames(None, None, None, "Darwin"), ({}, {}))
        private.assert_not_called()
        self.assertEqual(frames(None, None, None, "Linux"), ({}, {"uss_kib": 2048}))
        self.assertEqual([c.kwargs["compact"] for c in reading.call_args_list], [False, True] * 2)

    def test_cocoa_only_resizes_the_target(self):
        driver = Mock()
        driver.script.return_value.stdout = "960, 640\n"
        self.assertEqual(Cocoa.size(driver, 543), (960, 640))
        Cocoa.resize(driver, 543)
        driver.script.assert_called_with("set size of window 1 of (first process whose unix id is 543) to {960, 640}")

    @patch("memory_trial.sleep")
    def test_count_children_and_reject_resize_during_sample(self, sleep):
        driver, app, process = Mock(), Mock(pid=27), Mock()
        app.poll.return_value = None
        driver.focused.return_value = True
        driver.size.return_value = (960, 640)
        process.children.return_value = [process]
        process.memory_info.return_value.rss = 2048
        row = sample(driver, app, process, compact=True)
        self.assertEqual(row["rss_kib"], [4] * 10)
        self.assertEqual(row["children"], 1)
        driver.size.side_effect = [(1040, 720), (1000, 720)]
        with self.assertRaises(RuntimeError):
            sample(driver, app, process, compact=False)

    @patch("memory_trial.sleep")
    def test_resize_rechecks_focus_and_size_before_one_retry(self, sleep):
        for current, attempts in [((960, 640), 1), ((1280, 828), 2)]:
            driver = Mock()
            driver.size.return_value = current
            driver.script.return_value.check_returncode.side_effect = [subprocess.CalledProcessError(1, "set"), None]
            Cocoa.resize(driver, 543)
            driver.focused.assert_called_once_with(543)
            driver.size.assert_called_once_with(543)
            self.assertEqual(driver.script.call_count, attempts)

    @patch("memory_trial.sleep")
    def test_resize_fails_closed_when_not_authorized_or_not_focused(self, sleep):
        for reason in ("(-1743)", "(-25211)", "focus", "twice"):
            driver = Mock()
            driver.focused.return_value = reason != "focus"
            error = subprocess.CalledProcessError(1, "set", stderr=reason)
            driver.script.return_value.check_returncode.side_effect = error
            with self.assertRaises(RuntimeError if reason == "focus" else subprocess.CalledProcessError):
                Cocoa.resize(driver, 543)
            self.assertEqual(driver.script.call_count, 2 if reason == "twice" else 1)
            if reason != "twice":
                driver.size.assert_not_called()
