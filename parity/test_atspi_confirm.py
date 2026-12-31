"""Contrasta las dos alertas, el foco y el texto tras cancelar."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_confirm import announcement


class ConfirmTest(unittest.TestCase):
    def setUp(self):
        evidence = Path(__file__).parent / "phase76g/save-target/results.json"
        self.results = json.loads(evidence.read_bytes())

    def test_each_alert_identifies_the_pending_file(self):
        data = self.results
        self.assertNotEqual(data["before"]["label"], data["visible_only"]["label"])
        self.assertEqual(data["before"]["speech"], data["visible_only"]["speech"])
        self.assertEqual(data["visible_only"]["label"], data["after"]["label"])
        prompts = data["session"]["confirmations"]
        for folder, prompt, action in zip(("one", "two"), prompts, ("Discard", "Cancel"), strict=True):
            path = f"$HOME/{folder}/same & name.txt"
            self.assertEqual(prompt["label"], f"¿Guardar los cambios de «{path}»?")
            self.assertEqual(prompt["alert"], announcement(path))
            self.assertIn(path, prompt["alert"])
            self.assertEqual(prompt["speech"], "alert " + prompt["alert"])
            self.assertEqual((prompt["focus"], prompt["choice"]), ("Save", action))
        for key in ("label", "alert", "speech"):
            self.assertEqual(prompts[0][key], data["after"][key])

    def test_cancellation_preserves_memory_and_disk_in_all_trials(self):
        session = self.results["session"]
        self.assertEqual(session["after_cancel"], {"one": "xbase\r\n", "two": "ybase\r\n"})
        report = (json.dumps(session, indent=2, ensure_ascii=False) + "\n").encode()
        self.assertEqual(len(self.results["trials"]), 3)
        for trial in self.results["trials"]:
            self.assertEqual(trial["report"], sha256(report).hexdigest())
            self.assertEqual(trial["disk"], {"one": "base\r\n", "two": "base\r\n"})
