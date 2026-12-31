"""Una fila resaltada no basta para acreditar la consulta de un atajo."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from palette_shortcut import INSERT_LINES, STATIONARY, copy_binding, validate, wait_for_editor


class PaletteShortcutTest(unittest.TestCase):
    def read(self, name):
        path = Path(__file__).parent / "phase76g" / "palette" / f"{name}.json"
        return json.loads(path.read_text("utf8"))

    @patch("palette_shortcut.sleep")
    def test_require_an_active_document_before_typing_the_command(self, sleep):
        screen = Mock()
        screen.focused.return_value = True
        screen.title.side_effect = ["project - Visual Studio Code", "alpha.txt — VRS"]
        wait_for_editor(screen)
        sleep.assert_called_once()
        with patch("palette_shortcut.monotonic", side_effect=[0, 8]):
            with self.assertRaisesRegex(ValueError, "alpha.txt"):
                wait_for_editor(screen)
        screen.focused.return_value = False
        with self.assertRaisesRegex(ValueError, "alpha.txt"):
            wait_for_editor(screen)

    @patch("palette_shortcut.sleep")
    @patch("palette_shortcut.xd")
    def test_wait_for_matching_row_before_capturing_the_table(self, keys, _sleep):
        screen = Mock()
        screen.focused.return_value = True
        screen.title.return_value = "alpha.txt — VRS"
        _, command, key = INSERT_LINES[0]
        match = json.dumps(dict(command=command, key=key))
        different = json.dumps(dict(command=command, key="ctrl+enter"))
        screen.clipboard.side_effect = ["Insert Line Above", different, match]
        self.assertEqual(copy_binding(screen, command, key)["clipboard"], match)
        self.assertEqual(keys.call_count, 3)
        screen.clipboard.side_effect = None
        screen.clipboard.return_value = different
        keys.reset_mock()
        self.assertEqual(copy_binding(screen, command, key)["clipboard"], different)
        self.assertEqual(keys.call_count, 5)
        screen.focused.return_value = False
        keys.reset_mock()
        self.assertFalse(copy_binding(screen, command, key)["focus"])
        self.assertEqual(keys.call_count, 1)

    def test_insert_line_shortcuts_open_the_binding_and_leave_the_document_unchanged(self):
        folder = Path(__file__).parent / "phase76g/line-commands"
        for name in ("qt", "reference"):
            states = json.loads((folder / f"{name}.json").read_text("utf8"))
            validate(states, cases=INSERT_LINES)
            states[0], states[2] = states[2], states[0]
            with self.assertRaisesRegex(ValueError, "insertLineBefore"):
                validate(states, cases=INSERT_LINES)
        before = json.loads((folder / "before.json").read_text("utf8"))
        with self.assertRaisesRegex(ValueError, "insertLineBefore"):
            validate(before, cases=INSERT_LINES)

    def test_stationary_pointer_opens_the_hovered_command(self):
        directory = Path(__file__).parent / "phase76g/palette-hover"
        for version in ("reference", "qt", "before"):
            states = json.loads((directory / (version + ".json")).read_text("utf8"))
            if version == "before":
                with self.assertRaisesRegex(ValueError, "focusSideBar"):
                    validate(states, cases=STATIONARY)
            else:
                validate(states, cases=STATIONARY)
        # La asignación de la fila seleccionada también sería un error.
        with self.assertRaisesRegex(ValueError, "focusSideBar"):
            validate(self.read("qt")[:2], cases=STATIONARY)

    def test_recorded_shortcuts(self):
        validate(self.read("reference"))
        validate(self.read("qt"))
        with self.assertRaises(ValueError):
            validate(self.read("before"))

    def test_copy_requires_id_and_key_even_if_unassigned(self):
        for i, field in ((0, "command"), (0, "key"), (2, "key")):
            states = self.read("qt")
            data = json.loads(states[i]["clipboard"])
            del data[field]
            states[i]["clipboard"] = json.dumps(data)
            with self.subTest(i=i, field=field), self.assertRaises(ValueError):
                validate(states)

    def test_focus_and_return_to_editor_are_required(self):
        for i, field, value in ((0, "focus", False), (1, "title", "b.txt — VRS"),
                                (3, "clipboard", "x")):
            states = self.read("qt")
            states[i][field] = value
            with self.subTest(i=i), self.assertRaises(ValueError):
                validate(states)
        with self.assertRaises(ValueError):
            validate(self.read("qt")[:-1])
