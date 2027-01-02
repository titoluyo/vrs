import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from fixture import prepare
from group_trial import Groups, exercise
from trial_session import compare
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

    def test_inactive_views_keep_both_positions(self):
        root = HERE / "phase76g/groups"
        for name in ("code", "qt", "egui"):
            for qpa in ("xcb", "wayland"):
                plain = root if qpa == "xcb" else root / qpa
                baseline = json.loads((plain / f"{name}.json").read_bytes())
                probed = json.loads((root / f"views/{qpa}-{name}.json").read_bytes())
                self.assertEqual(probed.pop("views"), [
                    dict(step="jump", other=1, line=1, column=1, restored=2),
                    dict(step="edited", other=2, line=150, column=1, restored=1),
                ])
                self.assertEqual(probed, baseline)

    @patch("group_trial.wait_title")
    def test_failed_return_does_not_record_the_step(self, title):
        with TemporaryDirectory() as tmp:
            ui = Groups(Mock(), "Linux", Mock(), prepare(Path(tmp) / "case"), views=True)
            with (patch.object(ui, "key") as keys,
                  patch.object(ui, "position", side_effect=[None, None, ValueError("cursor")])):
                with self.assertRaisesRegex(ValueError, "cursor"):
                    ui.snap("edited")
                self.assertEqual([call.args for call in keys.call_args_list], [("ctrl+2",), ("ctrl+1",)])
            self.assertEqual(ui.views, [])
            self.assertEqual(ui.steps, [])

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
    @patch("quick_trial.run")
    @patch("switch_trial.run")
    def test_report_both_even_after_failure(self, switch, quick, run, output):
        switch.return_value = dict(steps=["P03"], qpa="windows", binary="sample")
        quick.return_value = dict(steps=["P04"], qpa="windows", binary="sample")
        run.side_effect = [ValueError("privado"), dict(steps=[], qpa="windows", binary="sample")]
        with self.assertRaisesRegex(RuntimeError, "qt"):
            compare(HERE, "Windows", "x86_64", "qt", "egui", "isolated", "index")
        self.assertEqual(run.call_count, 2)
        self.assertEqual([c.kwargs["egui"] for c in quick.call_args_list], [False, True])
        self.assertNotIn("privado", str(output.call_args_list))
        report = json.loads(output.call_args.args[0].removeprefix("::notice::VRS groups "))
        self.assertEqual(report, dict(steps=[], editor="egui", arch="x86_64", index="index",
                                      isolated_desktop=True, switch=["P03"], up=["P03"], quick=["P04"], binary="sample", qpa="windows"))

    @patch("builtins.print")
    @patch("group_trial.run")
    @patch("quick_trial.run")
    @patch("switch_trial.run")
    def test_switch_timeout_preserves_prior_evidence_but_fails_job(self, switch, quick, run, output):
        from switch_trial import SwitchTimeout

        up = dict(steps=["up"], qpa="windows", binary="sample")
        switch.side_effect = [SwitchTimeout("escape · 6/8"), up, TimeoutError("privado"), up]
        quick.return_value = dict(steps=["P04"], qpa="windows", binary="sample")
        run.side_effect = [dict(steps=["P05"], qpa="windows", binary="sample") for _ in range(2)]
        with self.assertRaisesRegex(RuntimeError, "P03 qt, P03 egui"):
            compare(HERE, "Windows", "x86_64", "qt", "egui", "isolated", "index")
        messages = [c.args[0] for c in output.call_args_list]
        self.assertIn("::error::P03 qt · escape · 6/8", messages)
        self.assertNotIn("privado", str(messages))
        reports = [json.loads(m.removeprefix("::notice::VRS groups ")) for m in messages if m.startswith("::notice::")]
        self.assertEqual([r["editor"] for r in reports], ["qt", "egui"])
        for report in reports:
            self.assertNotIn("switch", report)
            self.assertEqual(report["up"], ["up"])
            self.assertEqual(report["quick"], ["P04"])
            self.assertEqual(report["steps"], ["P05"])

    @patch("group_trial.sleep")
    @patch("group_trial.send")
    @patch("group_trial.wait_title", side_effect=TimeoutError("privado"))
    def test_no_closing_until_the_document_is_dirty(self, title, send, sleep):
        with TemporaryDirectory() as tmp:
            ui = Groups(Mock(), "Darwin", Mock(), prepare(Path(tmp) / "case"))
            with self.assertRaises(TimeoutError):
                ui.key("y", "ctrl+w")
            self.assertEqual([c.args[-1] for c in send.call_args_list], ["y"])
            self.assertEqual(title.call_args.args[-1], True)

    @patch("group_trial.editor")
    def test_focus_timeout_names_the_stage_without_recording_the_title(self, editor):
        with TemporaryDirectory() as tmp:
            driver = Mock()
            driver.focus.side_effect = TimeoutError("privado")
            root = prepare(Path(tmp) / "case")
            with self.assertRaisesRegex(ValueError, "enfocar la ventana · 0/7") as error:
                exercise(root, ["qt"], "Darwin", driver, {}, None, False, False)
            self.assertNotIn("privado", str(error.exception))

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

    @patch("group_trial.run")
    @patch("quick_trial.run")
    @patch("switch_trial.run")
    def test_pair_requires_same_application_and_fits_notice(self, switch, quick, run):
        switch.return_value = dict(steps=[], binary="two", qpa="windows")
        quick.return_value = dict(steps=[], binary="one", qpa="windows")
        run.return_value = dict(steps=[], binary="two", qpa="windows")
        with self.assertRaisesRegex(ValueError, "binario"):
            compare(HERE, "Windows", "x86_64", "qt", "egui", None, "index")
        quick.return_value.update(binary="two", steps=["x" * 4096])
        with self.assertRaisesRegex(ValueError, "límite"):
            compare(HERE, "Windows", "x86_64", "qt", "egui", None, "index")
