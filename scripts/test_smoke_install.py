"""Aislamiento, traslado y códigos de salida del diagnóstico de distribución."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import smoke_install as smoke


def diagnostic(**changes):
    report = dict(qpa="offscreen", qt="6.10.3", qt_build="6.8.2",
                  qt_arch="x86_64", system_arch="x86_64", kernel="6.18",
                  product="debian", version="13")
    report.update(changes)
    return report


class SmokeTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.root = self.base / "prefix"
        self.binary = self.root / "bin/vrs-qt"
        self.binary.parent.mkdir(parents=True)
        self.binary.write_bytes(b"VRS")

    def test_only_runtime_paths_and_requested_display(self):
        with patch.dict(
            os.environ,
            {
                "SystemRoot": str(self.base),
                "PATH": "SDK",
                "QT_PLUGIN_PATH": "SDK",
                "DYLD_FRAMEWORK_PATH": "SDK",
                "LD_LIBRARY_PATH": "SDK",
                "DISPLAY": ":25",
                "XAUTHORITY": "test",
                "WAYLAND_DISPLAY": "wayland-1",
                "XDG_RUNTIME_DIR": "xdg",
            },
            clear=True,
        ):
            for system, qpa in [
                ("Windows", "windows"),
                ("Darwin", "cocoa"),
                ("Linux", "xcb"),
                ("Linux", "wayland"),
                ("Linux", "offscreen"),
            ]:
                env = smoke.environment(self.root, system, qpa)
                self.assertFalse(any("SDK" in value for value in env.values()))
                self.assertEqual("XAUTHORITY" in env, qpa == "xcb")
                self.assertEqual("DISPLAY" in env, qpa == "xcb")
                self.assertEqual("WAYLAND_DISPLAY" in env, qpa == "wayland")
                self.assertEqual(env["QT_QPA_PLATFORM"], qpa)
                if system == "Windows":
                    self.assertIn("System32", env["PATH"])
                    self.assertEqual(env["USERPROFILE"], str(self.root))

    def test_relative_links_stay_in_the_copy(self):
        alias = self.root / "link"
        alias.symlink_to("bin/vrs-qt")
        out = self.base / "copy"
        files = smoke.relocate(self.root, out, "Linux")
        self.assertEqual((out / "link").resolve(strict=True), files[0])
        self.assertNotEqual(files[0], self.binary)
        with self.assertRaises(ValueError):
            smoke.relocate(self.root, self.root / "cycle", "Linux")

    def test_nonrelocatable_link_rejected(self):
        for name, target in (
            ("absolute", self.binary),
            ("external", "../prefix-other"),
        ):
            (self.base / "prefix-other").touch()
            alias = self.root / name
            alias.symlink_to(target)
            with self.assertRaises(ValueError):
                smoke.relocate(self.root, self.base / "copy", "Linux")
            alias.unlink()

    def test_backend_and_runtime_come_from_the_process(self):
        path = self.base / "installation.json"
        with self.assertRaises(FileNotFoundError):
            smoke.read_report(self.base, "xcb")
        for data in [[], {}, diagnostic(), diagnostic(qpa="xcb", qt="5.15"),
                     diagnostic(qpa="xcb", qt_arch="")]:
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                smoke.read_report(self.base, "xcb")
        expected = diagnostic(qpa="xcb")
        path.write_text(json.dumps(expected))
        self.assertEqual(smoke.read_report(self.base, "xcb"), expected)

    def test_macos_translation_is_measured_in_qt(self):
        path = self.base / "installation.json"
        path.write_text(json.dumps(diagnostic(qpa="cocoa")))
        with self.assertRaises(ValueError):
            smoke.read_report(self.base, "cocoa")
        with self.assertRaises(ValueError):
            smoke.check_native(diagnostic(qpa="cocoa", translated=True), "Darwin")
        for arch in ["x86_64", "arm64"]:
            report = diagnostic(qpa="cocoa", translated=False, qt_arch=arch, system_arch=arch)
            smoke.check_native(report, "Darwin", arch)
            other = "x86_64" if arch == "arm64" else "arm64"
            with self.assertRaisesRegex(ValueError, "trabajo requiere"):
                smoke.check_native(report, "Darwin", other)

    def test_windows_11_arm_is_separate_from_native(self):
        client = SimpleNamespace(product_type=1, platform_version=(10, 0, 26100))
        for arch in ("x86_64", "arm64"):
            report = diagnostic(qpa="windows", abi="msvc", system_arch=arch)
            smoke.check_windows_arm(report, client, "12")
            self.assertEqual(report["host_os"], dict(build=26100, product_type=1,
                             windows_11=True, architecture="arm64", emulation="x86_64"))

    def test_windows_arm_rejects_server_windows_10_x64_and_unexpected_binaries(self):
        for product, build, cpu, changes in [
            (3, 26100, "12", {}), (1, 19045, "12", {}), (1, 26100, "9", {}),
            (1, 26100, "12", dict(abi="mingw")), (1, 26100, "12", dict(qt_arch="arm64")),
            (1, 26100, "12", dict(qpa="offscreen")), (1, 26100, "12", dict(system_arch="i386")),
        ]:
            version = SimpleNamespace(product_type=product, platform_version=(10, 0, build))
            report = diagnostic(qpa="windows", abi="msvc")
            report.update(changes)
            with self.subTest(product=product, build=build, cpu=cpu, changes=changes):
                with self.assertRaises(ValueError):
                    smoke.check_windows_arm(report, version, cpu)

    def test_emulated_binary_is_not_a_native_run(self):
        report = diagnostic(qpa="windows", abi="msvc", system_arch="arm64")
        with self.assertRaisesRegex(ValueError, "sistema arm64"):
            smoke.check_native(report, "Windows", "x86_64")


    def test_windows_server_and_cross_build_are_distinct(self):
        path = self.base / "installation.json"
        for abi in [None, "unknown"]:
            path.write_text(json.dumps(diagnostic(qpa="windows", abi=abi)))
            with self.assertRaises(ValueError):
                smoke.read_report(self.base, "windows")
        with self.assertRaises(ValueError):
            smoke.check_native(diagnostic(qpa="windows", abi="mingw"), "Windows")
        for product, build, expected in [(1, 19045, False), (3, 26100, False), (1, 26100, True)]:
            version = SimpleNamespace(product_type=product, platform_version=(10, 0, build))
            report = diagnostic(qpa="windows", abi="msvc")
            with patch("smoke_install.sys.getwindowsversion", create=True, return_value=version):
                smoke.check_native(report, "Windows")
            self.assertEqual(report["host_os"]["windows_11"], expected)

    @patch("smoke_install.subprocess.run")
    def test_real_binary_path_and_clean_shutdown_required(self, run):
        def record(command, *, env, cwd, **kwargs):
            self.assertEqual(env["VRS_INSTALL_REPORT"], "1")
            (cwd / "installation.json").write_text(json.dumps(diagnostic()))

        run.side_effect = record
        result = smoke.run(self.root, "Linux", "offscreen")
        self.assertEqual(result["runtime"], diagnostic())
        with self.assertRaisesRegex(ValueError, "trabajo requiere"):
            smoke.run(self.root, "Linux", "offscreen", "arm64")
        (command,) = run.call_args.args
        options = run.call_args.kwargs
        self.assertEqual(command[1:], ["--check-install"])
        self.assertEqual(command[0].name, "vrs-qt")
        self.assertIn("東京", str(command[0]))
        self.assertFalse(command[0].exists())
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(options["cwd"], Path(options["env"]["HOME"]))
        self.assertTrue(options["check"])
        self.assertEqual(options["timeout"], 30)
        for error in (
            subprocess.CalledProcessError(6, command),
            subprocess.TimeoutExpired(command, 30),
        ):
            run.side_effect = error
            with self.assertRaises(type(error)):
                smoke.run(self.root, "Linux", "offscreen")
        self.assertEqual(self.binary.read_bytes(), b"VRS")
