"""Política de selección de máquinas y estimación a partir de trabajos de Actions."""

import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import ci_host
import ci_matrix
from ci_usage import report


class WindowsBuildTests(unittest.TestCase):
    def test_native_build_annotations(self):
        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / ".github/msvc.json").read_text("utf8"))
        compiler, linker = [m["pattern"][0] for m in config["problemMatcher"]]
        for pattern, line, expected in [
            (compiler, r"D:\vrs\qt\file.cpp(90,39): error C1234: invalid capture",
             {"file": r"D:\vrs\qt\file.cpp", "line": "90", "code": "C1234"}),
            (linker, "LINK : fatal error LNK1104: missing library", {"code": "LNK1104"}),
        ]:
            match = re.match(pattern["regexp"], line)
            self.assertIsNotNone(match)
            self.assertEqual(match[pattern["severity"]], "error")
            for name, value in expected.items():
                self.assertEqual(match[pattern[name]], value)
            self.assertIsNone(re.match(pattern["regexp"], line.replace("error", "warning")))


class TestAnnotations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1]
        config = json.loads((root / ".github/tests.json").read_text("utf8"))
        cls.rules = {m["owner"]: m["pattern"] for m in config["problemMatcher"]}

    def test_failure_messages(self):
        for owner, line in [
            ("vrs-rust-test", "test interactions::search_keeps ... FAILED"),
            ("vrs-lsp-definition",
             'assertion `left == right` failed: F12 seleccionó "", estado del editor: "Sin definición local"'),
            ("vrs-ctest", " 6/13 Test  #6: drop ............***Failed    0.27 sec"),
            ("vrs-ctest", "11/13 Test #11: search ..........***Timeout  30.00 sec"),
            ("vrs-qt-check", "Fallo en 70: rows->item(2)->text().contains(\"ñ.txt\")"),
        ]:
            with self.subTest(line=line):
                rule, = self.rules[owner]
                match = re.match(rule["regexp"], line)
                self.assertIsNotNone(match)
                self.assertIn(match[rule["message"]], line)
                for passed in ("test search ... ok", " 1/13 Test  #1: drop ..... Passed  0.27 sec"):
                    self.assertIsNone(re.match(rule["regexp"], passed))

    def test_package_diagnostics_keep_paths_and_unicode(self):
        rule, = self.rules["vrs-install"]
        for line in (
            "ValueError: Dependencia ausente de QtGui · @rpath/QtDBus.framework/QtDBus",
            "FileNotFoundError: [Errno 2] No such file or directory: 'VRS edición 東京/QtCore'",
            "subprocess.CalledProcessError: Command ['vrs-qt', '--check-install'] returned non-zero exit status 1.",
            "subprocess.TimeoutExpired: Command 'vrs-qt' timed out after 30 seconds",
        ):
            with self.subTest(line=line):
                match = re.match(rule["regexp"], line)
                self.assertEqual(match[rule["message"]], line)
        for line in ("    raise ValueError(message)", "Darwin arm64 vrs-qt", "test ValueError: ok"):
            self.assertIsNone(re.match(rule["regexp"], line))

    def test_cocoa_compiler_diagnostics(self):
        rule, = self.rules["vrs-clang"]
        path = "/Users/runner/work/vrs/vrs/qt/macos/menu_test.mm"
        for reason in ("error: expected expression", "fatal error: 'QMenuBar' file not found"):
            match = re.match(rule["regexp"], f"{path}:43:9: {reason}")
            self.assertEqual(match[rule["file"]], path)
            self.assertEqual(match[rule["line"]], "43")
            self.assertEqual(match[rule["column"]], "9")
            self.assertEqual(match[rule["message"]], reason)
        self.assertIsNone(re.match(rule["regexp"], f"{path}:43:9: note: expanded from macro"))

    def test_panic_location_and_deploy_reason(self):
        rule, = self.rules["vrs-rust-panic"]
        for pid in ["", " (12896)"]:
            line = f"thread 'interactions::search'{pid} panicked at crates/qt-bridge/src/tests.rs:359:5:"
            match = re.match(rule["regexp"], line)
            self.assertEqual(match[rule["file"]], "crates/qt-bridge/src/tests.rs")
            self.assertEqual(match[rule["line"]], "359")
            self.assertEqual(match[rule["column"]], "5")
        location, detail = self.rules["vrs-cmake"]
        line = "CMake Error at C:/Qt/Qt6CoreDeploySupport.cmake:535 (message):"
        match = re.match(location["regexp"], line)
        self.assertEqual(match[location["file"]], "C:/Qt/Qt6CoreDeploySupport.cmake")
        self.assertEqual(match[location["line"]], "535")
        message = "Executing windeployqt.exe failed: 1"
        self.assertEqual(re.match(detail["regexp"], "  " + message)[detail["message"]], message)


