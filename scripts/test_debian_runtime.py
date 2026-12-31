"""Controles negativos de la instalación limpia sin Docker en la CI."""

from contextlib import chdir
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import debian_runtime as debian
from check_recovery import check_relocation


class DebianRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.index = {
            name: dict(revision="current", binary=name) for name in debian.PRODUCTS
        }
        self.manifests = {
            name: dict(
                product=name, revision="current", lock="same", files={"bin/" + name: name}
            )
            for name in debian.PRODUCTS
        }

    @patch("debian_runtime.verify")
    @patch("debian_runtime.subprocess.run")
    def test_clipboard_requires_a_separate_report_only_when_requested(self, run, verify):
        with tempfile.TemporaryDirectory() as work, chdir(work):
            out = Path("wayland")
            out.mkdir()
            smoke = dict(binary="vrs-qt", qpa="wayland")
            (out / "relocation.json").write_text(json.dumps(smoke))
            (out / "recovery.json").write_text('[{"bytes": 6786}]')
            baseline = debian.profile("wayland", Path("source"), self.index)
            self.assertNotIn("clipboard", baseline)
            self.assertNotIn("--clipboard", run.call_args.args[0])
            with self.assertRaises(FileNotFoundError):
                debian.profile("wayland", Path("source"), self.index, clipboard=True)
            (out / "clipboard.json").write_text('[{"bytes": 51}]')
            report = debian.profile("wayland", Path("source"), self.index, clipboard=True)
            self.assertIn("--clipboard", run.call_args.args[0])
            self.assertIn("--weston", run.call_args.args[0])
            self.assertEqual(report.pop("clipboard"), [{"bytes": 51}])
            self.assertEqual(report, baseline)

    def test_installed_candidates_match_guided_saves_on_both_backends(self):
        root = Path(__file__).resolve().parents[1] / "parity/phase76g/guided"
        guided = json.loads((root / "clipboard.json").read_bytes())
        # Restaurar los saltos LF del índice original tras un checkout con CRLF.
        index = (root / "clipboard-packages.json").read_text("utf8").encode()
        packages = json.loads(index)
        for variant, sample in (("current", "current"), ("fallback", "previous")):
            report = json.loads((root / f"clipboard-{variant}.json").read_bytes())
            self.assertEqual(report["index_sha256"], sha256(index).hexdigest())
            self.assertEqual("rollback" in report, variant == "fallback")
            self.assertEqual(report["interfaces"], ["lo"])
            self.assertTrue(report["read_only_root"])
            self.assertNotEqual(report["uid"], 0)
            for qpa in ("xcb", "wayland"):
                reference = guided[sample][qpa]
                binaries = reference["binaries"]
                self.assertEqual(binaries["vrs-qt"], packages["vrs-qt"]["binary"])
                self.assertEqual(
                    binaries["vrs-desktop"] == packages["vrs-desktop"]["binary"],
                    variant == "current",
                )
                self.assertEqual(report[qpa]["relocation"]["qpa"], qpa)
                for case in ("clipboard", "recovery"):
                    for actual, expected in zip(report[qpa][case], reference[case], strict=True):
                        self.assertEqual(actual["binary"], binaries[expected["product"]])
                        for key in ("product", "exit_code", "before", "after", "bytes"):
                            self.assertEqual(actual[key], expected[key])

    def test_runtime_without_toolchain(self):
        packages = {"qt6-wayland": "6.8.2", "weston": "14", "python3": "3.13"}
        self.assertEqual(debian.runtime_packages(packages), packages)
        for name in ["qt6-base-dev", "qt6-wayland-dev", "cargo", "g++", "qmake6"]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                debian.runtime_packages({**packages, name: "1"})

    def test_clean_comparison_uses_one_revision_and_lock(self):
        debian.validate_pair(self.manifests)
        for key in ("revision", "lock"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "distintas"):
                debian.validate_pair({**self.manifests,
                                      "vrs-desktop": {**self.manifests["vrs-desktop"], key: "other"}})

    def test_fallback_requires_another_revision_and_a_different_binary(self):
        for revision, binary in [("current", "older"), ("other", "vrs-desktop")]:
            previous = {"vrs-desktop": dict(revision=revision, binary=binary)}
            with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, "egui"):
                debian.rollback(self.index, previous, Path("unused"), "digest")

    def test_fallback_selects_only_the_previous_recovery_editor(self):
        with tempfile.TemporaryDirectory() as work, chdir(work):
            previous = {name: dict(revision="older", binary="old-" + name) for name in debian.PRODUCTS}
            Path("previous").mkdir()
            for source, pair in ((Path.cwd(), self.index), (Path("previous"), previous)):
                for name, entry in pair.items():
                    (source / f"{name}.tar.gz").write_text(entry["binary"])
            output = Path("selected")
            selected, info = debian.rollback(self.index, previous, output, "digest")
            self.assertEqual(info["previous_index_sha256"], "digest")
            self.assertEqual(selected, json.loads((output / "packages.json").read_bytes()))
            self.assertEqual(selected["vrs-qt"], self.index["vrs-qt"])
            self.assertEqual(selected["vrs-desktop"], previous["vrs-desktop"])
            self.assertEqual((output / "vrs-qt.tar.gz").read_text(), "vrs-qt")
            self.assertEqual((output / "vrs-desktop.tar.gz").read_text(), "old-vrs-desktop")
            self.assertEqual(Path("vrs-desktop.tar.gz").read_text(), "vrs-desktop")

    @patch("check_recovery.sp.check_output")
    def test_relocation_is_separate_from_user_document(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            path = out / "sesión 東京.txt"
            path.write_bytes(b"original\r\n")
            smoke = dict(binary="hash", qpa="wayland", exit_code=0)
            run.return_value = json.dumps(smoke)
            env = dict(WAYLAND_DISPLAY="vrs-g", QT_QPA_PLATFORM="wayland")
            check_relocation(out, env)
            self.assertEqual(run.call_args.kwargs["env"], env)
            self.assertEqual(run.call_args.args[0][-3:], [out / "vrs-qt", "--linux", "wayland"])
            self.assertEqual(json.loads((out / "relocation.json").read_text()), smoke)
            self.assertEqual(path.read_bytes(), b"original\r\n")
