"""Compara los cuatro factores de escala del control y el candidato Qt."""

import json
from pathlib import Path
import unittest

from scale import SCALES

ROOT = Path(__file__).parent / "phase76g" / "scale"


class TestScale(unittest.TestCase):
    def test_guided_return_excludes_intermediate_screen(self):
        record = json.loads((ROOT / "monitors.json").read_text("utf8"))
        self.assertEqual(record["preferred_scale"], [120, 150, 180, 120])
        first, other, back = record["samples"]
        self.assertEqual([first["screen"], other["screen"]], ["A", "B"])
        self.assertEqual(back, first)
        for row, factor in ((first, 1), (other, 1.25)):
            self.assertEqual(row["scale"], factor)
            self.assertEqual(row["imageWidth"], row["logicalWidth"] * factor)
            self.assertLess(row["preeditX"], row["logicalWidth"])
            self.assertGreater(row["preeditScroll"], 0)
            self.assertEqual((row["offsetErrors"], row["mixedErrors"]), (0, 0))

    def test_accessible_geometry(self):
        hashes = {}
        for platform, plugin in (("x11", "xcb"), ("wayland", "wayland")):
            for version in ("baseline", "after"):
                record = json.loads(
                    (ROOT / f"{version}-{platform}.json").read_text("utf8")
                )
                self.assertRegex(record["binary"], r"^[a-f0-9]{64}$")
                self.assertEqual(
                    hashes.setdefault(version, record["binary"]), record["binary"]
                )
                samples = record["samples"]
                self.assertEqual(tuple(s["scale"] for s in samples), SCALES)
                fixed = version == "after"
                for row in samples:
                    with self.subTest(
                        platform=platform, version=version, scale=row["scale"]
                    ):
                        self.assertEqual(row["platform"], plugin)
                        self.assertEqual(row["logicalWidth"], 928)
                        self.assertEqual(
                            row["imageWidth"], row["scale"] * row["logicalWidth"]
                        )
                        self.assertEqual(row["exit"], 0 if fixed else 1)
                        self.assertEqual(row["offsetErrors"], 0 if fixed else 42)
                        self.assertEqual(row["mixedErrors"], 0 if fixed else 23)
                        for field in (
                            "manualScroll",
                            "bottomClick",
                            "visibleAfterFontChange",
                            "rtlCaret",
                        ):
                            self.assertIs(row[field], fixed)
        self.assertNotEqual(hashes["baseline"], hashes["after"])

    def test_scroll_to_substring_without_selection_changes(self):
        from output_scale import OUTPUTS, ROUTE

        files = [("x11", "xcb", SCALES), ("wayland", "wayland", SCALES)]
        route = tuple(OUTPUTS[screen] for screen in ROUTE)
        files.extend((f"run{n}", "wayland", route) for n in (1, 2, 3))
        binaries = set()
        for name, plugin, scales in files:
            data = json.loads((ROOT / "reveal" / f"{name}.json").read_text("utf8"))
            binaries.add(data["binary"])
            for row, scale in zip(data["samples"], scales, strict=True):
                with self.subTest(file=name, scale=scale):
                    self.assertEqual(row["platform"], plugin)
                    self.assertEqual(row["scale"], scale)
                    self.assertIs(row["scrollToSubstring"], True)
                    self.assertEqual(row.get("exit", 0), 0)
                    self.assertEqual(row["offsetErrors"], 0)
                    self.assertEqual(row["mixedErrors"], 0)
        self.assertEqual(len(binaries), 1)

    def test_one_window_moves_between_compositor_scales(self):
        from output_scale import OUTPUTS, ROUTE, config

        for n in (1, 2, 3):
            data = json.loads((ROOT / "outputs" / f"run{n}.json").read_text("utf8"))
            self.assertEqual(data["config"], config())
            self.assertEqual(
                data["preferred_scale"], [120, 150, 180, 240, 180, 150, 120]
            )
            for row, screen in zip(data["samples"], ROUTE, strict=True):
                with self.subTest(run=n, screen=screen):
                    self.assertEqual(row["screen"], screen)
                    self.assertEqual(row["platform"], "wayland")
                    self.assertEqual(row["scale"], OUTPUTS[screen])
                    self.assertEqual(row["logicalWidth"], 928)
                    self.assertEqual(row["imageWidth"], 928 * OUTPUTS[screen])
                    self.assertEqual(row["offsetErrors"], 0)
                    self.assertEqual(row["mixedErrors"], 0)
                    for key in (
                        "manualScroll",
                        "bottomClick",
                        "visibleAfterFontChange",
                        "rtlCaret",
                    ):
                        self.assertTrue(row[key])
