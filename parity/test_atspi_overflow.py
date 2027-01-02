"""Comprobar los estados accesibles con 15 grupos y solo algunos a la vista."""

import copy
import json
from pathlib import Path
import unittest
from unittest.mock import call, patch, mock_open

from atspi_overflow import check, overlap, sample


class OverflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "phase76g/tab-reader/overflow.json"
        cls.data = json.loads(path.read_bytes())

    def test_recorded_runs(self):
        for profile in ("x11", "wayland"):
            before = self.data["before"][profile]
            self.assertFalse(check(before))
            self.assertTrue(all(row["showing"] for row in before["views"]["last"]))
            for version in ("6.8.2", "6.12.1"):
                with self.subTest(profile=profile, version=version):
                    self.assertTrue(check(self.data["after"][version][profile]))

    def test_reject_wrong_view(self):
        sample = self.data["after"]["6.8.2"]["x11"]
        for change in (
            lambda r: r["views"]["last"].reverse(),
            lambda r: r["views"]["first"][-1].update(showing=True),
            lambda r: r["views"]["first"][0].update(visible=20),
            lambda r: r["views"]["edited"][7].update(text="xuno"),
            lambda r: r["views"]["second"][3].update(focused=True),
            lambda r: r["focus"].pop(),
            lambda r: r.update(saved="xuno"),
            lambda r: r.update(missing={"EditableText": 1}),
        ):
            record = copy.deepcopy(sample)
            change(record)
            self.assertFalse(check(record))

    def test_only_the_close_interval_changes(self):
        with (patch("atspi_overflow.prepare_tabs"), patch("atspi_overflow.send") as send,
              patch("atspi_overflow.observe"), patch("atspi_overflow.sleep") as sleep,
              patch("atspi_overflow.summarize", return_value={}),
              patch.object(Path, "open", mock_open())):
            fast = sample()
            self.assertEqual(fast["close_ms"], 250)
            self.assertEqual(sleep.call_args_list, [call(0.25)] * 28)
            sequence = send.call_args_list.copy()
            sleep.reset_mock()
            send.reset_mock()
            paced = sample(1500)
            self.assertEqual(paced["close_ms"], 1500)
            self.assertEqual(sleep.call_args_list, [call(0.25)] * 14 + [call(1.5)] * 14)
            self.assertEqual(send.call_args_list, sequence)

    def test_clip(self):
        self.assertEqual(overlap([0, 0, 10, 10], [6, 2, 10, 4]), [6, 2, 4, 4])
        self.assertEqual(overlap([0, 0, 10, 10], [10, 0, 5, 5])[2], 0)
