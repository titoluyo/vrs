import json
from pathlib import Path
import unittest

from unittest.mock import Mock, patch

from sway_session import CONFIG
from two_windows import WaylandPair, check


class SelectionTests(unittest.TestCase):
    def test_sustained_focus_change_matches_all_reference_files(self):
        path = Path(__file__).parent / "phase76g" / "seleccion.json"
        runs = json.loads(path.read_text("utf8"))["sustained"]
        self.assertEqual(sorted(row["app"] for row in runs), ["code"] * 3 + ["qt"] * 3)
        for row in runs:
            check(row)
            self.assertEqual(row["files"], runs[0]["files"])

    def test_independent_clipboards_and_cancelled_chord_are_required(self):
        path = Path(__file__).parent / "phase76g" / "seleccion.json"
        reference = json.loads(path.read_text("utf8"))["sustained"][0]
        for change in [
            {"primary": None},
            {"clipboard_after_middle": "abc"},
            {"save_after_focus_change": False},
            {"collapsed": ""},
            {"files": reference["files"][::-1]},
        ]:
            with self.assertRaises(ValueError):
                check(dict(reference, **change))

    def test_isolated_clients_keep_separate_profiles(self):
        screen = Mock(env=dict(
            WAYLAND_DISPLAY="wayland-6", QT_QPA_PLATFORM="wayland",
            XDG_RUNTIME_DIR="/private", XDG_SESSION_TYPE="wayland",
            SWAYSOCK="/ipc", HOME="/compositor",
        ))
        for app in ["code", "qt"]:
            env = dict(HOME="/" + app, DISPLAY=":10", XAUTHORITY="cookie",
                       WAYLAND_DISPLAY="host", SWAYSOCK="/host", I3SOCK="/old",
                       WINIT_UNIX_BACKEND="x11", QT_QPA_PLATFORM="xcb")
            cmd = [app]
            WaylandPair(screen).connect(env, cmd, app)
            self.assertEqual(env, dict(
                HOME="/" + app, WAYLAND_DISPLAY="wayland-6",
                XDG_RUNTIME_DIR="/private", XDG_SESSION_TYPE="wayland",
                QT_QPA_PLATFORM="wayland",
            ))
            self.assertEqual("--ozone-platform=wayland" in cmd, app == "code")

    @patch("two_windows.xd", return_value="42")
    def test_require_focus_on_compositor_and_correct_full_size_client(self, xd):
        screen = Mock(window="42")
        rect = dict(x=0, y=0, width=1280, height=800)
        first = dict(name="● source.txt - VRS", focused=True, rect=rect)
        other = dict(name="target.txt - VRS", focused=False, rect=rect)
        pair = WaylandPair(screen)
        screen.clients.return_value = [first, other]
        self.assertTrue(pair.focused("source"))
        self.assertFalse(pair.focused("target"))
        xd.return_value = "99"
        self.assertFalse(pair.focused("source"))
        xd.return_value = "42"
        screen.clients.return_value = [first, dict(other, focused=True)]
        self.assertFalse(pair.focused("source"))
        screen.clients.return_value = [dict(first, rect=dict(rect, width=640)), other]
        self.assertFalse(pair.focused("source"))

    def test_wayland_clipboards_and_files_match_linux_reference(self):
        root = Path(__file__).parent / "phase76g"
        evidence = json.loads((root / "seleccion-wayland.json").read_text("utf8"))
        x11 = json.loads((root / "paste/delayed-x11.json").read_text("utf8"))
        control = json.loads((root / "sway/ref1/meta.json").read_text("utf8"))
        binaries = {"qt": x11["sha256"], "code": control["binary"]}
        for duration, brief in (("brief", True), ("sustained", False)):
            runs = evidence[duration]
            self.assertEqual(sorted(r["app"] for r in runs), ["code"] * 3 + ["qt"] * 3)
            for row in runs:
                self.assertEqual(row["sha256"], binaries[row["app"]])
                self.assertEqual(row["wayland"], dict(
                    brief=brief, compositor=control["compositor"], config=CONFIG,
                ))
                check(row)
                self.assertEqual(row["files"], x11["files"])
