"""Controles negativos de la instalación limpia sin Docker en la CI."""

from contextlib import chdir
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
