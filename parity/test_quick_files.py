"""P04 comprueba archivo, foco y texto en cada apertura."""

import json
import unittest
from unittest.mock import patch

import quick_cycle
import quick_location
from quick_regions import measure
from pathlib import Path

from quick_files import PATH_QUERIES, QUERIES, SAMPLES, validate


class QuickFilesTest(unittest.TestCase):
    def setUp(self):
        self.states = [
            dict(query=query, focus=True, title=Path(path).name + " — VRS", clipboard=SAMPLES[path])
            for query, path in QUERIES.items()
        ]

    def test_consecutive_targets_must_differ(self):
        validate(self.states)
        for earlier, later in zip(self.states, self.states[1:]):
            self.assertNotEqual(earlier["clipboard"], later["clipboard"])

    def test_title_alone_does_not_prove_opening(self):
        for field, value in (("focus", False), ("title", "aa-scope.rs — VRS"),
                             ("clipboard", "prefixed"), ("query", "src/qo")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate([*self.states[:-1], {**self.states[-1], field: value}])
        with self.assertRaises(ValueError):
            validate(self.states[:-1])

    def test_matching_name_after_two_arrows_is_a_failure(self):
        states = [
            dict(query=query, focus=True, title=Path(path).name + " — VRS", clipboard=SAMPLES[path])
            for query, path in PATH_QUERIES.items()
        ]
        validate(states, PATH_QUERIES)
        states[0].update(title="scope.rs — VRS", clipboard="scope")
        with self.assertRaisesRegex(ValueError, "quick_open.rs"):
            validate(states, PATH_QUERIES)


class QuickRegionsTest(unittest.TestCase):
    @patch("quick_regions.read", side_effect=[{"a": "hash"}, {"a": "other"}])
    def test_different_project_is_rejected_before_comparing(self, _read):
        with self.assertRaisesRegex(ValueError, "Proyecto distinto"):
            list(measure(Path("old"), Path("new"), []))


class QuickLocationTest(unittest.TestCase):
    def recorded(self, name):
        path = Path(__file__).parent / "phase76g" / "locations" / f"{name}.json"
        return json.loads(path.read_text("utf8"))

    def test_recorded_openings(self):
        for name in ("reference", "qt"):
            quick_location.validate(self.recorded(name))
        with self.assertRaises(ValueError):
            quick_location.validate(self.recorded("before"))

    def test_correct_filename_is_insufficient(self):
        states = self.recorded("qt")
        for field, value in (("clipboard", "Afin"), ("focus", False), ("key", "ctrl+Return")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                quick_location.validate([*states[:2], {**states[2], field: value}, *states[3:]])
        with self.assertRaises(ValueError):
            quick_location.validate(states[:-1])


class QuickCycleTest(unittest.TestCase):
    def recorded(self, name):
        path = Path(__file__).parent / "phase76g" / "quick-cycle" / f"{name}.json"
        return json.loads(path.read_text("utf8"))

    def test_recent_file_and_highlight(self):
        for name in ("reference", "qt"):
            quick_cycle.validate(self.recorded(name))
        with self.assertRaises(ValueError):
            quick_cycle.validate(self.recorded("before"))

    def test_cancelling_must_preserve_the_document_and_show_the_movement(self):
        states = self.recorded("qt")
        for change in (dict(selected=[0]), dict(cancel=False), dict(count=1),
                       dict(title="zz-ash.txt — VRS"), dict(clipboard="ash"), dict(focus=False)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                quick_cycle.validate([*states[:6], {**states[6], **change}, *states[7:]])
        with self.assertRaises(ValueError):
            quick_cycle.validate(states[:-1])
