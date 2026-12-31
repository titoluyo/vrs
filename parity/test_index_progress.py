"""Validar las series sin exigir tiempos dependientes del equipo en la CI."""

import json
from pathlib import Path
import unittest

from varied import order


class IndexProgressTests(unittest.TestCase):
    def test_same_executables_with_and_without_input(self):
        root = Path(__file__).parent / "phase76g/rows/paint"
        expected = [
            (width, mode, n, build)
            for width in (128, 65536)
            for mode in ("idle", "edit")
            for n, build in order()
        ]
        binaries = None
        for name, qpa in (("x11", "xcb"), ("wayland", "wayland")):
            with self.subTest(profile=qpa):
                header, *runs = map(json.loads, (root / f"{name}.jsonl").read_bytes().splitlines())
                self.assertNotEqual(header["before"], header["after"])
                if binaries is None:
                    binaries = header
                self.assertEqual(header, binaries)
                self.assertEqual([(r["width"], r["mode"], r["round"], r["build"]) for r in runs], expected)
                for run in runs:
                    self.assertEqual(run["qpa"], qpa)
                    self.assertLess(run["open_ms"], run["scroll_ms"])
                    self.assertLess(run["scroll_ms"], run["complete_ms"])
                    self.assertGreater(run["cpu_ms"], 0)
                    self.assertGreater(run["paints"], 0)
                    self.assertEqual(run["keys"] > 0, run["mode"] == "edit")
