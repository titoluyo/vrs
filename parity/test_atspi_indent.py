import json
from pathlib import Path
import unittest

from atspi_indent import ACTION, WIDTH, validate


class IndentReaderTest(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "phase76g/indent-width/reader.json"
        data = json.loads(path.read_text("utf8"))
        self.states = data["states"]
        self.messages = [part["message"] for part in data["audio"]]

    def test_focus_selection_and_speech(self):
        validate(self.states, self.messages)

    def test_previous_field_spoken_after_switch(self):
        self.messages.insert(self.messages.index(WIDTH) + 1, ACTION)
        with self.assertRaisesRegex(ValueError, "Anuncio"):
            validate(self.states, self.messages)

    def test_lost_selection(self):
        self.states["widths"]["views"][0]["selected"] = ""
        with self.assertRaisesRegex(ValueError, "widths"):
            validate(self.states, self.messages)

    def test_hidden_row_still_focused(self):
        self.states["applied"]["focus"].append(["3", None])
        with self.assertRaisesRegex(ValueError, "applied"):
            validate(self.states, self.messages)

    def test_escape_cannot_apply_pending_mode(self):
        self.states["cancelled"]["button"] = self.states["editor"]["button"]
        with self.assertRaisesRegex(ValueError, "cancelled"):
            validate(self.states, self.messages)
