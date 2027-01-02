"""Anotaciones de la referencia P03 de Windows 11."""

from copy import deepcopy
import json
import unittest

from switch_reference import collect, FIELDS, FOLDER, PREFIX


class SwitchReferenceTests(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads((FOLDER / "windows.json").read_bytes())
        self.assertEqual(self.saved["escape"][-1]["file"], "b.txt")
        self.assertEqual(self.saved["up"][-1]["file"], "a.txt")
        self.job = {key: self.saved[key] for key in FIELDS}
        self.rows = [
            dict(trial=kind + str(n), qpa="windows", steps=deepcopy(self.saved[kind]),
                 archive=self.saved["archive"], binary=self.saved["binary"])
            for kind in ("escape", "up") for n in range(1, 4)
        ]

    def notes(self):
        return [dict(annotation_level="notice", message=PREFIX + json.dumps(r)) for r in self.rows]

    def test_all_six_results_required_in_any_order(self):
        notes = self.notes()
        self.assertEqual(collect(self.job, list(reversed(notes))), self.saved)
        for altered in (notes[:-1], notes + notes[:1], notes[:-1] + notes[:1]):
            with self.assertRaises(ValueError):
                collect(self.job, altered)
        for change in (dict(labels=["windows-latest"]), dict(conclusion="failure")):
            with self.assertRaises(ValueError):
                collect(self.job | change, notes)

    def test_reject_archive_change_or_different_undo(self):
        for key in ("binary", "archive"):
            notes = self.notes()
            notes[0]["message"] = notes[0]["message"].replace(self.saved[key], "0" * 64)
            with self.assertRaises(ValueError):
                collect(self.job, notes)
        self.rows[0]["steps"][-1]["file"] = "c.txt"
        with self.assertRaises(ValueError):
            collect(self.job, self.notes())

    def test_reject_inconsistent_active_documents(self):
        for step in self.rows[0]["steps"][-2:]:
            step["file"] = "a.txt" if step["file"] == "b.txt" else "b.txt"
        with self.assertRaisesRegex(ValueError, "repeticiones"):
            collect(self.job, self.notes())