class HostTests(unittest.TestCase):
    def test_every_runner_requires_the_corresponding_native_compiler(self):
        self.assertEqual(set(ci_host.TARGETS), {*ci_matrix.STANDARD, ci_matrix.INTEL})
        for runner, (system, arch, host) in ci_host.TARGETS.items():
            machine = "AMD64" if system == "Windows" else arch
            verbose = f"rustc 1.101.0\nhost: {host}\nrelease: 1.101.0\n"
            for label in ci_host.TARGETS:
                with self.subTest(runner=runner, label=label):
                    if label == runner:
                        actual = ci_host.verify(label, system, machine, verbose, None)
                        self.assertEqual(actual, arch)
                    else:
                        with self.assertRaises(ValueError):
                            ci_host.verify(label, system, machine, verbose, None)

    def test_rejects_cross_builds_and_ambiguous_hosts(self):
        host = "host: x86_64-pc-windows-msvc"
        for verbose, target in [
            ("", None),
            (host + "\n" + host, None),
            ("host: x86_64-pc-windows-gnu", None),
            (host, "aarch64-pc-windows-msvc"),
        ]:
            with self.assertRaises(ValueError):
                ci_host.verify("windows-latest", "Windows", "AMD64", verbose, target)

    def test_rejects_intel_compiler_on_an_arm_host(self):
        with self.assertRaises(ValueError):
            ci_host.verify("macos-15", "Darwin", "arm64", "host: x86_64-apple-darwin", None)


