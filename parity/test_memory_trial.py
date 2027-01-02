import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from memory_report import report
from memory_trial import Cocoa, sample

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
