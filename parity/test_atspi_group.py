"""Comprobar cierres repetidos con dos archivos homónimos y cambios sin guardar."""

import json
from pathlib import Path
import unittest

from atspi_group import check, focus_order


class GroupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "phase76g/tab-reader/groups.json"
        cls.data = json.loads(path.read_bytes())

    def test_orca_releases_groups(self):
        self.assertNotEqual(self.data["before"]["binary"], self.data["after"]["binary"])
        for profile in ("x11", "wayland"):
            before = self.data["before"][profile]
            self.assertFalse(check(before))
            self.assertGreater(before["missing"]["EditableText"], 0)
            self.assertEqual(sum(row["lost"] for row in before["cases"]),
                             sum(before["missing"].values()))
            for version in ("6.8.2", "6.10.3"):
                with self.subTest(profile=profile, version=version):
                    self.assertTrue(check(self.data["after"][version][profile]))

    def test_only_orca_focus_gains(self):
        line = ("Dequeued object:state-changed:focused for [text: 'Editor de texto nota.txt b, "
                "grupo 0'] in vrs-qt (Qt 6.8.2) (1, 0, [text])")
        events = [line, line.replace("(1, 0,", "(0, 0,"), line.replace("Dequeued", "Queueing"),
                  line.replace(" b, grupo 0", ", grupo 4")]
        self.assertEqual(focus_order("\n".join(events)), [0, 4])
        # Orca 51 añade una dirección, distinta en cada consulta, tras el nombre.
        orca51 = [event.replace("'] in", "' (0x7fae34575a40)] in") for event in events]
        self.assertEqual(focus_order("\n".join(orca51)), [0, 4])

    def test_detached_button(self):
        trial = self.data["intermediate"]["wayland"]
        self.assertGreater(trial["missing"]["Button"], 0)
        self.assertFalse(check(trial))
        self.assertTrue(check(self.data["after"]["repeat_wayland"]))

    def test_reject_stale_focus_or_modified_files(self):
        sample = self.data["after"]["6.8.2"]["x11"]
        self.assertFalse(check(dict(sample, focus=sample["focus"][:-1])))
        self.assertFalse(check(dict(sample, saved=["uno", "wzyxdos"])))
        self.assertFalse(check(dict(sample, missing={"Viewport": 1})))
        for key, value in (("after", sample["initial"]), ("other", sample["cases"][0]["other"]),
                           ("lost", 1)):
            with self.subTest(key=key):
                cases = list(sample["cases"])
                cases[1] = dict(cases[1], **{key: value})
                self.assertFalse(check(dict(sample, cases=cases)))
