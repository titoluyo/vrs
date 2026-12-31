"""Controles de la prueba guiada con una instalación desechable."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from native_cases import spoken
import native_editing as editing
import native_recovery as runner


class NativeEditingTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.prefix = self.root / "VRS 東京"
        self.qt = self.prefix / "bin/vrs-qt"
        self.qt.parent.mkdir(parents=True)
        self.qt.write_bytes(b"qt")
        self.output = self.root / "out"

    def run_case(self, simulate, source=None, *, tabs=False, mouse=False):
        diagnostic = dict(binary=runner.digest(self.qt), modules={}, system="Linux", runtime={})
        with (patch.dict(os.environ, WAYLAND_DISPLAY="test", XDG_RUNTIME_DIR=str(self.root)),
              patch.object(runner, "smoke", return_value=diagnostic), patch("builtins.print"),
              patch.object(subprocess, "run", side_effect=simulate)):
            editing.exercise(source or self.prefix, self.output, "Linux", "wayland", tabs=tabs, mouse=mouse)

    def test_mouse_checkpoints_distinguish_word_direction_emoji_and_crlf(self):
        first = "uno  café.foo_bar\r\n"
        second = "dos  café.foo_bar\r\n"
        third = "tres café.foo_bar\r\n"
        end = "cuatro  e\u0301lan  👩🏽‍💻  fin\r\n"
        doc = first + second + third + end
        edits = [("foo_bar", "x"), ("café.foo_bar", "y"), ("café.foo_bar", "z"),
                 ("👩🏽‍💻", "w"), ("dos  y\r\n", "")]
        sequence = iter(edits)

        def save(command, **kwargs):
            nonlocal doc
            path = command[1]
            self.assertEqual(path.read_bytes(), doc.encode())
            doc = doc.replace(*next(sequence), 1)
            path.write_bytes(doc.encode())

        self.run_case(save, mouse=True)
        self.assertEqual(doc, "uno  café.x\r\ntres z\r\ncuatro  e\u0301lan  w  fin\r\n")
        report = json.loads((self.output / "report.json").read_bytes())
        self.assertNotIn("words", report)
        self.assertNotIn("tabs", report)
        self.assertEqual(len(report["mouse"]), 5)
        self.assertEqual(report["mouse"][-1]["after"], hashlib.sha256(doc.encode()).hexdigest())
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_mouse_rejects_removing_only_the_word_instead_of_the_line(self):
        steps = iter(editing.mouse_case()[1])

        def skip_terminator(command, **kwargs):
            _, keys, expected = next(steps)
            if keys[-1] == "Delete":
                expected = expected.replace("tres z", "  y\r\ntres z")
            command[1].write_bytes(expected.encode())

        with self.assertRaisesRegex(ValueError, "paso 5"):
            self.run_case(skip_terminator, mouse=True)
        self.assertFalse((self.output / "report.json").exists())

    def test_mouse_uses_platform_shortcuts(self):
        keys = editing.mouse_case()[1][-1][1]
        for system in ("Linux", "Windows", "Darwin"):
            with self.subTest(system=system):
                shortcut = runner.instructions(system, keys)
                self.assertIn("triple clic", shortcut[1])
                expected = (["Fn+Retroceso", "Cmd+S", "Cmd+Mayús+W"] if system == "Darwin"
                            else ["Supr", "Ctrl+S", "Ctrl+Mayús+W"])
                self.assertEqual(shortcut[2:], expected)

    def test_choose_one_mouse_or_tab_report(self):
        with self.assertRaisesRegex(ValueError, "un solo recorrido"):
            self.run_case(AssertionError("No abrir una ventana"), mouse=True, tabs=True)
        self.assertFalse(self.output.exists())

    def test_mac_uses_option_and_command_for_different_actions(self):
        steps = editing.word_case()[1]
        self.assertEqual(runner.instructions("Darwin", steps[0][1]), [
            "Cmd+Arriba", "Opción+Mayús+Derecha", "Opción+Mayús+Derecha",
            "Opción+Retroceso", "Cmd+S", "Cmd+Mayús+W"])
        self.assertEqual(runner.instructions("Darwin", steps[1][1])[1:-2],
                         ["Opción+Fn+Retroceso", "Cmd+Z", "x", "Opción+Fn+Retroceso"])
        self.assertEqual(runner.instructions("Darwin", steps[2][1])[1:-2],
                         ["Abajo", "Cmd+Derecha", "Opción+Mayús+Izquierda", "x"])
        self.assertEqual(runner.instructions("Windows", steps[1][1])[1:-2],
                         ["Ctrl+Supr", "Ctrl+Z", "x", "Ctrl+Supr"])

    def test_tab_sequence_uses_three_views_and_control_for_history(self):
        initial, steps = editing.tab_case()
        self.assertEqual(runner.instructions("Darwin", steps[0][1]), [
            "Cmd+Arriba", "Cmd+N", "Cmd+N", "Cmd+Mayús+]", "x", "Cmd+S", "Cmd+Mayús+W"])
        self.assertEqual(runner.instructions("Darwin", steps[1][1])[1:-2], [
            "Cmd+N", "Cmd+N", "Ctrl+Tab (soltar Ctrl)", "Cmd+Mayús+[", "y"])
        for system in ("Linux", "Windows"):
            self.assertEqual(runner.instructions(system, steps[0][1])[1:-2],
                             ["Ctrl+N", "Ctrl+N", "Ctrl+Av Pág", "x"])
            self.assertEqual(runner.instructions(system, steps[1][1])[1:-2],
                             ["Ctrl+N", "Ctrl+N", "Ctrl+Tab (soltar Ctrl)", "Ctrl+Re Pág", "y"])
        markers = iter(["x", "y"])

        def save(command, **kwargs):
            doc = command[1]
            doc.write_bytes(next(markers).encode() + doc.read_bytes())

        self.run_case(save, tabs=True)
        report = json.loads((self.output / "report.json").read_bytes())
        self.assertNotIn("words", report)
        self.assertEqual(len(report["tabs"]), 2)
        self.assertEqual(report["tabs"][1]["after"], hashlib.sha256(("yx" + initial).encode()).hexdigest())

    def test_untitled_destination_fails_if_the_file_never_changes(self):
        for terminal, answers in ((False, []), (True, ["n"]), (True, [EOFError])):
            with self.subTest(terminal=terminal, answers=answers), \
                    patch("native_prompts.sys.stdin.isatty", return_value=terminal), \
                    patch("builtins.input", side_effect=answers):
                with self.assertRaisesRegex(ValueError, "paso 1"):
                    self.run_case(lambda *args, **kwargs: None, tabs=True)
                self.assertFalse((self.output / "report.json").exists())
            shutil.rmtree(self.output)

    def test_letters_are_not_shown_as_conjunctions(self):
        for _, keys, _ in editing.tab_case()[1]:
            text = spoken(runner.instructions("Linux", keys))
            self.assertIn(f"→ escribe la letra {keys[-1]} → Ctrl+S", text)
            self.assertNotIn("→ y →", text)

    def test_repeat_an_untouched_step_and_record_it(self):
        texts = iter([None, "x", "y"])

        def save(command, **kwargs):
            text = next(texts)
            if text:
                command[1].write_bytes(text.encode() + command[1].read_bytes())

        with patch("native_prompts.sys.stdin.isatty", return_value=True), \
                patch("builtins.input", side_effect=["s"]):
            self.run_case(save, tabs=True)
        first, second = json.loads((self.output / "report.json").read_bytes())["tabs"]
        self.assertEqual(first["repeats"], 1)
        self.assertNotIn("repeats", second)
        self.assertTrue((self.output / "perfil-1-2").is_dir())

    def test_never_repeat_after_the_file_changed(self):
        def damage(command, **kwargs):
            command[1].write_bytes(b"")

        with patch("native_prompts.sys.stdin.isatty", return_value=True), \
                patch("builtins.input", side_effect=AssertionError("No ofrecer otro intento")):
            with self.assertRaisesRegex(ValueError, "paso 1"):
                self.run_case(damage, tabs=True)
        self.assertFalse((self.output / "report.json").exists())

    def test_each_window_reopens_the_exact_previous_bytes(self):
        initial, steps = editing.word_case()
        contents = [initial, *(result for _, _, result in steps)]
        profiles = set()

        def edit(command, *, cwd, env, check):
            binary, doc = command
            self.assertTrue(check)
            self.assertTrue(binary.is_relative_to(self.output))
            self.assertEqual(env["QT_QPA_PLATFORM"], "wayland")
            self.assertNotIn(cwd, profiles)
            self.assertEqual(doc.read_bytes(), contents[len(profiles)].encode())
            profiles.add(cwd)
            doc.write_bytes(contents[len(profiles)].encode())

        self.run_case(edit)
        report = json.loads((self.output / "report.json").read_bytes())
        self.assertNotIn("recovery", report)
        self.assertNotIn(str(self.root), json.dumps(report))
        self.assertEqual(set(report["binaries"]), {"vrs-qt"})
        self.assertEqual(len(profiles), 3)
        hashes = [hashlib.sha256(text.encode()).hexdigest() for text in contents]
        for i, row in enumerate(report["words"]):
            self.assertEqual([row["before"], row["after"]], hashes[i:i+2])
            self.assertEqual(row["exit_code"], 0)
        with self.assertRaises(FileExistsError):
            self.run_case(edit)

    def test_wrong_line_ending_stops_before_second_window(self):
        def corrupt(command, **kwargs):
            command[1].write_bytes(editing.word_case()[1][0][2].replace("\r\n", "\n").encode())

        with self.assertRaisesRegex(ValueError, "paso 1"):
            self.run_case(corrupt)
        self.assertFalse((self.output / "perfil-2").exists())
        self.assertFalse((self.output / "report.json").exists())

    def test_reject_corrupt_package_before_decompression(self):
        package = self.root / "preview.pkg.tar.zst"
        package.write_bytes(b"different")
        package.with_name(package.name + ".sha256").write_text("0" * 64 + "  preview.pkg.tar.zst\n")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.run_case(AssertionError("No se debe abrir ningún programa"), package)
        self.assertFalse(self.output.exists())


class PackagedEditingTests(unittest.TestCase):
    def test_mouse_reopens_exact_bytes_in_both_linux_profiles(self):
        root = Path(__file__).resolve().parents[1] / "parity/phase76g/mouse-words"
        report = json.loads((root / "guided.json").read_bytes())
        binary = json.loads((root / "sessions.json").read_bytes())["binaries"]["after"]
        for profile in ("xcb", "wayland"):
            with self.subTest(profile=profile):
                data = report[profile]
                self.assertEqual(data["diagnostic"]["qpa"], profile)
                self.assertEqual(data["diagnostic"]["binary"], binary)
                self.assertEqual(data["binaries"], {"vrs-qt": binary})
                previous, steps = editing.mouse_case()
                for row, (app, keys, content) in zip(data["mouse"], steps, strict=True):
                    self.assertEqual(row["product"], app)
                    self.assertEqual(row["instructions"], runner.instructions("Linux", keys))
                    self.assertEqual(row["before"], hashlib.sha256(previous.encode()).hexdigest())
                    self.assertEqual(row["after"], hashlib.sha256(content.encode()).hexdigest())
                    self.assertEqual(row["bytes"], len(content.encode()))
                    self.assertEqual(row["exit_code"], 0)
                    previous = content

    def test_tab_navigation_saved_the_expected_file_in_both_profiles(self):
        path = Path(__file__).resolve().parents[1] / "parity/phase76g/tab-mac/guided.json"
        evidence = json.loads(path.read_bytes())
        initial, steps = editing.tab_case()
        for profile in ("xcb", "wayland"):
            result = evidence[profile]
            self.assertEqual(result["diagnostic"]["qpa"], profile)
            self.assertEqual(result["binaries"]["vrs-qt"], result["diagnostic"]["binary"])
            self.assertEqual(result["binaries"], evidence["xcb"]["binaries"])
            previous = initial
            for row, (app, keys, content) in zip(result["tabs"], steps, strict=True):
                self.assertEqual(row["product"], app)
                self.assertEqual(row["instructions"], runner.instructions("Linux", keys))
                self.assertEqual(row["before"], hashlib.sha256(previous.encode()).hexdigest())
                self.assertEqual(row["after"], hashlib.sha256(content.encode()).hexdigest())
                self.assertEqual(row["bytes"], len(content.encode()))
                self.assertEqual(row["exit_code"], 0)
                previous = content

    def test_relocated_installation_and_saved_bytes_match_both_profiles(self):
        root = Path(__file__).resolve().parents[1] / "parity/phase76g"
        for trial in ("host", "pkg-recovery"):
            with self.subTest(trial=trial):
                build = json.loads((root / trial / "comparison.json").read_bytes())
                evidence = json.loads((root / trial / "guided.json").read_bytes())
                self.check_trial(evidence, build["binary"], build["archives"][0], trial == "pkg-recovery")

    def test_arch_with_a_retained_recovery_binary(self):
        root = Path(__file__).resolve().parents[1] / "parity/phase76g/rollback"
        build = json.loads((root / "arch.json").read_bytes())
        current = json.loads((root / "packages.json").read_bytes())
        prior = json.loads((root.parent / "rebuild/packages.json").read_bytes())
        evidence = json.loads((root / "guided.json").read_bytes())
        self.assertEqual(build["revision"], current["vrs-qt"]["revision"])
        self.assertIn(build["revision"][:12], build["package"])
        self.assertEqual(evidence["recovery"]["xcb"]["binaries"]["vrs-desktop"],
                         prior["vrs-desktop"]["binary"])
        self.check_trial(evidence, build["binary"], build["archive"], True)

    def test_combined_linux_reports_match_the_independent_package_runs(self):
        root = Path(__file__).resolve().parents[1] / "parity/phase76g"
        combined = json.loads((root / "paired-keys/guided.json").read_bytes())
        separate = json.loads((root / "rollback/guided.json").read_bytes())
        for profile in ("xcb", "wayland"):
            result = combined[profile]
            baseline = separate["recovery"][profile]
            for key in ("archive", "binaries", "diagnostic", "mode"):
                self.assertEqual(result[key], baseline[key])
            for case in ("words", "recovery"):
                self.assertEqual(result[case], separate[case][profile][case])

    def test_arch_session_replays_the_same_edits_with_one_source_archive(self):
        root = Path(__file__).resolve().parents[1] / "parity/phase76g/paired-keys"
        reports = json.loads((root / "arch-session.json").read_bytes())
        baseline = json.loads((root / "guided.json").read_bytes())
        for profile, session in (("xcb", "x11"), ("wayland", "wayland")):
            report = reports[profile]
            self.assertEqual(report["session"], dict(
                session_type=session, ssh=False, x_display=True, wayland_display=profile == "wayland"))
            self.assertEqual(report["revision"], "3b560dd3649a843776ddeb22c3c65e6819170aae")
            self.assertEqual(report["source_sha256"],
                             "553f5b0c598183cb120659f196c7f82b73bfdedf47bbd84475ec9f42d6a18c9f")
            self.assertEqual(report["diagnostic"]["runtime"]["qpa"], profile)
            self.assertEqual(report["diagnostic"]["binary"], report["binaries"]["vrs-qt"])
            for key in ("archive", "binaries"):
                self.assertEqual(report[key], reports["xcb"][key])
            for case in ("words", "recovery"):
                self.assertEqual(report[case], baseline[profile][case])

    def check_trial(self, evidence, binary, archive, packaged_recovery):
        fallback = evidence["recovery"]["xcb"]["binaries"]["vrs-desktop"]
        self.assertNotEqual(fallback, binary)
        for profile in ("xcb", "wayland"):
            self.assertEqual(evidence["recovery"][profile]["binaries"]["vrs-desktop"], fallback)
            for name, case in [("words", editing.word_case), ("recovery", runner.recovery_case)]:
                report = evidence[name][profile]
                if name == "words" or packaged_recovery:
                    self.assertEqual(report["archive"], archive)
                self.assertEqual(report["diagnostic"]["runtime"]["qpa"], profile)
                self.assertEqual(report["diagnostic"]["binary"], binary)
                self.assertEqual(report["binaries"]["vrs-qt"], binary)
                previous, steps = case()
                for row, (app, keys, saved) in zip(report[name], steps, strict=True):
                    self.assertEqual(row["product"], app)
                    self.assertEqual(row["instructions"], runner.instructions("Linux", keys))
                    self.assertEqual(row["exit_code"], 0)
                    self.assertEqual(row["before"], hashlib.sha256(previous.encode()).hexdigest())
                    self.assertEqual(row["after"], hashlib.sha256(saved.encode()).hexdigest())
                    self.assertEqual(row["bytes"], len(saved.encode()))
                    previous = saved
