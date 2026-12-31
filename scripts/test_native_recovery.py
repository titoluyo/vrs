"""Casos del recorrido guiado sin abrir ventanas ni necesitar SDK."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from native_ime import ibus_file
import native_recovery as recovery
from test_compare_arch import payload


class ScrollPackagesTests(unittest.TestCase):
    def test_each_wheel_binary_reopened_the_exact_saved_document(self):
        root = Path(__file__).resolve().parents[1] / "parity/phase76g/scroll"
        for version in ("before", "after"):
            package = json.loads((root / f"{version}.json").read_bytes())
            for profile, plugin in (("x11", "xcb"), ("wayland", "wayland")):
                samples = json.loads((root / profile / "wheel.json").read_bytes())
                binary = samples["binaries"][version]
                self.assertEqual(binary, package["offscreen"]["binary"])
                previous, steps = recovery.recovery_case()
                for record, (product, _, saved) in zip(
                    package[plugin]["recovery"], steps, strict=True
                ):
                    self.assertEqual(record["product"], product)
                    self.assertEqual(record["exit_code"], 0)
                    if product == "vrs-qt":
                        self.assertEqual(record["binary"], binary)
                    self.assertEqual(record["before"], sha256(previous.encode()).hexdigest())
                    self.assertEqual(record["after"], sha256(saved.encode()).hexdigest())
                    self.assertEqual(record["bytes"], len(saved.encode()))
                    previous = saved


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.prefix = self.root / "prefix"
        self.qt = self.prefix / "bin/vrs-qt"
        self.qt.parent.mkdir(parents=True)
        self.qt.write_bytes(b"qt")
        self.egui = self.root / "vrs-desktop"
        self.egui.write_bytes(b"egui")
        self.output = self.root / "out"
        # Otro intento requiere terminal. La suite no debe esperar una respuesta.
        repeat = patch.object(recovery, "repeat", return_value=False)
        repeat.start()
        self.addCleanup(repeat.stop)

    def test_desktop_shortcuts(self):
        self.assertEqual(recovery.backend("Darwin", None), "cocoa")
        self.assertEqual(recovery.backend("Windows", None), "windows")
        for system, option in (("Windows", "xcb"), ("Linux", "offscreen"), ("Linux", None)):
            with self.assertRaises(ValueError):
                recovery.backend(system, option)
        self.assertEqual(recovery.instructions("Darwin", ["Delete"]),
                         ["Cmd+Arriba", "Fn+Retroceso", "Cmd+S", "Cmd+Mayús+W"])
        self.assertEqual(recovery.instructions("Windows", ["shift+Right", "x"]),
                         ["Ctrl+Inicio", "Mayús+Derecha", "x", "Ctrl+S", "Ctrl+Mayús+W"])

    def test_clipboard_requires_opt_in_and_translates_the_full_sequence(self):
        self.assertNotIn("clipboard", recovery.recovery_cases(True, full_input=True, ime=True))
        cases = recovery.recovery_cases(False, clipboard=True)
        self.assertEqual(list(cases), ["clipboard", "recovery"])
        initial, steps = cases["clipboard"]
        self.assertEqual([app for app, _, _ in steps], ["vrs-qt", "vrs-desktop", "vrs-qt"])
        self.assertEqual([saved for _, _, saved in steps], ["👩🏽‍💻" + initial, "r" + initial, initial])
        for system, primary, home in [("Darwin", "Cmd", "Cmd+Arriba"), ("Windows", "Ctrl", "Ctrl+Inicio"),
                                      ("Linux", "Ctrl", "Ctrl+Inicio")]:
            with self.subTest(system=system):
                self.assertEqual(recovery.instructions(system, steps[0][1]), [
                    home, "Mayús+Derecha", f"{primary}+Mayús+X", "q", f"{primary}+1",
                    f"{primary}+K", "Escape", f"{primary}+X", f"{primary}+Z", home,
                    f"{primary}+V", f"{primary}+S", f"{primary}+Mayús+W",
                ])

    def test_clipboard_wrong_paste_prevents_egui_launch_and_report(self):
        launched = []

        def wrong_paste(command, **options):
            launched.append(command[0].name)
            path = command[1]
            path.write_bytes(b"q" + path.read_bytes())

        with self.assertRaisesRegex(ValueError, "paso 1"):
            self.execute(wrong_paste, clipboard=True)
        self.assertEqual(launched, ["vrs-qt"])
        self.assertFalse((self.output / "report.json").exists())

    def test_native_apple_architecture_required(self):
        for arch, cpu in (("x86_64", 0x01000007), ("arm64", 0x0100000C)):
            report = dict(system="Darwin", runtime=dict(qt_arch=arch))
            self.egui.write_bytes(b"\xcf\xfa\xed\xfe" + cpu.to_bytes(4, "little"))
            recovery.validate_host(report, self.egui)
            report["runtime"]["qt_arch"] = "x86_64" if arch == "arm64" else "arm64"
            with self.assertRaises(ValueError):
                recovery.validate_host(report, self.egui)

    def test_unsupported_windows_host_does_not_qualify(self):
        self.egui.write_bytes(b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0\x64\x86")
        for host, client in (("AMD64", False), ("ARM64", True), ("AMD64", True)):
            data = dict(system="Windows", runtime=dict(host_os=dict(windows_11=client)), host=host)
            if host == "AMD64" and client:
                recovery.validate_host(data, self.egui)
            else:
                with self.assertRaises(ValueError):
                    recovery.validate_host(data, self.egui)

    def execute(self, simulate, source=None, *, with_editing=False, full_input=False, ime=False, clipboard=False):
        report = dict(binary=recovery.digest(self.qt), modules={}, system="Linux", runtime={})
        with (patch.dict(os.environ, DISPLAY=":1"),
              patch.object(recovery, "smoke", return_value=report),
              patch("builtins.print"),
              patch.object(subprocess, "run", side_effect=simulate)):
            recovery.exercise(source or self.prefix, self.egui, self.output, "Linux", "xcb",
                              with_editing=with_editing, full_input=full_input, ime=ime, clipboard=clipboard)

    def test_isolated_ibus_lookup_needs_a_unique_file_for_this_display(self):
        config = self.root / "private"
        bus = config / "ibus/bus"
        bus.mkdir(parents=True)
        x11 = bus / ("a" * 32 + "-unix-4")
        wayland = bus / ("a" * 32 + "-unix-wayland-2")
        x11.touch()
        wayland.touch()
        with patch.dict(os.environ, clear=True, DISPLAY=":4.0", XDG_CONFIG_HOME=str(config)):
            self.assertEqual(ibus_file(), str(x11))
            os.environ["WAYLAND_DISPLAY"] = "wayland-2"
            self.assertEqual(ibus_file(), str(wayland))
            (bus / ("b" * 32 + "-unix-wayland-2")).touch()
            self.assertIsNone(ibus_file())
            os.environ["IBUS_ADDRESS_FILE"] = str(wayland)
            self.assertEqual(ibus_file(), str(wayland))

    def test_input_method_only_reaches_composition_windows(self):
        settings = dict(QT_IM_MODULE="ibus", QT_IM_MODULES="ibus;compose", IBUS_USE_PORTAL="1",
                        IBUS_ADDRESS_FILE="/private/address", DBUS_SESSION_BUS_ADDRESS="unix:path=/private/dbus",
                        XDG_RUNTIME_DIR="/private/runtime")
        expected = [step for _, steps in recovery.recovery_cases(False, ime=True).values() for step in steps]

        def simulate(command, *, cwd, env, check):
            app, _, text = expected.pop(0)
            self.assertEqual(command[0].name, app)
            self.assertEqual(env["HOME"], str(cwd))
            self.assertNotIn("QT_PLUGIN_PATH", env)
            self.assertNotIn("LD_LIBRARY_PATH", env)
            self.assertEqual({k: env[k] for k in settings.keys() & env.keys()},
                             settings if len(expected) >= 4 else {})
            command[1].write_bytes(text.encode())

        with (patch.dict(os.environ, **settings, QT_PLUGIN_PATH="/private/sdk", LD_LIBRARY_PATH="/private/lib"),
              patch("builtins.input", side_effect=["s", " S "])):
            self.execute(simulate, ime=True)
        self.assertFalse(expected)
        data = (self.output / "report.json").read_text("utf8")
        self.assertNotIn("/private", data)
        ime = json.loads(data)["ime"]
        self.assertEqual([r["bytes"] for r in ime], [2206, 2209, 2206])
        self.assertEqual(ime[0]["after"], ime[2]["after"])
        self.assertNotIn("observation", ime[2])

    def test_ime_requires_both_confirmations_and_preserves_failed_step(self):
        _, steps = recovery.recovery_cases(False, ime=True)["ime"]
        pending = iter(steps)

        def simulate(command, **kwargs):
            command[1].write_bytes(next(pending)[2].encode())

        with (patch("builtins.input", side_effect=["s", EOFError()]),
              self.assertRaisesRegex(ValueError, "terminal")):
            self.execute(simulate, ime=True)
        self.assertFalse((self.output / "report.json").exists())
        self.assertEqual((self.output / "ime/sesión 東京.txt").read_bytes(), steps[1][2].encode())

    def test_ime_rejects_missing_selection_before_prompt(self):
        def simulate(command, **kwargs):
            # Una cancelación que borró foo hace que Supr borre también el espacio.
            command[1].write_bytes(command[1].read_bytes().removeprefix(b"foo "))

        with patch("builtins.input") as confirm, self.assertRaisesRegex(ValueError, "bytes"):
            self.execute(simulate, ime=True)
        confirm.assert_not_called()
        self.assertFalse((self.output / "report.json").exists())

    def test_renamed_qt_is_not_a_recovery_binary(self):
        self.egui.write_bytes(self.qt.read_bytes())
        with patch.object(recovery, "smoke") as smoke, self.assertRaisesRegex(ValueError, "egui"):
            recovery.exercise(self.prefix, self.egui, self.output, "Linux", "xcb")
        smoke.assert_not_called()
        self.assertFalse((self.output / "report.json").exists())

    def test_reject_arch_package_on_other_hosts(self):
        package = self.root / "preview.pkg.tar.zst"
        package.write_bytes(b"compressed")
        for system, qpa in [("Windows", "windows"), ("Darwin", "cocoa")]:
            with self.subTest(system=system), self.assertRaisesRegex(ValueError, "Arch"):
                recovery.exercise(package, self.egui, self.output, system, qpa)
        self.assertFalse(self.output.exists())

    def test_changed_inputs_after_last_save_invalidate_report(self):
        package = self.root / "preview.pkg.tar.zst"
        checksum = self.root / (package.name + ".sha256")
        for source in (package, self.egui):
            self.output = self.root / (source.name + "-out")
            package.write_bytes(b"compressed")
            checksum.write_text(f"{recovery.digest(package)}  {package.name}\n")
            steps = iter(enumerate(recovery.recovery_case()[1], 1))

            def edit(command, **kwargs):
                i, (_, _, saved) = next(steps)
                command[1].write_bytes(saved.encode())
                if i == 3:
                    source.write_bytes(b"replaced")
                    checksum.write_text(f"{recovery.digest(package)}  {package.name}\n")

            with (self.subTest(source=source),
                  tarfile.open(mode="r:", fileobj=payload(b"/one", executable=b"qt")) as archive,
                  patch("compare_arch.open_package", return_value=archive),
                  self.assertRaisesRegex(ValueError, "paquete cambió|diagnóstico")):
                self.execute(edit, package)
            self.assertFalse((self.output / "report.json").exists())

    def test_same_document_with_distinct_profiles_and_binaries(self):
        initial, steps = recovery.recovery_case()
        invocations = []

        def edit(command, *, cwd, env, check):
            binary, path = command
            self.assertTrue(binary.is_relative_to(self.output))
            self.assertEqual(env["HOME"], str(cwd))
            self.assertNotIn("VRS_INSTALL_REPORT", env)
            self.assertTrue(check)
            index = len(invocations)
            expected = initial if index == 0 else steps[index-1][2]
            self.assertEqual(path.read_bytes(), expected.encode())
            path.write_bytes(steps[index][2].encode())
            invocations.append(cwd)

        self.execute(edit)
        self.assertEqual(len(set(invocations)), 3)
        report = json.loads((self.output / "report.json").read_bytes())
        first, second, last = report["recovery"]
        self.assertEqual(first["after"], last["after"])
        self.assertEqual(first["after"], second["before"])
        self.assertEqual(second["after"], last["before"])
        self.assertNotEqual(first["after"], second["after"])
        with self.assertRaises(FileExistsError):
            self.execute(edit)
        self.assertEqual(self.egui.read_bytes(), b"egui")

    def test_combined_session_uses_one_installation_and_separate_documents(self):
        steps = iter([*recovery.word_case()[1], *recovery.recovery_case()[1]])
        profiles = set()
        apps = {}

        def edit(command, *, cwd, **kwargs):
            name, _, expected = next(steps)
            binary, path = command
            self.assertEqual(binary, apps.setdefault(name, binary))
            self.assertFalse((self.output / "report.json").exists())
            profiles.add(cwd)
            path.write_bytes(expected.encode())

        self.execute(edit, with_editing=True)
        self.assertEqual(len(profiles), 6)
        report = json.loads((self.output / "report.json").read_bytes())
        self.assertEqual(report["binaries"], {k: recovery.digest(v) for k, v in apps.items()})
        for name, case in [("words", recovery.word_case), ("recovery", recovery.recovery_case)]:
            path = self.output / name / "sesión 東京.txt"
            self.assertEqual(path.read_bytes(), case()[1][-1][2].encode())
            self.assertEqual(len(report[name]), 3)
            self.assertEqual(report[name][-1]["after"], recovery.digest(path))

    def test_full_input_stops_on_bad_mouse_selection_before_starting_egui(self):
        cases = recovery.recovery_cases(False, full_input=True)
        self.assertEqual(list(cases), ["words", "tabs", "mouse", "recovery"])
        steps = iter((key, step) for key, (_, items) in cases.items() for step in items)

        def edit(command, **kwargs):
            key, (name, _, saved) = next(steps)
            self.assertEqual(name, "vrs-qt")
            self.assertEqual(command[1].parent.name, key)
            if key != "mouse":
                command[1].write_bytes(saved.encode())

        with self.assertRaisesRegex(ValueError, "paso 1"):
            self.execute(edit, full_input=True)
        self.assertFalse((self.output / "report.json").exists())
        self.assertFalse((self.output / "recovery").exists())

    def test_no_partial_report_if_fallback_changes_between_cases(self):
        steps = iter(enumerate(recovery.word_case()[1], 1))

        def edit(command, **kwargs):
            i, (_, _, expected) = next(steps)
            command[1].write_bytes(expected.encode())
            if i == 3:
                self.egui.write_bytes(b"new")

        with self.assertRaisesRegex(ValueError, "diagnóstico"):
            self.execute(edit, with_editing=True)
        self.assertFalse((self.output / "report.json").exists())
        self.assertFalse((self.output / "recovery/perfil-1").exists())

    def test_bad_save_invalidates_report(self):
        def edit(command, **kwargs):
            command[1].write_bytes(recovery.recovery_case()[1][0][2].replace("\r\n", "\n").encode())

        with self.assertRaisesRegex(ValueError, "paso 1"):
            self.execute(edit)
        self.assertFalse((self.output / "report.json").exists())

    def test_binary_change_stops_before_next_window(self):
        def tamper(command, **kwargs):
            binary, path = command
            binary.write_bytes(b"altered")
            path.write_bytes(recovery.recovery_case()[1][0][2].encode())

        with self.assertRaisesRegex(ValueError, "diagnóstico"):
            self.execute(tamper)
        self.assertFalse((self.output / "perfil-2").exists())
        self.assertEqual(self.qt.read_bytes(), b"qt")

    def test_nonzero_exit_stops_the_run(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.execute(subprocess.CalledProcessError(1, "editor"))
        self.assertFalse((self.output / "report.json").exists())
