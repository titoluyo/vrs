"""Resultados de guardar tras un cambio externo y volver a intentarlo."""

import json
from pathlib import Path
import unittest

from atspi_conflict import ERROR, check, speech


class ConflictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((Path(__file__).parent / "phase76g/conflicts/reader.json").read_bytes())

    def test_speech_omits_paths_and_key_echo(self):
        messages = ["s", ERROR, "alert Cambios sin guardar · /personal/nota.txt.",
                    "¿Guardar los cambios de «/personal/nota.txt»?", "Save button.", "Guardado"]
        log = "\n".join(f"SPEECH OUTPUT: '{line}'" for line in messages)
        self.assertEqual(speech(log), [ERROR, "confirm", "Guardado"])

    def test_conflict_and_retry(self):
        self.assertEqual(len({run["binary"] for run in self.data.values()}), 3)
        for backend in ("x11", "wayland"):
            before = self.data["before"][backend]
            trial = self.data["intermediate"][backend]
            self.assertEqual(before["speech"], ["confirm"])
            self.assertGreater(before["invalid"], 0)
            self.assertFalse(check(before))
            self.assertGreater(trial["missing"]["AlertMessage"], 0)
            self.assertFalse(check(trial))
            for qt in ("6.8.2", "6.10.3"):
                with self.subTest(backend=backend, qt=qt):
                    record = self.data["after"][qt][backend]
                    self.assertTrue(check(record))
                    self.assertEqual(record["steps"], before["steps"])
                    self.assertEqual(record["speech"], trial["speech"])

    def test_detect_overwrite_lost_focus_or_early_success(self):
        record = self.data["after"]["6.8.2"]["x11"]
        self.assertFalse(check(dict(record, speech=[ERROR, "confirm", "Guardado", ERROR])))
        self.assertFalse(check(dict(record, invalid=1)))
        for field, value in (("disk", "xuno"), ("editor", None)):
            steps = list(record["steps"])
            steps[1] = dict(steps[1], **{field: value})
            self.assertFalse(check(dict(record, steps=steps)))
