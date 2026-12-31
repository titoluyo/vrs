"""Comprobar el ensayo de pacman sin instalar paquetes en el equipo de pruebas."""

from hashlib import sha256
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

import arch_transaction as arch
from native_cases import recovery_case


EVIDENCE = Path(__file__).resolve().parents[1] / "parity/phase76g/arch"


class TransactionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.trial = arch.Transaction(self.work)
        self.package = arch.Package(self.work / "vrs.pkg.tar.zst", "2", {}, "checksum")

    def test_isolation(self):
        command = self.trial.command
        self.assertEqual(command[:3], ["fakeroot", "--", "pacman"])
        for option in ("root", "config", "cachedir", "dbpath", "logfile", "hookdir"):
            self.assertEqual(command[command.index("--" + option) + 1].parent, self.work)
        self.assertNotIn("Include", (self.work / "pacman.conf").read_text("utf8"))

    def test_tampered_package_rejected_before_pacman(self):
        source = self.package.path
        source.write_bytes(b"alterado")
        source.with_name(source.name + ".sha256").write_text(f"{'0' * 64}  {source.name}\n")
        with patch.object(self.trial, "run") as run, self.assertRaisesRegex(ValueError, "SHA-256"):
            self.trial.stage(source, self.work / "copy")
        run.assert_not_called()

    def test_no_scriptlet_foreign_binary_or_special_permissions(self):
        for name, mode in ((".INSTALL", 0o644), ("usr/bin/other", 0o755),
                           (arch.BINARY, 0o644), (arch.BINARY, 0o4755)):
            with self.subTest(name=name, mode=mode), self.assertRaises(ValueError):
                arch.payload({name: (False, mode, 0, 0, 1, "digest")})

    def test_rollback_needs_strictly_older_version(self):
        with patch("arch_transaction.subprocess.check_output", return_value=b"0"), \
                patch.object(self.trial, "run") as run, self.assertRaisesRegex(ValueError, "menor"):
            self.trial.exercise(self.package, self.package, "xcb")
        run.assert_not_called()

    def test_unexpected_warning_is_not_success(self):
        result = CompletedProcess([], 0, "", "warning: changed file")
        with patch("arch_transaction.subprocess.run", return_value=result), \
                self.assertRaisesRegex(ValueError, "changed file"):
            self.trial.run("-Qkk", arch.NAME)

    def test_inventory_before_launch(self):
        (self.trial.root / "foreign").write_bytes(b"contenido")
        result = CompletedProcess([], 0, f"{arch.NAME} 2", "")
        with patch.object(self.trial, "run", return_value=result), patch("arch_transaction.smoke") as smoke, \
                self.assertRaisesRegex(ValueError, "Contenido"):
            self.trial.verify(self.package, {}, "xcb")
        smoke.assert_not_called()

    def test_uninstall_cannot_remove_foreign_file_or_leave_residue(self):
        def fake(*args, rejected=False):
            if "--assume-installed" in args:
                if rejected:
                    return CompletedProcess(args, 1, "", arch.BINARY)
            elif "-U" in args:
                return CompletedProcess(args, 1, "", " ".join(arch.DEPS))
            elif "-R" in args:
                if residue:
                    (self.trial.root / arch.BINARY).write_bytes(b"resto")
                else:
                    (self.trial.root / "usr/bin/ajeno.txt").unlink()
            return CompletedProcess(args, int(rejected), "", arch.NAME)

        for residue in (False, True):
            with self.subTest(residue=residue), patch.object(self.trial, "run", side_effect=fake), \
                    patch.object(self.trial, "verify"), self.assertRaisesRegex(ValueError, "retirada"):
                self.trial.exercise(self.package, None, "xcb")


class PacmanEvidenceTests(unittest.TestCase):
    def test_archive_and_runtime(self):
        prior = json.loads((EVIDENCE / "public.json").read_bytes())
        for qpa in ("xcb", "wayland"):
            report = json.loads((EVIDENCE / f"pacman-{qpa}.json").read_bytes())
            self.assertFalse(report["host_deps_checked"])
            self.assertEqual(report["virtual_dependencies"], list(arch.DEPS))
            self.assertEqual(report["owner_warnings"], 0)
            for key in ("conflict_rejected", "missing_rejected", "removed"):
                self.assertTrue(report[key])
            old, new, rollback = report["steps"]
            self.assertEqual([step["action"] for step in report["steps"]],
                             ["install", "upgrade", "rollback"])
            self.assertEqual(rollback, dict(old, action="rollback"))
            self.assertIn(old["archive"], prior["archives"])
            self.assertEqual(old["diagnostic"]["binary"], prior["binary"])
            self.assertNotEqual(new["diagnostic"]["binary"], prior["binary"])
            for step in report["steps"]:
                self.assertEqual(step["installed_files"], 124)
                self.assertEqual(step["diagnostic"]["runtime"]["qpa"], qpa)
                self.assertEqual(step["diagnostic"]["exit_code"], 0)

    def test_document_survives_downgrade_and_removal(self):
        prior = json.loads((EVIDENCE / "public.json").read_bytes())
        for qpa in ("xcb", "wayland"):
            report = json.loads((EVIDENCE / f"return-{qpa}.json").read_bytes())
            transaction = json.loads((EVIDENCE / f"pacman-{qpa}.json").read_bytes())
            self.assertEqual(report["qpa"], qpa)
            self.assertEqual(report["egui_revision"], prior["revision"])
            binaries = [transaction["steps"][1]["diagnostic"]["binary"],
                        prior["desktop_sha256"], prior["binary"]]
            initial, steps = recovery_case()
            checksum = sha256(initial.encode()).hexdigest()
            for record, binary, (name, _, expected) in zip(report["recovery"], binaries, steps, strict=True):
                self.assertEqual(record["binary"], binary)
                self.assertEqual(record["product"], name)
                self.assertEqual(record["exit_code"], 0)
                self.assertEqual(record["before"], checksum)
                checksum = sha256(expected.encode()).hexdigest()
                self.assertEqual(record["after"], checksum)
                self.assertEqual(record["bytes"], len(expected.encode()))
            self.assertEqual(report["after_removal"], checksum)
