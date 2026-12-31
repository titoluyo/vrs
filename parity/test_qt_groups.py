"""Ajustes del perfil de Qt durante la fase de edición sin explorador."""
import json
from pathlib import Path
import tempfile
import unittest

from check_state import verify_state
from compare import report


class GroupProfileTests(unittest.TestCase):
    def test_single_case_requires_all_sources(self):
        reference = Path(__file__).parent / "linux" / "ref1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "Casos ausentes"):
                report(root / "diff", [root, reference, reference, reference], "P05")

    def test_opening_by_path_and_separate_dialog_keep_the_rest_strict(self):
        reference = Path(__file__).parent / "linux" / "ref1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            case = root / "P05"
            case.mkdir()
            initial = (reference / "P05" / "initial.json").read_bytes()
            (case / "initial.json").write_bytes(initial)
            trace = json.loads((reference / "P05" / "trace.json").read_text("utf8"))
            for record in trace:
                (case / (record["step"] + ".png")).touch()
                if record["step"] == "A":
                    record["inputs"].pop(0)
                if record["step"] == "jump":
                    record["inputs"] = [
                        ["key", "--delay", 85, "ctrl+g"],
                        ["key", "--delay", 85, "1", "5", "0", "Return"],
                    ]

            def check():
                (case / "trace.json").write_text(json.dumps(trace), "utf8")
                return verify_state(root, reference, qt_groups=True)

            self.assertEqual(check(), 7)
            jump = next(r for r in trace if r["step"] == "jump")
            jump["inputs"][1][-2] = "1"
            with self.assertRaisesRegex(ValueError, "entradas"):
                check()
            jump["inputs"][1][-2] = "0"
            trace[-1]["files"]["a.txt"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "files"):
                check()
