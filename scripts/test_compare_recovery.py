"""Comparación local de informes, incluidas incompatibilidades entre destinos."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory

import compare_recovery as recovery


ROOT = Path(__file__).resolve().parents[1] / "parity/phase76g/paired-keys"


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        # Datos simulados a partir de un recorrido de X11. Ningún proceso gráfico.
        self.control = json.loads((ROOT / "arch-session.json").read_bytes())["xcb"]
        self.control["index"] = "1" * 64
        self.trial = deepcopy(self.control)
        self.trial["binaries"]["vrs-desktop"] = "2" * 64
        self.trial["rollback"] = dict(
            previous_index_sha256="3" * 64,
            previous_archive="4" * 64,
            previous_source_sha256="5" * 64,
            revisions={"vrs-qt": self.control["revision"], "vrs-desktop": "b" * 40},
        )

    def emulate(self, system, qpa, arch, **fields):
        for report in (self.control, self.trial):
            info = report["diagnostic"]
            info.update(system=system, host=arch, qpa=qpa,
                        modules={name: "6" * 64 for name in (*recovery.MODULES, "platform")})
            info["runtime"].update(qpa=qpa, qt_arch=arch, system_arch=arch, **fields)
            del report["archive"], report["source_sha256"]
            report["session"] = dict(ssh=False)
            if system == "Windows":
                report["session"]["rdp"] = True
            for name, (_, steps) in recovery.recovery_cases(True).items():
                for record, (_, keys, _) in zip(report[name], steps, strict=True):
                    record["instructions"] = recovery.instructions(system, keys)
        rollback = self.trial["rollback"]
        del rollback["previous_source_sha256"], rollback["previous_archive"]

    def test_clipboard_recovery_with_current_and_previous_egui(self):
        samples = json.loads((ROOT.parent / "guided/clipboard.json").read_bytes())
        cases = recovery.recovery_cases(False, clipboard=True)
        for qpa in ("xcb", "wayland"):
            current, prior = (samples[k][qpa] for k in ("current", "previous"))
            for report in (current, prior):
                self.assertEqual(recovery.check_diagnostic(report["diagnostic"]), "Linux")
                self.assertEqual(report["diagnostic"]["qpa"], qpa)
                self.assertEqual(report["binaries"]["vrs-qt"], report["diagnostic"]["binary"])
                recovery.session_details(report["session"], "Linux", qpa)
                recovery.check_steps(report, "Linux", cases)
                steps = report["clipboard"]
                self.assertEqual(steps[0]["before"], steps[-1]["after"])
                self.assertEqual([step["bytes"] for step in steps], [51, 37, 36])
                self.assertFalse(report["recovery"][0]["conflict"]["terminal"])
            self.assertEqual(current["diagnostic"], prior["diagnostic"])
            self.assertNotEqual(current["binaries"]["vrs-desktop"], prior["binaries"]["vrs-desktop"])
            self.assertEqual(current["clipboard"], prior["clipboard"])
            self.assertEqual(current["recovery"], prior["recovery"])

    def test_comparison_rejects_missing_steps_and_incorrect_paste(self):
        samples = json.loads((ROOT.parent / "guided/clipboard.json").read_bytes())
        steps = samples["current"]["xcb"]["clipboard"]
        self.control["clipboard"] = steps
        with self.assertRaisesRegex(ValueError, "recorridos"):
            recovery.compare(self.control, self.trial)
        self.trial["clipboard"] = deepcopy(steps)
        self.assertEqual(recovery.compare(self.control, self.trial)["saved_bytes"]["clipboard"], [51, 37, 36])
        for bad in (steps[:2], [dict(steps[0], after=steps[0]["before"]), *steps[1:]]):
            with self.assertRaisesRegex(ValueError, "clipboard"):
                recovery.compare(dict(self.control, clipboard=bad), dict(self.trial, clipboard=bad))

    def test_ime_evidence_in_isolated_linux_sessions(self):
        reports = json.loads((ROOT.parent / "guided/ime.json").read_bytes())
        for qpa in ("xcb", "wayland"):
            report = reports[qpa]
            self.assertEqual(recovery.check_diagnostic(report["diagnostic"]), "Linux")
            self.assertEqual(report["diagnostic"]["qpa"], qpa)
            recovery.session_details(report["session"], "Linux", qpa)
            recovery.check_steps(report, "Linux", recovery.recovery_cases(False, ime=True))
            for record in report["ime"][:2]:
                self.assertFalse(record["observation"]["terminal"])

    def test_both_runs_require_the_same_ime_observations(self):
        records = json.loads((ROOT.parent / "guided/ime.json").read_bytes())["xcb"]["ime"]
        self.control["ime"] = records
        with self.assertRaisesRegex(ValueError, "recorridos"):
            recovery.compare(self.control, self.trial)
        self.trial["ime"] = deepcopy(records)
        result = recovery.compare(self.control, self.trial)
        self.assertEqual(result["ime"], {"terminal": False})
        self.assertEqual(result["saved_bytes"]["ime"], [2206, 2209, 2206])
        self.trial["ime"][0]["observation"]["terminal"] = True
        with self.assertRaisesRegex(ValueError, "observaciones"):
            recovery.compare(self.control, self.trial)
        for field, value in (("confirmed", 1), ("terminal", 0), ("prompt", "otra pregunta")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                invalid = deepcopy(records)
                invalid[1]["observation"][field] = value
                recovery.compare(dict(self.control, ime=invalid), dict(self.trial, ime=invalid))

    def test_both_revisions_must_verify_the_same_conflict(self):
        first = self.control["recovery"][0]
        original, _ = recovery.recovery_cases(False)["recovery"]
        external = sha256(("r" + original).encode()).hexdigest()
        first["conflict"] = dict(writer="vrs-desktop", written=external, blocked=external,
                                 restored=first["before"], terminal=True, confirmed=True,
                                 instructions=recovery.writer_steps("Linux"))
        with self.assertRaisesRegex(ValueError, "conflicto"):
            recovery.compare(self.control, self.trial)
        self.trial["recovery"][0]["conflict"] = deepcopy(first["conflict"])
        self.assertEqual(recovery.compare(self.control, self.trial)["conflict"], {"terminal": True})
        for key, value in (("blocked", first["after"]), ("written", first["before"]),
                           ("restored", external), ("terminal", 1), ("confirmed", False),
                           ("instructions", recovery.writer_steps("Darwin"))):
            with self.subTest(key=key):
                control, trial = deepcopy(self.control), deepcopy(self.trial)
                for report in (control, trial):
                    report["recovery"][0]["conflict"][key] = value
                with self.assertRaises(ValueError):
                    recovery.compare(control, trial)

    def test_windows_client_and_msvc(self):
        self.emulate("Windows", "windows", "x86_64", abi="msvc", host_os={"windows_11": True})
        result = recovery.compare(self.control, self.trial)
        self.assertTrue(result["session"]["rdp"])
        self.assertEqual(result["saved_bytes"], {"words": [39, 39, 25], "recovery": [6786, 6787, 6786]})
        for fields in (dict(abi="mingw"), dict(abi="msvc", host_os={"windows_11": False})):
            for report in (self.control, self.trial):
                report["diagnostic"]["runtime"].update(fields)
            with self.assertRaises(ValueError):
                recovery.compare(self.control, self.trial)

    def test_xwayland_is_distinct_from_an_x11_session(self):
        for report in (self.control, self.trial):
            report["session"].update(session_type="wayland", wayland_display=True, private="HOME")
        data = recovery.compare(self.control, self.trial)
        self.assertEqual((data["qpa"], data["session"]["session_type"]), ("xcb", "wayland"))
        self.assertNotIn("private", data["session"])
        for report in (self.control, self.trial):
            report["session"]["x_display"] = False
        with self.assertRaisesRegex(ValueError, "pantalla"):
            recovery.compare(self.control, self.trial)

    def test_intel_mac_cannot_be_recorded_as_apple_silicon(self):
        self.emulate("Darwin", "cocoa", "x86_64", translated=False)
        self.assertEqual(recovery.compare(self.control, self.trial)["arch"], "x86_64")
        for report in (self.control, self.trial):
            report["diagnostic"]["runtime"]["system_arch"] = "arm64"
        with self.assertRaises(ValueError):
            recovery.compare(self.control, self.trial)

    def test_apple_silicon_and_rosetta(self):
        self.emulate("Darwin", "cocoa", "arm64", translated=False)
        self.assertEqual(recovery.compare(self.control, self.trial)["arch"], "arm64")
        for report in (self.control, self.trial):
            report["diagnostic"]["runtime"]["translated"] = True
        with self.assertRaisesRegex(ValueError, "Rosetta"):
            recovery.compare(self.control, self.trial)

    def test_wrong_previous_pair_or_incompatible_platform(self):
        for field in ("index", "diagnostic", "revision", "session", "source_sha256", "archive"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                recovery.compare(self.control, {**self.trial, field: "0" * 64})
        for field, replacement in [
            ("previous_index_sha256", self.control["index"]),
            ("previous_archive", self.control["archive"]),
            ("previous_source_sha256", self.control["source_sha256"]),
            ("revisions", {"vrs-qt": "0" * 40, "vrs-desktop": "b" * 40}),
        ]:
            trial = deepcopy(self.trial)
            trial["rollback"][field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                recovery.compare(self.control, trial)
        with self.assertRaises(ValueError):
            recovery.compare(self.control, {**self.trial, "binaries": self.control["binaries"]})
        with self.assertRaises(ValueError):
            recovery.compare(self.trial, self.control)

    def test_validate_each_save_even_if_both_reports_agree(self):
        for field, wrong in [("bytes", 6787), ("instructions", []), ("before", "1" * 64),
                             ("after", "2" * 64), ("exit_code", 1), ("product", "vrs-desktop")]:
            reports = deepcopy((self.control, self.trial))
            for report in reports:
                report["recovery"][0][field] = wrong
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "paso 1"):
                recovery.compare(*reports)
        self.trial["recovery"].pop()
        with self.assertRaisesRegex(ValueError, "incompleto"):
            recovery.compare(self.control, self.trial)

    def test_words_optional_only_when_both_omit_them(self):
        del self.trial["words"]
        with self.assertRaises(ValueError):
            recovery.compare(self.control, self.trial)
        del self.control["words"]
        self.assertEqual(recovery.compare(self.control, self.trial)["saved_bytes"],
                         {"recovery": [6786, 6787, 6786]})

    def test_public_arch_packages_saved_the_expected_bytes_across_both_versions(self):
        data = json.loads((ROOT.parent / "arch/public.json").read_bytes())
        prior = json.loads((ROOT / "arch-return/xcb-fallback.json").read_bytes())
        self.assertEqual(data["previous_desktop_sha256"], prior["binaries"]["vrs-desktop"])
        self.assertNotEqual(data["desktop_sha256"], data["previous_desktop_sha256"])
        self.assertTrue(data["runtime"]["same_pair_rejected"])
        self.assertEqual(data["metadata_changed"], [".BUILDINFO", ".MTREE"])
        cases = recovery.recovery_cases(True, full_input=True)
        expected = {
            case: [
                dict(product=product, after=sha256(saved.encode()).hexdigest(),
                     bytes=len(saved.encode()), exit_code=0)
                for product, _, saved in steps
            ]
            for case, (_, steps) in cases.items()
        }
        for qpa in ("xcb", "wayland"):
            sessions = data["profiles"][qpa]["cases"]
            for mode in ("control", "fallback"):
                with self.subTest(qpa=qpa, mode=mode):
                    self.assertEqual(sessions[mode], expected)

    def test_full_input_evidence_checks_each_save_on_both_linux_backends(self):
        for filename in ("full-input.json", "conflict.json"):
            samples = json.loads((ROOT.parent / "guided" / filename).read_bytes())
            for qpa in ("xcb", "wayland"):
                with self.subTest(filename=filename, qpa=qpa):
                    report = samples[qpa]
                    self.assertEqual(report["diagnostic"]["qpa"], qpa)
                    self.assertEqual(recovery.check_diagnostic(report["diagnostic"]), "Linux")
                    self.assertEqual(report["binaries"]["vrs-qt"], report["diagnostic"]["binary"])
                    recovery.check_steps(report, "Linux", recovery.recovery_cases(True, full_input=True))
                    first = report["recovery"][0]
                    self.assertEqual("conflict" in first, filename == "conflict.json")
                    if "conflict" in first:
                        self.assertFalse(first["conflict"]["terminal"])
            self.assertEqual(samples["xcb"]["binaries"], samples["wayland"]["binaries"])

    def test_extra_input_must_be_complete_and_match_even_if_both_reports_agree(self):
        sample = json.loads((ROOT.parent / "guided/full-input.json").read_bytes())["xcb"]
        for report in (self.control, self.trial):
            report.update(tabs=deepcopy(sample["tabs"]), mouse=deepcopy(sample["mouse"]))
        sizes = recovery.compare(self.control, self.trial)["saved_bytes"]
        self.assertEqual(sizes["tabs"], [28, 29])
        self.assertEqual(sizes["mouse"], [92, 80, 68, 54, 46])
        for report in (self.control, self.trial):
            report["mouse"][4]["bytes"] += 2
        with self.assertRaisesRegex(ValueError, "mouse · paso 5"):
            recovery.compare(self.control, self.trial)
        for report in (self.control, self.trial):
            del report["mouse"]
            with self.assertRaisesRegex(ValueError, "recorridos completos"):
                recovery.compare(self.control, self.trial)

    def test_command_reads_only_reports_and_fails_closed(self):
        with TemporaryDirectory() as temp:
            current = Path(temp) / "control.json"
            previous = Path(temp) / "anterior.json"
            current.write_text(json.dumps(self.control), encoding="utf8")
            previous.write_text(json.dumps(self.trial), encoding="utf8")
            with (patch("sys.argv", ["compare_recovery.py", str(current), str(previous)]),
                  patch("subprocess.run") as run, patch("builtins.print") as display):
                recovery.main()
                self.assertEqual(json.loads(display.call_args.args[0])["qpa"], "xcb")
                previous.write_bytes(b"{}")
                with self.assertRaises(SystemExit) as error, patch("sys.stderr"):
                    recovery.main()
                self.assertEqual(error.exception.code, 2)
                run.assert_not_called()


class RecordedRecoveryTests(unittest.TestCase):
    def test_arch_fallback_matches_previous_session_in_both_profiles(self):
        directory = ROOT / "arch-return"
        prior = json.loads((ROOT / "arch-session.json").read_bytes())
        env = json.loads((directory / "environment.json").read_bytes())
        self.assertTrue(env["same_pair_rejected"])
        self.assertEqual(env["interfaces"], ["lo"])
        self.assertTrue(env["read_only_root"])
        self.assertNotEqual(env["uid"], 0)
        for qpa in ("xcb", "wayland"):
            control = json.loads((directory / f"{qpa}-control.json").read_bytes())
            trial = json.loads((directory / f"{qpa}-fallback.json").read_bytes())
            result = recovery.compare(control, trial)
            self.assertEqual((result["system"], result["qpa"]), ("Linux", qpa))
            self.assertEqual(result["qt_revision"], "1dc17c042297350b49e0a5bb58f831ab757ab039")
            self.assertEqual(result["egui_previous"], prior[qpa]["revision"])
            self.assertEqual(trial["binaries"]["vrs-desktop"], prior[qpa]["binaries"]["vrs-desktop"])
            for field in ("archive", "source_sha256"):
                self.assertEqual(trial["rollback"]["previous_" + field], prior[qpa][field])
            for case in ("words", "recovery"):
                self.assertEqual(trial[case], prior[qpa][case])
