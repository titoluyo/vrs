"""P06 espera el guardado de Code sin aceptar cambios de foco o documento."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

from indent import (
    INSERT_LINES, LINE_CASES, check_document, enter, insert_and_mark, save_changed,
    shift_delete, validate_status, wait_status,
)


class IndentTest(unittest.TestCase):
    def test_widths_tabs_and_trim_match_reference_bytes(self):
        path = Path(__file__).parent / "phase76g/indent-width/code.json"
        states = json.loads(path.read_text("utf8"))
        validate_status(states)
        for key in states:
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_status({**states, key: states[key].replace("\r", "")})

    @patch("indent.sleep")
    def test_wait_until_widths_replace_actions(self, sleep):
        actions = Image.new("RGB", (1280, 800), "#222222")
        actions.putpixel((723, 54), (4, 57, 94))
        ready = actions.copy()
        ready.putpixel((723, 18), (49, 49, 49))
        widths = actions.copy()
        widths.putpixel((360, 212), (204, 204, 204))
        screen = Mock()
        frames = iter([actions, ready, ready, widths])
        screen.capture.side_effect = lambda path: next(frames).save(path)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "status.png"
            wait_status(screen, path, False, wait_theme=True)
            wait_status(screen, path, True)
        self.assertEqual(sleep.call_count, 2)

    @patch("indent.sleep")
    def test_wait_for_save(self, sleep):
        screen = Mock()
        screen.focused.return_value = True
        screen.title.side_effect = ["● a.txt — project", "a.txt — project"]
        check_document(screen, "block")
        sleep.assert_called_once()

    @patch("indent.sleep")
    def test_recovery_editor_must_clear_its_own_dirty_indicator(self, sleep):
        screen = Mock()
        screen.focused.return_value = True
        screen.title.side_effect = ["* a.txt — vrs", "a.txt — vrs"]
        check_document(screen, "above_first")
        sleep.assert_called_once()
        screen.title.side_effect = None
        screen.title.return_value = "* a.txt — vrs"
        with patch("indent.monotonic", side_effect=[0, 4]), self.assertRaises(ValueError):
            check_document(screen, "above_first")

    def test_fail_if_a_different_tab_has_focus(self):
        for focused, title in [(False, "a.txt"), (True, "b.txt"), (True, "a.txt.bak"), (True, "● b.txt")]:
            with self.subTest(focused=focused, title=title):
                screen = Mock()
                screen.focused.return_value = focused
                screen.title.return_value = title
                with self.assertRaisesRegex(ValueError, "block"):
                    check_document(screen, "block")

    @patch("indent.monotonic", side_effect=[0, 3])
    def test_unsaved_file_fails_at_deadline(self, _clock):
        screen = Mock()
        screen.focused.return_value = True
        screen.title.return_value = "● a.txt — project"
        with self.assertRaisesRegex(ValueError, "block"):
            check_document(screen, "block")

    @patch("indent.xd")
    @patch("indent.monotonic", side_effect=[0, 4])
    def test_clean_title_alone_cannot_confirm_a_save(self, _clock, keys):
        screen, path = Mock(), Mock()
        screen.focused.return_value = True
        screen.title.return_value = "a.txt"
        path.read_bytes.return_value = b"same"
        with self.assertRaisesRegex(ValueError, "end"):
            save_changed(screen, path, "end", "Return")
        keys.assert_called_once_with("key", "--delay", 92, "Return", "ctrl+s")

    @patch("indent.focus_editor")
    @patch("indent.sleep")
    @patch("indent.xd")
    @patch("indent.save_changed")
    def test_rapid_save_only_accelerates_confirmation(self, save, keys, _sleep, _focus):
        key = "ctrl+Return"
        for rapid, delay in [(False, 92), (True, 1)]:
            with self.subTest(rapid=rapid):
                save.reset_mock()
                save.side_effect = ["a\r\n", "a\r\nx", "a\r\n", "a"]
                with tempfile.TemporaryDirectory() as folder:
                    insert_and_mark(
                        Mock(), Path(folder), "a", {"below": [key]},
                        commands={key: "Insert Line Below"}, rapid_save=rapid,
                    )
                self.assertEqual(
                    [(call.args[3:], call.kwargs) for call in save.call_args_list],
                    [(("Return",), {"delay": delay}), (("x",), {}), (("ctrl+z",), {}), (("ctrl+z",), {})],
                )
                keys.assert_called_with("type", "--delay", 25, "Insert Line Below")

    @patch("indent.xd")
    @patch("indent.save_changed")
    def test_enter_requires_both_undo_states(self, save, _keys):
        screen = Mock()
        screen.focused.return_value = True
        screen.title.return_value = "a.txt"
        for undo, original in [("bad", "a"), ("a\r\n", "bad")]:
            with self.subTest(undo=undo, original=original):
                save.side_effect = ["a\r\n", "a\r\nx", undo, original]
                with self.assertRaisesRegex(ValueError, "dos estados en end"):
                    enter(screen, Path("example"), "a")

    @patch("indent.sleep")
    @patch("indent.xd")
    @patch("indent.save_changed")
    def test_undo_cut_requires_original_bytes_and_unchanged_clipboard(self, save, _keys, _sleep):
        screen = Mock()
        screen.focused.return_value = True
        screen.title.return_value = "a.txt"
        for undo, clipboard in [("a\nb", "a\r\n"), ("a\r\nb", "BASE")]:
            with self.subTest(undo=undo, clipboard=clipboard):
                save.side_effect = ["b", undo]
                screen.clipboard.side_effect = ["a\r\n", clipboard]
                with self.assertRaisesRegex(ValueError, "portapapeles en first"):
                    shift_delete(screen, Path("example"), "a\r\nb")


class InsertLineTest(unittest.TestCase):
    def test_reference_keeps_every_line_and_marks_the_new_cursor(self):
        reference = Path(__file__).parent / "phase76g/insert-line/reference.json"
        states = json.loads(reference.read_bytes())
        positions = {
            "above_first": (0, 0), "above_spaces": (1, 2),
            "below_start": (2, 4), "below_middle": (2, 4),
            "below_mixed": (4, 4), "above_blank": (4, 4),
            "below_last": (6, 0), "forward": (3, 4), "reverse": (1, 2),
            "forward_above": (2, 4), "reverse_below": (2, 4),
        }
        self.assertEqual(set(positions), set(LINE_CASES))
        self.assertEqual(set(states), set(LINE_CASES))
        for name, (row, column) in positions.items():
            with self.subTest(name=name):
                rows = INSERT_LINES.split("\r\n")
                rows.insert(row, " " * column)
                self.assertEqual(states[name]["split"], "\r\n".join(rows))
                rows[row] += "x"
                self.assertEqual(states[name]["marked"], "\r\n".join(rows))

    def test_both_editors_reproduce_all_six_reference_traces(self):
        folder = Path(__file__).parent / "phase76g/insert-line"
        reference = hashlib.sha256((folder / "reference.json").read_text("utf8").encode()).hexdigest()
        original = hashlib.sha256(INSERT_LINES.encode()).hexdigest()
        samples = json.loads((folder / "samples.json").read_bytes())
        expected = dict.fromkeys(("reference1", "reference2", "reference3", "qt", "egui"), reference)
        for profile in ("x11", "wayland"):
            self.assertEqual(samples[profile]["states"], expected)
            self.assertEqual(samples[profile]["restored"], original)
            self.assertEqual(samples[profile]["meta"]["binary"], samples["executables"]["qt"])
