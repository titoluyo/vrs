"""Regresiones de selección y anuncios sin iniciar la sesión de escritorio en CI."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atspi_unicode import (
    ANNOUNCEMENTS, check, check_characters, check_cursor, check_phrases, reader_events, valid_removal,
)
from reader_files import SAMPLES, verify_samples, write_samples

ROOT = Path(__file__).parent / "phase76g" / "orca" / "unicode"


def record():
    return json.loads((ROOT / "unicode.json").read_bytes())


class UnicodeSelectionTest(unittest.TestCase):
    def test_fixture_preserves_existing_files_and_detects_newlines(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_samples(root)
            verify_samples(root)
            sample = root / SAMPLES[0][0]
            changed = sample.read_bytes().replace(b"\r\n", b"\n")
            sample.write_bytes(changed)
            with self.assertRaises(ValueError):
                verify_samples(root)
            with self.assertRaises(FileExistsError):
                write_samples(root)
            self.assertEqual(sample.read_bytes(), changed)

    def test_three_rounds_per_profile(self):
        data = record()
        self.assertTrue(check(data))
        self.assertEqual([s["selection"] for s in data["states"]], [[4, 9], [5, 7], [4, 9]])
        self.assertEqual(data["states"][0], data["states"][-1])
        runs = json.loads((ROOT / "unicode-runs.json").read_bytes())
        digest = sha256((ROOT / "unicode.json").read_text("utf8").encode()).hexdigest()
        for profile in ("x11", "wayland"):
            self.assertEqual(runs[profile], [digest] * 3)

    def test_each_position_returns_three_complete_graphemes_or_empty_neighbors(self):
        path = ROOT.parent.parent / "reader-lines/atspi-characters.json"
        states = json.loads(path.read_bytes())
        for index, rows in zip((0, 1, 0), states, strict=True):
            check_characters(index, rows)
        self.assertEqual(states[0], states[2])
        # Sustituto bajo del globo, seguido de CRLF. Un lector debe recibir
        # el carácter entero y no la segunda unidad por separado.
        self.assertEqual(states[0][8][1:], [[7, 9, "🌍"], [9, 11, "\r\n"]])
        states[0][8][1][0] = 8
        with self.assertRaisesRegex(ValueError, "UTF-16 8"):
            check_characters(0, states[0])
        with self.assertRaisesRegex(ValueError, "Faltan"):
            check_characters(1, states[1][:-1])

    def test_character_runs_and_speech(self):
        root = ROOT.parent.parent / "reader-lines"
        data = json.loads((root / "character-runs.json").read_bytes())
        for key, path in (("states", ROOT / "unicode.json"), ("characters", root / "atspi-characters.json")):
            self.assertEqual(data[key], sha256(path.read_text("utf8").encode()).hexdigest())
        for profile in ("x11", "wayland"):
            runs = data["profiles"][profile]
            self.assertEqual(len(runs), 3)
            for run in runs:
                self.assertEqual([row["message"] for row in run["voice"]], ANNOUNCEMENTS)
                self.assertTrue(all(row["samples"] > 0 and row["peak"] > 0 for row in run["voice"]))

    def test_words_and_sentences_include_line_breaks_and_stop_at_end(self):
        root = ROOT.parent.parent / "reader-lines"
        path = root / "atspi-phrases.json"
        states = json.loads(path.read_bytes())
        for index, row in zip((0, 1, 0), states, strict=True):
            check_phrases(index, row)
        self.assertEqual(states[0], states[2])
        for change in (dict(separator=[6, 9, " 🌍"]), dict(alias=[11, 14, "dos"]),
                       dict(word_end=[14, 14, ""]), dict(accent=[4, 5, "e"])):
            with self.assertRaises(ValueError):
                check_phrases(0, states[0] | change)
        runs = json.loads((root / "phrase-runs.json").read_bytes())
        digest = sha256(path.read_text("utf8").encode()).hexdigest()
        for profile in ("x11", "wayland"):
            self.assertEqual(len(runs[profile]), 3)
            for run in runs[profile]:
                self.assertEqual(run["phrases"], digest)
                self.assertEqual([r["message"] for r in run["voice"]], ANNOUNCEMENTS)
                self.assertTrue(all(r["samples"] > 0 and r["peak"] > 0 for r in run["voice"]))

    def test_atspi_cursor_follows_the_active_selection_across_tabs(self):
        root = ROOT.parent.parent / "reader-lines"
        path = root / "atspi-cursor.json"
        states = json.loads(path.read_bytes())
        for index, rows in zip((0, 1, 0), states, strict=True):
            check_cursor(index, rows)
        self.assertEqual(states[0], states[-1])
        for position in range(4):
            wrong = states[0].copy()
            wrong[position] = states[1][position]
            with self.assertRaisesRegex(ValueError, "cursor"):
                check_cursor(0, wrong)
        runs = json.loads((root / "cursor-runs.json").read_bytes())
        digest = sha256(path.read_text("utf8").encode()).hexdigest()
        for profile in ("x11", "wayland"):
            self.assertEqual(len(runs[profile]), 3)
            for run in runs[profile]:
                self.assertEqual(run["cursor"], digest)
                self.assertEqual([r["message"] for r in run["voice"]], ANNOUNCEMENTS)
                self.assertTrue(all(r["samples"] > 0 and r["peak"] > 0 for r in run["voice"]))

    def test_lost_selection_or_stale_announcement(self):
        data = record()
        data["states"][-1]["selected"] = ""
        self.assertFalse(check(data))
        data = record()
        data["orca"][-2] = data["orca"][2]
        self.assertFalse(check(data))
        data = record()
        data["states"][1]["selection"] = [4, 6]
        self.assertFalse(check(data))

    def test_reader_receives_one_removal_per_close(self):
        root = ROOT.parent.parent
        report = json.loads((root / "tab-exit/removal.json").read_bytes())
        self.assertNotEqual(report["control"], report["candidate"])
        files = sha256((ROOT / "unicode.json").read_text("utf8").encode()).hexdigest()
        characters = sha256((root / "reader-lines/atspi-characters.json").read_text("utf8").encode()).hexdigest()
        for profile in ("x11", "wayland"):
            runs = report["profiles"][profile]
            old = runs["before"]
            self.assertEqual((old["source"], old["child"]), ("null", "PageTab"))
            self.assertEqual((old["orca_removed"], old["reader_warnings"]), (0, 1))
            self.assertFalse(valid_removal(old["observer"]))
            self.assertEqual(len(runs["after"]), 3)
            for run in runs["after"]:
                self.assertTrue(valid_removal(run["observer"]))
                self.assertEqual((run["source"], run["child"]), ("PageTabList", "PageTab"))
                self.assertEqual((run["orca_removed"], run["reader_warnings"]), (1, 0))
                self.assertEqual((run["files"], run["characters"]), (files, characters))
                self.assertEqual(len(run["voice_samples"]), len(ANNOUNCEMENTS))
                self.assertTrue(all(count > 0 for count in run["voice_samples"]))

    def test_removal_rejects_wrong_target_duplicates_and_replaced_survivor(self):
        path = ROOT.parent.parent / "tab-exit/removal.json"
        row = json.loads(path.read_bytes())["profiles"]["x11"]["after"][0]["observer"]
        event, = row["events"]
        self.assertTrue(valid_removal(dict(row, events=[dict(event, index=0)])))
        for change in (dict(same_bar=False), dict(same_tab=False), dict(index=1)):
            self.assertFalse(valid_removal(dict(row, events=[event | change])))
        self.assertFalse(valid_removal(dict(row, events=[event, event])))
        self.assertFalse(valid_removal(dict(row, survivor=False)))

    def test_only_collapse_repeated_selection_queries(self):
        name = "Editor de texto otro.txt, grupo 0"
        title = f"SPEECH OUTPUT: '{name} text.'"
        selected = f"AXText: Selected text of [text: '{name}'] '東京' (5-7)"
        log = "\n".join([title, selected, selected, "SPEECH OUTPUT: 'selected'", title, selected])
        self.assertEqual(reader_events(log), [[name], [name, "東京", 5, 7]] * 2)
        orca51 = (log.replace(" text.'", " text'").replace("'] '東京' (5-7)", "' (0x7fee7f480480)]'東京' (5 - 7)"))
        self.assertNotEqual(orca51, log)
        self.assertEqual(reader_events(orca51), reader_events(log))
