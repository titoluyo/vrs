"""Control de foco, contenido y vida de dos vistas al alternar con un lector."""

import json
from pathlib import Path
import unittest

from atspi_burst import check, selection_order


DATA = Path(__file__).parent / "phase76g/tab-reader/burst.json"


class BurstTests(unittest.TestCase):
    def test_distinguish_tabs_from_other_roles(self):
        event = ("EVENT MANAGER: Queueing object:state-changed:selected for "
                 "[page tab: 'Editor de texto nota.txt a, grupo 0'] in vrs-qt")
        lines = [event, event.replace("page tab", "list item"), event.replace(" a,", " b,")]
        self.assertEqual(selection_order("\n".join(lines)), "ab")

    def test_orca_runs(self):
        data = json.loads(DATA.read_bytes())
        self.assertNotEqual(data["before"]["binary"], data["after"]["binary"])
        sample = data["sample"]
        self.assertTrue(check(sample))
        for profile in ("x11", "wayland"):
            prior = data["before"]["runs"][profile + "-1"]
            self.assertGreater(prior["missing"]["EditableText"], 0)
            self.assertEqual(prior["created"], [16, 16, 16])
            self.assertEqual(prior["order"], sample["order"])
            for n in (1, 2, 3):
                self.assertEqual(data["after"]["runs"][profile + "-" + str(n)], dict(
                    order=sample["order"], created=[0, 0, 0], missing={}, defunct=0,
                ))

    def test_reject_partial_or_stale_results(self):
        sample = json.loads(DATA.read_bytes())["sample"]
        for field, value in (("saved", ["uno", "xdos"]), ("order", sample["order"][:-2]),
                             ("missing", {"Viewport": 1}), ("defunct", 1)):
            with self.subTest(field=field):
                self.assertFalse(check(dict(sample, **{field: value})))
        for field, value in (("created", 1), ("first", sample["initial"])):
            cases = list(sample["cases"])
            cases[1] = dict(cases[1], **{field: value})
            self.assertFalse(check(dict(sample, cases=cases)))
