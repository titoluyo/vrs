"""Evidencia Wayland reproducible sin compositor en CI."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from check_state import verify_state
from compare import check_displays, read, trace
from sway_session import CONFIG, nested, surfaces

ROOT = Path(__file__).parent / "phase76g" / "sway"


class SwayTests(unittest.TestCase):
    @patch("sway_session.process")
    @patch("sway_session.wait")
    @patch("sway_session.xd")
    def test_only_compositor_can_connect_to_x11(self, xd, wait, process):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wait.side_effect = [root / "sway-ipc.sock", root / "wayland-7", "123"]
            env = dict(
                DISPLAY=":98",
                XAUTHORITY="cookie",
                WINIT_UNIX_BACKEND="x11",
                SWAYSOCK="old",
                I3SOCK="old",
                WAYLAND_DISPLAY="old",
            )
            with nested(root, root, env) as screen:
                self.assertEqual((root / "sway.conf").read_text(), CONFIG)
                host = process.call_args.args[1]
                self.assertEqual(host["DISPLAY"], ":98")
                self.assertEqual(host["WLR_RENDERER"], "pixman")
                self.assertNotIn("WAYLAND_DISPLAY", host)
                self.assertEqual(screen.env["SWAYSOCK"], str(root / "sway-ipc.sock"))
                self.assertEqual(
                    env,
                    dict(
                        XDG_RUNTIME_DIR=str(root),
                        WAYLAND_DISPLAY="wayland-7",
                        XDG_SESSION_TYPE="wayland",
                        QT_QPA_PLATFORM="wayland",
                    ),
                )
                xd.assert_called_once_with("windowfocus", "123", "mousemove", 1250, 775)

    def test_only_native_clients_including_floating_windows(self):
        native = {"shell": "xdg_shell", "focused": True}
        tree = {
            "nodes": [
                {"shell": "xwayland"},
                {"nodes": [{"floating_nodes": [native]}]},
            ]
        }
        self.assertEqual(list(surfaces(tree)), [native])

    def test_different_compositors_or_settings_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Compositor"):
            verify_state(ROOT / "qt", ROOT.parents[1] / "linux/ref1", qt_input=True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            meta = read(ROOT / "qt/meta.json")
            meta["config"] = "xwayland enable"
            (path / "meta.json").write_text(json.dumps(meta), "utf8")
            with self.assertRaisesRegex(ValueError, "Compositor"):
                check_displays(ROOT / "qt", path)

    def test_steps_and_portable_binaries(self):
        packages = read(ROOT.parent / "exit/packages.json")
        for app, product in [("qt", "vrs-qt"), ("egui", "vrs-desktop")]:
            metadata = read(ROOT / app / "meta.json")
            self.assertEqual(metadata["config"], CONFIG)
            self.assertEqual(metadata["binary"], packages[product]["binary"])
            for n in (1, 2, 3):
                with self.subTest(app=app, n=n):
                    steps = verify_state(
                        ROOT / app, ROOT / f"ref{n}", qt_input=app == "qt"
                    )
                    self.assertEqual(steps, 46)

    def test_clipboard_and_composition(self):
        for name in ["egui", "qt", "ref1", "ref2", "ref3"]:
            with self.subTest(app=name):
                folder = ROOT / name / "P06"
                steps = trace(folder)
                self.assertEqual(steps["extensions"]["clipboard"], "BASE")
                self.assertEqual(steps["cut"]["clipboard"], "001")
                result = read(folder / "after-compose.json")
                self.assertTrue(result["composed"])
                self.assertEqual(result["first_line"], "é café e\u0301 🌍")
