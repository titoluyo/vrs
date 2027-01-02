import json
from pathlib import Path
import unittest

from save_receipt import FIELDS, INPUT, verify


class SaveReceiptTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "phase76g/save-trial/windows-latest.json"
        self.saved = json.loads(path.read_bytes())
        self.job = {key: self.saved[key] for key in FIELDS}
        messages = ["VRS save " + json.dumps(row) for row in reversed(self.saved["records"])]
        messages.extend([INPUT, "Dos pares idénticos y arranque de Qt 6.8.2 · x86_64-pc-windows-msvc · "
                         "SHA-256 de packages.json " + self.saved["index"]])
        self.annotations = [dict(annotation_level="notice", message=message) for message in messages]

    def test_accepts_notices_in_reverse_order(self):
        verify(self.saved, self.job, self.annotations)

    def test_requires_exactly_three_measurements_and_both_checks(self):
        for i in range(len(self.annotations)):
            with self.assertRaises(ValueError):
                verify(self.saved, self.job, self.annotations[:i] + self.annotations[i + 1:])
            with self.assertRaises(ValueError):
                verify(self.saved, self.job, [*self.annotations, self.annotations[i]])

    def test_rejects_another_revision_or_altered_sample(self):
        with self.assertRaises(ValueError):
            verify(self.saved, self.job | {"head_sha": "e" * 40}, self.annotations)
        self.saved["records"][0]["rows"][0]["first_save_ms"] += 1
        with self.assertRaises(ValueError):
            verify(self.saved, self.job, self.annotations)
