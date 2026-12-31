"""P01 y P02 · vista visible, botón seleccionado y foco en el árbol."""

import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory

from PIL import Image

from activity import EXPLORER_STEPS, PALETTE_STEPS, STEPS, observe, observe_palette
from fixture import digest, files, prepare
from probe import replay


class ActivityTests(unittest.TestCase):
    def test_capture_follows_the_open_document(self):
        screen = Mock()
        screen.title.side_effect = ["project", "a.txt - project", "a.txt - project"]
        screen.focused.return_value = True
        with TemporaryDirectory() as directory, patch("probe.sleep"):
            replay(screen, Path(directory), {"open": ()}, first_title="a.txt ")
            screen.capture.assert_called_once()
            self.assertEqual(screen.title.call_count, 3)
        screen.reset_mock()
        screen.title.side_effect = None
        screen.title.return_value = "project"
        with patch("probe.sleep"), patch("probe.monotonic", side_effect=[0, 6]):
            with self.assertRaises(TimeoutError):
                replay(screen, Path("."), {"open": ()}, first_title="a.txt ")
        screen.capture.assert_not_called()

    def test_visible_button_and_file_focus_match_both_sessions(self):
        root = Path(__file__).parent / "phase76g/activity"
        with TemporaryDirectory() as directory:
            project = files(prepare(Path(directory) / "test"))
        for profile in ("x11", "wayland"):
            with self.subTest(profile=profile):
                data = json.loads((root / f"{profile}.json").read_bytes())
                self.assertEqual(data["project"], project)
                self.assertEqual(list(data["reference"]), list(STEPS))
                self.assertEqual(data["after"], data["reference"])
                for step, state in data["after"].items():
                    hidden = "hide" in step
                    self.assertEqual(state["visible"], not hidden)
                    self.assertEqual(len(state["active"]), 0 if hidden else 1)
                    self.assertEqual(state["tree_focus"], step in ("open", "show-files", "files"))
                runs = data["runs"]
                self.assertEqual([r["run"] for r in runs], ["code1", "code2", "code3", "before", "final"])
                self.assertEqual(len({r["binary"] for r in runs[:3]}), 1)
                self.assertNotEqual(runs[3]["binary"], runs[4]["binary"])
                for run in runs:
                    self.assertEqual(list(run["captures"]), list(STEPS))
                for variant, index in (("before", 3), ("after", 4)):
                    path = root / f"{profile}-{variant}.png"
                    step = "key-hide-search"
                    self.assertEqual(runs[index]["captures"][step], digest(path))
                    with Image.open(path) as image:
                        self.assertEqual(observe(image, "a.txt — VRS"), data[variant][step])

    def test_explorer_shortcut_transfers_focus_without_toggling_visibility(self):
        root = Path(__file__).parent / "phase76g/explorer-focus"
        with TemporaryDirectory() as directory:
            project = files(prepare(Path(directory) / "test"))
        for profile in ("x11", "wayland"):
            with self.subTest(profile=profile):
                data = json.loads((root / f"{profile}.json").read_bytes())
                self.assertEqual(data["project"], project)
                runs = data["runs"]
                reference = runs["ref1"]["states"]
                self.assertEqual(runs["after"]["states"], reference)
                self.assertEqual(runs["after"]["binary"],
                                 json.loads((root / f"{profile}-meta.json").read_bytes())["binary"])
                for step, state in reference.items():
                    self.assertEqual(state["visible"], step != "hidden")
                    self.assertEqual(state["tree_focus"], step in {
                        "open", "files", "reveal", "from-search", "from-extensions"
                    })
                self.check_controls(root, profile, runs)
                for variant in ("before", "after"):
                    path = root / f"{profile}-{variant}.png"
                    step = "from-extensions"
                    self.assertEqual(runs[variant]["captures"][step], digest(path))
                    with Image.open(path) as image:
                        self.assertEqual(observe(image, "a.txt — VRS"), runs[variant]["states"][step])

    def check_controls(self, root, profile, runs):
        expected = {"ref1", "ref2", "ref3", "before", "after"}
        differences = {}
        if profile == "wayland":
            expected.update({"ref4", "refslow1", "refslow2", "refslow3", "slowqt"})
            differences = {"ref3": ["hidden"], "ref4": ["from-extensions"]}
            self.assertEqual(runs["slowqt"]["binary"], runs["after"]["binary"])
            self.assertEqual(runs["slowqt"]["states"], runs["after"]["states"])
        self.assertEqual(set(runs), expected)
        for name, run in runs.items():
            self.assertEqual(run["settle_ms"], 1500 if "slow" in name else 650)
            self.assertEqual(list(run["captures"]), list(EXPLORER_STEPS))
            self.assertEqual(list(run["states"]), list(EXPLORER_STEPS))
            if not name.startswith("ref"):
                continue
            self.assertEqual(run["binary"], runs["ref1"]["binary"])
            changed = [k for k in EXPLORER_STEPS if run["states"][k] != runs["ref1"]["states"][k]]
            self.assertEqual(changed, differences.get(name, []))
            for step in changed:
                path = root / f"{profile}-{name}-{step}.png"
                self.assertEqual(run["captures"][step], digest(path))
                with Image.open(path) as image:
                    self.assertEqual(observe(image, "a.txt - project"), run["states"][step])

    def test_palette_initials_and_repeat(self):
        root = Path(__file__).parent / "phase76g/palette-order"
        with TemporaryDirectory() as directory:
            project = files(prepare(Path(directory) / "test"))
        expected = {
            step: dict(visible=step not in {"hide", "escape", "recent"},
                       palette=step in {"palette", "initials", "recent"})
            for step in PALETTE_STEPS
        }
        for profile in ("x11", "wayland"):
            with self.subTest(profile=profile):
                data = json.loads((root / f"{profile}.json").read_bytes())
                self.assertEqual(data["project"], project)
                self.assertEqual(data["settle_ms"], 1500)
                runs = data["runs"]
                self.assertEqual(set(runs), {"ref1", "ref2", "ref3", "before", "after"})
                meta = json.loads((root / f"{profile}-meta.json").read_bytes())
                self.assertEqual(runs["after"]["binary"], meta["binary"])
                for name, row in runs.items():
                    self.assertEqual(list(row["captures"]), list(expected))
                    self.assertEqual(list(row["states"]), list(expected))
                    if name.startswith("ref"):
                        self.assertEqual(row["binary"], runs["ref1"]["binary"])
                    changed = [s for s in expected if expected[s] != row["states"][s]]
                    self.assertEqual(changed, ["hide", "escape", "recent", "restore"]
                                     if name == "before" else [])
                    saved = {"ref1": ("initials", "recent"), "ref3": ("open",),
                             "before": ("initials", "restore"), "after": ("initials", "recent")}
                    for step in saved.get(name, ()):
                        path = root / f"{profile}-{name}-{step}.png"
                        self.assertEqual(row["captures"][step], digest(path))
                        with Image.open(path) as image:
                            title = "a.txt - project" if name.startswith("ref") else "a.txt — VRS"
                            self.assertEqual(observe_palette(image, title), row["states"][step])
