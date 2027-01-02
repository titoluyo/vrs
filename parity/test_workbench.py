"""El perfil con explorador vuelve a exigir los clics de la referencia."""

import json
from pathlib import Path
import tempfile
import unittest

from check_state import verify_state
from regions import boxes


class WorkbenchTests(unittest.TestCase):
    def test_layout_stays_in_reference_coordinates(self):
        def width(bounds):
            return bounds[2] - bounds[0]

        normal = boxes("P01", "A", (1280, 800))
        wide = boxes("P01", "hidden", (1280, 800))
        self.assertEqual(width(wide["editor"]) - width(normal["editor"]), 300)
        panel = boxes("P01", "panel", (1280, 800))
        self.assertEqual(panel["panel"], (352, 506, 980, 768))
        self.assertEqual(boxes("P01", "1280", (1280, 800))["editor"][0], 304)
        with self.assertRaises(ValueError):
            boxes("P01", "820", (1280, 800))

    def test_held_switcher_rows_follow_reference_highlight(self):
        from PIL import Image

        size = (1280, 800)
        held = boxes("P03", "held", size)
        self.assertNotIn("switcher-selected", boxes("P03", "released", size))
        for profile in ("linux", "phase76g/sway"):
            for n in range(1, 4):
                path = Path(__file__).parent / profile / f"ref{n}/P03/held.png"
                with Image.open(path) as image:
                    self.assertEqual(image.size, size)
                    rgb = image.convert("RGB")
                    for row in ("first", "selected", "last"):
                        bounds = held[f"switcher-{row}"]
                        crop = rgb.crop(bounds)
                        self.assertEqual(crop.size, (588, 22))
                        border = (0, 120, 212) if row == "selected" else (34, 34, 34)
                        for point in ((294, 0), (294, 21), (0, 11), (587, 11)):
                            self.assertEqual(crop.getpixel(point), border)

    def test_rejects_omitted_click_wrong_tab_or_selection_on_cancel(self):
        ref = Path(__file__).parent / "linux" / "ref1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for case in ("P01", "P02", "P03", "P05"):
                folder = root / case
                folder.mkdir()
                (folder / "initial.json").write_bytes((ref / case / "initial.json").read_bytes())
                records = json.loads((ref / case / "trace.json").read_text("utf8"))
                for row in records:
                    (folder / (row["step"] + ".png")).touch()
                    if row["step"] == "jump":
                        cmd, = row["inputs"]
                        row["inputs"] = [cmd[:4], cmd[:3] + cmd[4:]]
                (folder / "trace.json").write_text(json.dumps(records), "utf8")
            self.assertEqual(verify_state(root, ref, qt_workbench=True), 30)
            for case, step in [("P01", "A"), ("P02", "pinned"), ("P03", "cancel")]:
                path = root / case / "trace.json"
                before = path.read_text("utf8")
                records = json.loads(before)
                row = next(r for r in records if r["step"] == step)
                if step == "cancel":
                    row["title"] = "b.txt — VRS"
                elif step == "pinned":
                    row["inputs"][0][1] = 382
                else:
                    row["inputs"].pop(0)
                path.write_text(json.dumps(records), "utf8")
                with self.assertRaises(ValueError):
                    verify_state(root, ref, qt_workbench=True)
                path.write_text(before, "utf8")

    def test_input_profile_requires_all_reference_gestures(self):
        ref = Path(__file__).parent / "linux" / "ref1"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for source in ref.glob("P[0-9][0-9]"):
                case = root / source.name
                case.mkdir()
                for name in ("initial.json", "trace.json"):
                    (case / name).write_bytes((source / name).read_bytes())
                for capture in source.glob("*.png"):
                    (case / capture.name).touch()
            self.assertEqual(verify_state(root, ref, qt_input=True), 46)
            for case, step in [("P04", "filtered"), ("P05", "jump"), ("P06", "compose")]:
                path = root / case / "trace.json"
                before = path.read_text("utf8")
                records = json.loads(before)
                next(r for r in records if r["step"] == step)["inputs"][0][-1] = "Escape"
                path.write_text(json.dumps(records), "utf8")
                with self.assertRaisesRegex(ValueError, "entradas distintas"):
                    verify_state(root, ref, qt_input=True)
                path.write_text(before, "utf8")