class MatrixTests(unittest.TestCase):
    def test_manual_tags_and_milestones(self):
        self.assertTrue(ci_matrix.reason("workflow_dispatch", {}, "refs/heads/main"))
        self.assertTrue(ci_matrix.reason("push", {}, "refs/tags/v1"))
        for title in ("Fase 7.6A.3: grupos", "[ci full] empaquetar"):
            event = {
                "before": "a",
                "after": "b",
                "commits": [{"message": title}, {"message": "ajuste"}],
            }
            self.assertTrue(ci_matrix.reason("push", event, "refs/heads/main"))

    def test_uses_full_git_range_and_includes_removed_platform_files(self):
        # Ejercitar los dos tipos de diff sin tocar el checkout del usuario.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)

        def git(*args):
            return subprocess.check_output(
                ["git", "-C", root, *args], text=True
            ).strip()

        def commit():
            git("add", "-A")
            git(
                "-c",
                "user.name=CI",
                "-c",
                "user.email=test@example.org",
                "commit",
                "-qm",
                "test",
            )
            return git("rev-parse", "HEAD")

        git("init", "-q")
        source = root / "lib.rs"
        source.write_text("fn f() {}")
        apple = root / "macos.rs"
        apple.write_text("fn run() {}")
        base = commit()
        source.write_text("fn nuevo() {}")
        head = commit()
        payload = {"before": base, "after": head, "commits": []}
        with patch.dict(
            os.environ, {"GIT_DIR": str(root / ".git"), "GIT_WORK_TREE": str(root)}
        ):
            self.assertIsNone(ci_matrix.reason("push", payload, "refs/heads/main"))
            source.write_text('#[cfg(target_arch = "x86_64")]\nfn nuevo() {}')
            pr = {"title": "ajuste", "base": {"sha": base}, "head": {"sha": commit()}}
            self.assertTrue(ci_matrix.reason("pull_request", {"pull_request": pr}, ""))
            source.write_text("fn nuevo() {}")
            apple.rename(root / "portable.rs")
            payload["after"] = commit()
            self.assertTrue(ci_matrix.reason("push", payload, "refs/heads/main"))

    @patch(
        "ci_matrix.subprocess.check_output",
        side_effect=subprocess.CalledProcessError(1, "git"),
    )
    def test_missing_base_is_conservative(self, diff):
        event = {"before": "0" * 40, "after": "abc", "commits": []}
        self.assertTrue(ci_matrix.reason("push", event, "refs/heads/main"))

    def test_build_inputs(self):
        for path in (
            "Cargo.lock",
            "crates/ui/Cargo.toml",
            "qt/build.rs",
            "qt/CMakeLists.txt",
            "ui/main.cpp",
            ".github/workflows/ci.yml",
        ):
            self.assertRegex(path, ci_matrix.PLATFORM)

    def test_groups_needs_one_package_runner(self):
        with self.assertRaises(ValueError):
            ci_matrix.package_retry("workflow_dispatch", {"inputs": {"groups": "true"}})
        for runner in ("windows-latest", "macos-15", "macos-15-intel"):
            inputs = dict(groups="true", retry_package=runner)
            self.assertEqual(ci_matrix.package_retry("workflow_dispatch", {"inputs": inputs}), runner)

    def test_growth_only_on_one_mac_and_without_other_probes(self):
        for mac in ("macos-15", "macos-15-intel"):
            inputs = dict(retry_package=mac, mac_growth="true")
            self.assertEqual(ci_matrix.package_retry("workflow_dispatch", {"inputs": inputs}), mac)
            for change in (dict(mac_memory="true"), dict(groups="true"), dict(compare="true"),
                           dict(retry_package="none"), dict(retry_package="windows-latest")):
                with self.assertRaises(ValueError):
                    ci_matrix.package_retry("workflow_dispatch", {"inputs": inputs | change})

    def test_memory_needs_a_single_mac_without_reference(self):
        for mac in ("macos-15", "macos-15-intel"):
            event = {"inputs": {"retry_package": mac, "mac_memory": "true"}}
            self.assertEqual(ci_matrix.package_retry("workflow_dispatch", event), mac)
        for fields in ({}, dict(retry_package="windows-latest"), dict(retry_package="macos-15", compare="true"),
                       dict(retry_package="macos-15-intel", groups="true")):
            with self.assertRaises(ValueError):
                ci_matrix.package_retry("workflow_dispatch", {"inputs": dict(mac_memory="true", **fields)})

    def test_package_retry_requires_an_explicit_supported_manual_target(self):
        for runner in ("windows-latest", "macos-15", "macos-15-intel"):
            payload = {"inputs": {"retry_package": runner}}
            self.assertEqual(ci_matrix.package_retry("workflow_dispatch", payload), runner)
            for event in ("push", "pull_request"):
                self.assertIsNone(ci_matrix.package_retry(event, payload))
        for runner in ("self-hosted", "ubuntu-latest", "unknown"):
            with self.assertRaises(ValueError):
                ci_matrix.package_retry("workflow_dispatch", {"inputs": {"retry_package": runner}})
        self.assertIsNone(ci_matrix.package_retry("workflow_dispatch", {"inputs": {"retry_package": "none"}}))

    def test_timing_retry_never_reduces_push_or_pr_coverage(self):
        payload = {"inputs": {"retry_timing": "both-macs"}}
        for event in ("push", "pull_request"):
            self.assertEqual(ci_matrix.timing_retry(event, payload), [])
        self.assertEqual(ci_matrix.timing_retry("workflow_dispatch", payload), ["macos-15", "macos-15-intel"])
        for runner in ("windows-latest", "macos-15", "macos-15-intel"):
            self.assertEqual(ci_matrix.timing_retry("workflow_dispatch", {"inputs": {"retry_timing": runner}}), [runner])
        for change in (dict(retry_timing="self-hosted"), dict(retry_package="macos-15"), dict(packages="true"), dict(compare="true")):
            with self.assertRaises(ValueError):
                ci_matrix.timing_retry("workflow_dispatch", {"inputs": payload["inputs"] | change})

    def test_output_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp) / "event"
            event.write_text("{}")
            env = {
                "GITHUB_EVENT_PATH": str(event),
                "GITHUB_OUTPUT": str(Path(tmp) / "out"),
                "GITHUB_EVENT_NAME": "workflow_dispatch",
                "GITHUB_REF": "refs/heads/main",
            }
            for reason in (None, "hito"):
                output = Path(env["GITHUB_OUTPUT"])
                output.write_text("")
                with patch.dict(os.environ, env), patch(
                    "ci_matrix.reason", return_value=reason
                ):
                    ci_matrix.main()
                values = dict(
                    line.split("=", 1) for line in output.read_text().splitlines()
                )
                expected = ["ubuntu-latest", "windows-latest", "macos-15"]
                if reason:
                    expected.append("macos-15-intel")
                self.assertEqual(json.loads(values["runners"]), expected)
                self.assertEqual(json.loads(values["full"]), bool(reason))
                self.assertFalse(json.loads(values["package_only"]))
            event.write_text(json.dumps({"inputs": {"retry_package": "windows-latest"}}))
            output.write_text("")
            with patch.dict(os.environ, env):
                ci_matrix.main()
            result = dict(line.split("=", 1) for line in output.read_text().splitlines())
            self.assertEqual(json.loads(result["runners"]), ["windows-latest"])
            self.assertEqual(result["full"], "false")
            self.assertEqual(result["package_only"], "true")


