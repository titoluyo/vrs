"""Regresión del arranque de Qt sin una sesión gráfica en CI."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_start import check, check_close, check_reader, reader_events
from atspi_tabs import tab_label
from orca_wayland import MESSAGES

ROOT = Path(__file__).parent / "phase76g" / "blank-start"


def read(name):
    return json.loads((ROOT / name).read_text("utf8"))


def digest(name):
    return sha256((ROOT / name).read_text("utf8").encode()).hexdigest()


class StartTest(unittest.TestCase):
    def test_direct_open_does_not_create_a_transient_close_action(self):
        before = read("before-file.json")
        after = read("file.json")
        self.assertFalse(check(before))
        self.assertTrue(check(after))
        self.assertEqual(dict(before, initial_close=0), after)
        self.assertFalse(check(dict(after, saved="")))
        self.assertFalse(check(dict(after, missing={"EditableText": 1})))

    def test_only_explicit_untitled_documents_have_a_selected_tab(self):
        before = read("before-folder.json")
        after = read("folder.json")
        self.assertTrue(check(after))
        self.assertFalse(check(dict(after, selected=before["selected"])))
        self.assertFalse(check(dict(after, editors=before["editors"])))
        self.assertFalse(check(dict(after, selected=[[], [], []])))
        self.assertFalse(check(dict(after, mode="unknown")))

    def test_both_profiles_preserve_three_repetitions(self):
        runs = read("runs.json")
        self.assertNotEqual(runs["before"], runs["after"])
        for platform in ("x11", "wayland"):
            for mode in ("file", "folder"):
                evidence = runs[platform][mode]
                self.assertEqual(evidence["control"], digest(f"before-{mode}.json"))
                self.assertEqual(evidence["trials"], [digest(f"{mode}.json")] * 3)

    def test_untitled_numbers_follow_the_three_reference_runs(self):
        sequence = read("runs.json")["untitled"]
        refs = read("../untitled/actions.json")["ref"]["samples"]
        self.assertEqual(len(sequence), 11)
        self.assertEqual(len(refs), 3)
        for ref in refs:
            self.assertEqual([(key, title.split()[0]) for key, title in sequence],
                             [(key, title.split()[0]) for key, title in ref])

    def test_close_rejects_missing_or_invalid_accessible_objects(self):
        lines = ["qt.accessibility.cache: insert - id: 42 iface: QAccessibleInterface(0x1 role=PageTab)"]
        self.assertTrue(check_close(lines))
        for warning in ("Could not find accessible on path:", "Accessible invalid:"):
            self.assertFalse(check_close([*lines, f"{warning} /org/a11y/atspi/accessible/42"]))
        with self.assertRaises(ValueError):
            check_close([])

    def test_close_preserves_the_document_and_notifies_the_reader(self):
        runs = read("../tab-exit/runs.json")
        for platform in ("x11", "wayland"):
            cases = runs[platform]
            self.assertEqual(cases["control"]["trace"], digest("file.json"))
            self.assertGreater(cases["control"]["missing"]["PageTab"], 0)
            for name in ("after1", "after2", "after3"):
                record = cases[name]
                self.assertEqual(record["trace"], digest("file.json"))
                self.assertEqual(record["removed"], 1)
                self.assertEqual(record["missing"], {})
                self.assertEqual(record["invalid"], 0)

    def test_reader_keeps_the_editor_after_both_selection_notifications(self):
        runs = read("../tab-focus/runs.json")
        self.assertEqual(runs["before"], read("../tab-exit/runs.json")["after"])
        self.assertNotEqual(runs["before"], runs["after"])
        for platform in ("x11", "wayland"):
            cases = runs[platform]
            control = cases["control"]["reader"]
            self.assertEqual(control["transfers"], 2)
            self.assertFalse(check_reader(control))
            self.assertFalse(check_reader(cases["pilot"]["reader"]))
            for name in ("after1", "after2", "after3", "complete"):
                trial = cases[name]
                self.assertTrue(trial["valid"])
                self.assertEqual(trial["trace"], digest("file.json"))
                self.assertTrue(check_reader(trial["reader"]))
            final = cases["complete"]["reader"]
            self.assertFalse(check_reader(dict(final, selection=0)))
            self.assertFalse(check_reader(dict(final, messages=[])))

    def test_names_preserve_two_groups_and_activation_by_role(self):
        data = read("../tab-focus/runs.json")
        self.assertGreater(data["split"]["tabs"]["speech"], 0)
        tabs = read("../orca/tabs/runs.json")
        for run in ("divide", "repeat-split"):
            result = data[run]
            self.assertEqual(result["binary"], data["after"])
            self.assertTrue(result["direct_focus"])
            self.assertEqual(result["tabs"], dict(selection=0, focus=0, speech=0))
            self.assertEqual(result["voice"], MESSAGES)
            self.assertEqual(result["sha256"], tabs["sha256"])
        self.assertFalse(data["repeat-split"]["interrupted"])
        self.assertEqual(data["press"]["action"], digest("../orca/tabs/action.json"))
        self.assertEqual(data["paths"], read("../tab-labels/orca.json")["reports"][0])
        for profile in ("x11", "wayland"):
            self.assertEqual(data[profile]["scroll"], digest("../scale/reveal/candidate.json"))

    def test_tab_identity_requires_a_file_and_the_expected_group(self):
        self.assertEqual(tab_label("Editor de texto A & B, grupo 0, grupo 3", 3), "A & B, grupo 0")
        for bad in ("A & B", "Editor de texto , grupo 0", "Editor de texto A & B, grupo 3", None):
            with self.assertRaises(ValueError):
                tab_label(bad)

    def test_tab_announcements_include_context_and_standalone_speech(self):
        log = """Changing locus of focus from [text] to [page tab: 'nota.txt']
SPEECH OUTPUT: 'Editor de texto nota.txt, grupo 0 page tab.'
SPEECH OUTPUT: 'nota.txt page tab'
SPEECH OUTPUT: 'Editor de texto nota.txt, grupo 0 text.'
SPEECH OUTPUT: 'uno.'
SPEECH OUTPUT: '/path/to/private/nota.txt'"""
        events = reader_events(log)
        self.assertEqual(events["transfers"], 1)
        self.assertEqual(events["speech"], 2)
        self.assertEqual(events["messages"], ["Editor de texto nota.txt, grupo 0 text", "uno"])
