"""Comprobar que las salidas medidas conservan el archivo de la referencia."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fixture import prepare


class QuitTests(unittest.TestCase):
    def test_normal_exit_keeps_the_saved_document_on_both_displays(self):
        root = Path(__file__).parent / "phase76g/quit"
        with TemporaryDirectory() as directory:
            project = prepare(Path(directory) / "fixture")
            saved = hashlib.sha256(b"x" + (project / "a.txt").read_bytes()).hexdigest()
        for app in ("code", "qt"):
            binaries = set()
            for profile in ("x11", "wayland"):
                with self.subTest(app=app, profile=profile):
                    data = json.loads((root / f"{profile}-{app}.json").read_bytes())
                    self.assertEqual(data["app"], app)
                    self.assertIs(data["wayland"], profile == "wayland")
                    self.assertEqual(data["trials"], [dict(exit_code=0, document=saved)] * 3)
                    self.assertRegex(data["binary"], r"^[a-f0-9]{64}$")
                    binaries.add(data["binary"])
            self.assertEqual(len(binaries), 1)