class UsageTests(unittest.TestCase):
    def test_partial_retry_rounding_and_exclusions(self):
        job = {
            "name": "check",
            "runner_id": 7,
            "labels": ["macos-15-intel"],
            "steps": [{}],
            "conclusion": "success",
            "run_attempt": 1,
            "started_at": "2026-01-01T10:00:00Z",
            "completed_at": "2026-01-01T10:01:01Z",
        }
        failed = dict(job, runner_id=8, labels=["windows-latest"], conclusion="failure")
        retry = dict(
            failed,
            run_attempt=2,
            conclusion="success",
            started_at="2026-01-01T10:02:00Z",
            completed_at="2026-01-01T10:03:00Z",
        )
        lines = list(
            report(
                [
                    dict(job, run_attempt=2),
                    job,
                    failed,
                    retry,
                    dict(job, completed_at=None),
                    dict(job, steps=[]),
                    dict(job, labels=["other"]),
                ]
            )
        )
        self.assertIn("| 1 | check | success | 61 | 2 | 0.124 |", lines)
        self.assertIn("| 2 | check | success | 60 | 1 | 0.010 |", lines)
        summary = "\n".join(lines)
        self.assertIn("Minutos redondeados de los trabajos medidos · 5", summary)
        self.assertIn("gratuito (0 USD)", summary)
        self.assertIn("En privado el equivalente bruto sería 0.154 USD", summary)
        self.assertIn("Excluidos · 3", lines[-1])

    def test_windows_client_counts_time_without_assuming_a_private_rate(self):
        job = dict(name="client", labels=["windows-11-arm"], runner_id=7, steps=[{}],
                   conclusion="failure", run_attempt=1, started_at="2027-01-02T07:15:10Z",
                   completed_at="2027-01-02T07:26:58Z")
        lines = list(report([job, dict(job, run_attempt=2)]))
        self.assertIn("| 1 | client | failure | 708 | 12 | Sin estimación |", lines)
        summary = "\n".join(lines)
        self.assertIn("Minutos redondeados de los trabajos medidos · 12", summary)
        self.assertIn("12 minutos sin tarifa verificada", summary)
        self.assertNotIn("equivalente bruto", summary)
        self.assertIn("Excluidos · 0", lines[-1])
