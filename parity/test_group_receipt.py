from copy import deepcopy
import json
from pathlib import Path
import unittest

from group_receipt import collect, validate
from save_receipt import FIELDS, INPUT

ROOT = Path(__file__).parent / "phase76g"


class Receipts(unittest.TestCase):
    def setUp(self):
        saved = json.loads((ROOT / "save-trial/windows-11-arm.json").read_bytes())
        self.job = {k: saved[k] for k in FIELDS}
        self.records = []
        for name in ("qt", "egui"):
            row = json.loads((ROOT / f"groups/{name}.json").read_bytes())
            row.update(editor=name, qpa="windows", arch="x86_64", index=saved["index"], isolated_desktop=True)
            self.records.append(row)
        self.package = "Dos pares idénticos y arranque de Qt 6.8.2 · SHA-256 de packages.json " + saved["index"]

    def notices(self):
        messages = [INPUT, self.package] + ["VRS groups " + json.dumps(row) for row in self.records]
        return [dict(annotation_level="notice", message=m) for m in messages]

    def test_published_reports(self):
        folder = ROOT / "groups/native"
        self.assertEqual({p.stem for p in folder.glob("*.json")},
                         {"windows-11-arm", "macos-15", "macos-15-intel"})
        for path in folder.glob("*.json"):
            data = json.loads(path.read_bytes())
            self.assertEqual(data["labels"], [path.stem])
            validate(data)

    def test_combined_keyboard_reports_on_each_runner(self):
        folder = ROOT / "quick/native"
        self.assertEqual({p.stem for p in folder.glob("*.json")},
                         {"windows-11-arm", "macos-15", "macos-15-intel"})
        for path in folder.glob("*.json"):
            data = json.loads(path.read_bytes())
            self.assertEqual(data["labels"], [path.stem])
            validate(data, require_quick=True)

    def test_three_keyboard_trials_on_both_macs(self):
        folder = ROOT / "switch/native"
        for label in ("macos-15", "macos-15-intel"):
            with self.subTest(label=label):
                data = json.loads((folder / f"{label}.json").read_bytes())
                self.assertEqual(data["labels"], [label])
                self.assertEqual(data["head_sha"], "cb67633bc5c14a047e4912198e5f32ace9560051")
                validate(data, require_switch=True)

    def test_windows_11_both_switch_gestures_and_other_trials(self):
        data = json.loads((ROOT / "switch/native/windows-11-arm.json").read_bytes())
        self.assertEqual(data["labels"], ["windows-11-arm"])
        self.assertEqual(data["head_sha"], "612bb510defaee68c28bb4be2078aa562634c526")
        validate(data, require_switch=True)
        for row in data["records"]:
            self.assertEqual(sum(len(row[k]) for k in ("steps", "quick", "switch", "up")), 31)
            self.assertEqual(row["switch"][-1]["file"], "b.txt")
            self.assertEqual(row["up"][-1]["file"], "a.txt")

    def test_independent_evidence(self):
        notes = self.notices()
        data = collect(self.job, notes)
        self.assertEqual([r["editor"] for r in data["records"]], ["egui", "qt"])
        for i in range(len(notes)):
            with self.assertRaises(ValueError):
                collect(self.job, notes[:i] + notes[i + 1:])
            with self.assertRaises(ValueError):
                collect(self.job, [*notes, notes[i]])
        with self.assertRaises(ValueError):
            collect(self.job | {"conclusion": "failure"}, notes)

    def test_reject_changes_to_platform_or_position(self):
        data = collect(self.job, self.notices())
        for change in (dict(arch="arm64"), dict(isolated_desktop=False), dict(qpa="cocoa"),
                       dict(index="e" * 64), dict(binary=data["records"][1]["binary"])):
            altered = deepcopy(data)
            altered["records"][0].update(change)
            with self.assertRaises(ValueError):
                validate(altered)
        self.records[0]["steps"][2]["line"] = 1
        with self.assertRaises(ValueError):
            collect(self.job, self.notices())

    def test_combined_requires_both_filters_and_focus(self):
        with self.assertRaisesRegex(ValueError, "P04"):
            collect(self.job, self.notices(), require_quick=True)
        for row in self.records:
            row["quick"] = json.loads((ROOT / "quick/xcb" / (row["editor"] + ".json")).read_bytes())["steps"]
        data = collect(self.job, self.notices(), require_quick=True)
        for row in data["records"]:
            self.assertEqual(len(row["quick"]), 8)
        for change in ("missing", "filter", "focus"):
            changed = deepcopy(data)
            qt = changed["records"][1]
            if change == "missing":
                del qt["quick"]
            elif change == "filter":
                qt["quick"][-2]["filter"] = "explorador"
            else:
                qt["quick"][-1]["edit_undo"] = False
            with self.assertRaisesRegex(ValueError, "P04"):
                validate(changed)

    def test_switch_must_cover_both_editors_and_preserve_the_other_trials(self):
        for row in self.records:
            native = json.loads((ROOT / "switch/windows.json").read_bytes())
            row.update(switch=native["escape"], up=native["up"])
        with self.assertRaisesRegex(ValueError, "P04"):
            collect(self.job, self.notices())
        for row in self.records:
            row["quick"] = json.loads((ROOT / "quick/xcb" / (row["editor"] + ".json")).read_bytes())["steps"]
        data = collect(self.job, self.notices(), require_switch=True)
        for key in ("switch", "up"):
            changed = deepcopy(data)
            del changed["records"][0][key]
            with self.assertRaisesRegex(ValueError, "P03"):
                validate(changed)
        data["records"][1]["switch"][6]["file"] = "a.txt"
        with self.assertRaisesRegex(ValueError, "P03"):
            validate(data)
        for row in data["records"]:
            del row["switch"]
        with self.assertRaisesRegex(ValueError, "P03"):
            validate(data, require_switch=True)
