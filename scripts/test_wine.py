"""Comprobaciones del informe cruzado sin ejecutar Wine en CI."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from check_wine import geometry, rust_tools
from native_recovery import recovery_case


class WineTests(unittest.TestCase):
    def test_geometry_checks_the_effective_scale_and_platform(self):
        output = Mock()
        for scale, backend in [(1, "windows"), (1.25, "offscreen")]:
            output.return_value = json.dumps({"platform": backend, "scale": scale})
            with self.assertRaises(ValueError):
                geometry(output, 1.25)
        output.return_value = json.dumps({"platform": "windows", "scale": 1.25})
        self.assertEqual(geometry(output, 1.25)["scale"], 1.25)
        output.assert_called_with(
            "cmd", "/c", "set QT_SCALE_FACTOR=1.25&&geometry-test.exe -platform windows:fontengine=freetype"
        )
        output.reset_mock()
        with self.assertRaises(ValueError):
            geometry(output, "2")
        output.assert_not_called()

    def test_windows_rust_tools_are_checked_before_running(self):
        env = {"VRS_RUST_ANALYZER": "host"}
        run = Mock(side_effect=lambda exe, option: exe + " 1.0\n")
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "Rust 東京"
            folder.mkdir()
            header = b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0"
            path = folder / "rust-analyzer.exe"
            for tool in ("rustc", "cargo"):
                (folder / f"{tool}.exe").write_bytes(header + b"\x64\x86")
            path.write_bytes(b"ELF")
            with self.assertRaises(ValueError):
                rust_tools(folder, env, run)
            run.assert_not_called()
            self.assertEqual(env["VRS_RUST_ANALYZER"], "host")
            path.write_bytes((folder / "rustc.exe").read_bytes())
            versions = rust_tools(folder, env, run)
        self.assertEqual(versions["rust-analyzer"], "rust-analyzer.exe 1.0")
        self.assertEqual(run.call_count, 3)
        self.assertEqual(env["CARGO_NET_OFFLINE"], "true")
        self.assertEqual(env["VRS_RUST_ANALYZER"], env["WINEPATH"] + r"\rust-analyzer.exe")

    def test_recovery_edits_only_the_first_cluster(self):
        initial, steps = recovery_case()
        self.assertEqual([s[0] for s in steps], ["vrs-qt", "vrs-desktop", "vrs-qt"])
        self.assertEqual(steps[0][2], initial.replace("👩🏽‍💻", "x", 1))
        self.assertEqual(steps[1][2], "r" + steps[0][2])
        self.assertEqual(steps[2][2], steps[0][2])
        self.assertEqual(steps[2][2].count("\r\n"), 400)
