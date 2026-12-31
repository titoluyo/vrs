"""Verifica las tablas, las capturas y el tamaño real del conjunto publicado."""

import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

from PIL import Image
from report import DESIGN, render

LAB = Path(__file__).resolve().parent
ROOT = LAB.parent
sys.path.insert(0, str(ROOT / "parity"))
from compare import difference


class EvidenceTests(unittest.TestCase):
    def test_reproduce(self):
        document = (ROOT / "FASE75.md").read_text("utf8")
        with Image.open(ROOT / "parity/linux/ref1/P01/A.png") as reference:
            ref = reference.convert("RGB")
        for system in ("x11", "wayland"):
            folder = LAB / "results" / system
            rows = [
                json.loads(line)
                for line in (folder / "samples.jsonl").read_text("utf8").splitlines()
            ]
            self.assertEqual(len(rows), 72)
            self.assertEqual({row["size"] for row in rows}, {2207, 10483914})
            for name in DESIGN:
                with self.subTest(system=system, app=name):
                    (row,) = [
                        r
                        for r in rows
                        if r["app"] == name and r["size"] == 2207 and r["run"] == 0
                    ]
                    with Image.open(folder / f"{name}.png") as capture:
                        self.assertEqual(capture.size, ref.size)
                        self.assertEqual(
                            row["difference_pct"], difference(ref, capture)
                        )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                render(rows)
            self.assertIn(output.getvalue().strip(), document)
