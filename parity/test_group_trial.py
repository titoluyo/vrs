import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from fixture import prepare
from group_trial import Groups, compare
from native_input import Mac, Windows, shortcut
from scenarios import groups

HERE = Path(__file__).parent


class GroupTests(unittest.TestCase):
    def test_positions_and_project_against_reference(self):
        for name in ("code", "qt", "egui"):
            data = json.loads((HERE / f"phase76g/groups/{name}.json").read_bytes())
            nested = json.loads((HERE / f"phase76g/groups/wayland/{name}.json").read_bytes())
            self.assertEqual(data["qpa"], "xcb")
            self.assertEqual(nested, data | {"qpa": "wayland"})
            expected = json.loads((HERE / "phase76g/groups/code.json").read_bytes())
            self.assertEqual(data["steps"], expected["steps"])
            self.assertEqual([(r["line"], r["column"]) for r in data["steps"]],
                             [(1, 1), (1, 1), (150, 1), (1, 2), (1, 1), (1, 2), (1, 2)])
            for n in range(1, 4):
                ref = json.loads((HERE / f"linux/ref{n}/P05/trace.json").read_bytes())
                self.assertEqual([(r["step"], r["dirty"], r["file"]) for r in data["steps"]],
                                 [(r["step"], "●" in r["title"], r["files"]["a.txt"]) for r in ref])

    def test_reject_stale_clipboard_or_lost_focus(self):
        with TemporaryDirectory() as tmp:
            driver = Mock()
            ui = Groups(driver, "Linux", Mock(), prepare(Path(tmp) / "case"))
            with patch.object(ui, "key"):
                for focused, text in [(True, "001"), (False, "150")]:
                    driver.focused.return_value = focused
                    driver.clipboard.return_value = text
                    with self.assertRaises(ValueError):
                        ui.selection("Right", "150")

    @patch("builtins.print")
    @patch("group_trial.run")
    def test_report_both_even_after_failure(self, run, output):
        run.side_effect = [ValueError("privado"), dict(steps=[])]
        with self.assertRaisesRegex(RuntimeError, "qt"):
            compare(HERE, "Windows", "x86_64", "qt", "egui", "isolated", "index")
        self.assertEqual(run.call_count, 2)
        self.assertNotIn("privado", str(output.call_args_list))
        report = json.loads(output.call_args.args[0].removeprefix("::notice::VRS groups "))
        self.assertEqual(report, dict(steps=[], editor="egui", arch="x86_64", index="index",
                                      isolated_desktop=True))

    def test_native_keys(self):
        ui = Mock()
        groups(ui)
        self.assertEqual(shortcut("Darwin", "ctrl+g"), (["ctrl"], "g"))
        self.assertEqual(shortcut("Darwin", "ctrl+backslash"), (["cmd"], "backslash"))
        for call in ui.key.call_args_list:
            for key in call.args:
                self.assertIn(shortcut("Darwin", key)[1], Mac.KEYS)
                name = shortcut("Windows", key)[1]
                self.assertTrue(len(name) == 1 or name in Windows.KEYS)
