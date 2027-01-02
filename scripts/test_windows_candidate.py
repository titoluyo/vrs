"""Pruebas de ZIP con cabeceras PE sintéticas, sin ejecutar los archivos."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from restore_desktop import restore
import candidate_pair as pair
import ci_packages
import windows_candidate as candidate
from check_install import digest
from native_recovery import instructions, recovery_case, word_case
import packaged_recovery as session


PE = b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0\x64\x86"


def inventory(product, target, metadata, directory):
    directory.mkdir(parents=True)
    candidate.write_json(directory / "dependencies.json", [])
    return []


class WindowsCandidateTests(unittest.TestCase):
    def test_software_rendering_is_outside_the_package(self):
        binary = self.base / "egui.exe"
        dll = self.base / "opengl.dll"
        binary.write_bytes(PE)
        dll.write_bytes(b"software")
        self.assertEqual(ci_packages.prepare_egui(self.base, binary, None), binary)
        copy = ci_packages.prepare_egui(self.base, binary, dll)
        self.assertEqual(copy.read_bytes(), PE)
        self.assertEqual((copy.parent / "opengl32.dll").read_bytes(), b"software")
        self.assertFalse((binary.parent / "opengl32.dll").exists())

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.qt = self.base / "instalación 東京"
        self.egui = self.base / "vrs-desktop.exe"
        self.egui.write_bytes(PE)
        self.bin = self.qt / "bin"
        (self.bin / "platforms").mkdir(parents=True)
        for name in ("vrs-qt.exe", "Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll", "platforms/qwindows.dll"):
            (self.bin / name).write_bytes(PE)
        (self.bin / "qt.conf").write_text("[Paths]\nPrefix=.\nPlugins=.\n", "utf8")
        for name in pair.LICENSES:
            (self.base / name).write_bytes(b"fixture")
        self.work = self.base / "ensayo"
        self.packages = self.base / "salida"
        self.index = self.packages / "packages.json"

    def build(self, dest, target=candidate.MSVC, notices=inventory, revision="a"):
        with patch.object(pair, "run", return_value=revision * 40), \
             patch.object(candidate, "metadata_for", return_value={}), \
             patch.object(candidate, "document", side_effect=notices):
            candidate.build(self.qt, self.egui, self.base, dest, target)

    def test_ci_checks_both_zip_pairs_before_launching_the_extracted_editor(self):
        with patch.object(candidate, "metadata_for", return_value={}), \
             patch.object(candidate, "document", side_effect=inventory), \
             patch.object(pair, "run", return_value="a" * 40) as revision, \
             patch.object(ci_packages.smoke_install, "run") as smoke:
            runtime = {"qt": ci_packages.QT, "qt_build": ci_packages.QT}
            smoke.return_value = dict(binary=digest(self.bin / "vrs-qt.exe"), runtime=runtime)
            result = ci_packages.verify_pair(self.qt, self.egui, self.work, "Windows", "x86_64")
            rollback = self.work / "respaldo"
            self.assertFalse((rollback / "vrs-qt").exists())
            self.assertEqual(digest(next((rollback / "vrs-desktop/bin").iterdir())), digest(self.egui))
            smoke.assert_called_once_with(self.work / "edición 東京/vrs-qt", "Windows", "windows", "x86_64", windows_arm=False)
            self.assertEqual(result["inventory"]["target"], candidate.MSVC)
            self.assertEqual(result["index"], digest(self.work / "first/packages.json"))
            revision.side_effect = ["a" * 40, "b" * 40]
            with self.assertRaisesRegex(ValueError, "difieren"):
                ci_packages.verify_pair(self.qt, self.egui, self.base / "drift", "Windows", "x86_64")
            smoke.assert_called_once()

    def test_ci_diagnostics_include_location_without_file_paths(self):
        try:
            ci_packages.verify_pair(self.qt, self.base / "private.exe", self.work, "Windows", "x86_64")
        except FileNotFoundError as error:
            message = ci_packages.diagnostic(error)
        else:
            self.fail("Se aceptó un ejecutable de recuperación ausente")
        self.assertIn("FileNotFoundError", message)
        self.assertIn("ci_packages.py:", message)
        self.assertIn("(verify_pair)", message)
        self.assertNotIn("private.exe", message)
        self.assertNotIn(str(self.base), message)

    def test_ci_only_accepts_the_native_msvc_target_for_windows(self):
        with self.assertRaises(ValueError):
            ci_packages.native_target("Windows", "arm64")

    def test_guided_session_publishes_only_after_verifying_the_pair(self):
        self.build(self.packages)
        for altered in (False, True):
            dest = self.base / ("changed" if altered else "clean")

            def simulate(qt, output, system, backend, case, *, desktop, conflict=False):
                self.assertTrue(conflict)
                self.assertEqual((system, backend), ("Windows", "windows"))
                self.assertEqual(list(case), ["ime", "recovery"])
                self.assertEqual(case["recovery"], recovery_case())
                keys = instructions(system, case["ime"][1][0][1])
                self.assertEqual((keys[0], keys[-3]), ("Ctrl+Inicio", "Supr"))
                self.assertEqual(output, dest / "session")
                self.assertEqual(desktop.read_bytes(), PE)
                if altered:
                    (qt / "manifest.json").write_bytes(b"changed")
                return {"mode": "guided", "recovery": []}

            argv = ["packaged_recovery.py", str(self.index), str(dest), "--ime", "--conflict"]
            with (patch("sys.argv", argv), patch("builtins.print"),
                  patch.object(session.platform, "system", return_value="Windows"),
                  patch.object(session, "guided", side_effect=simulate)):
                result = dest / "report.json"
                if altered:
                    with self.assertRaisesRegex(ValueError, "Manifiesto"):
                        session.main()
                    self.assertFalse(result.exists())
                else:
                    session.main()
                    report = json.loads(result.read_bytes())
                    self.assertEqual(report["index"], digest(self.index))
                    self.assertEqual(report["revision"], "a" * 40)
                    self.assertNotIn("rollback", report)

    def test_combined_session_uses_previous_egui_with_current_qt(self):
        self.build(self.packages)
        older = self.base / "previous"
        self.egui.write_bytes(PE + b"prior")
        self.build(older, revision="b")
        previous = older / "packages.json"
        argv = ["packaged_recovery.py", str(self.index), str(self.work),
                "--fallback", str(previous), "--with-editing"]
        with (patch("sys.argv", argv), patch("builtins.print"),
              patch.object(session.platform, "system", return_value="Windows"),
              patch.object(session, "guided", return_value={"words": [], "recovery": []}) as run):
            session.main()
        run.assert_called_once()
        qt, output, system, backend, cases = run.call_args.args
        self.assertEqual((output, system, backend), (self.work / "session", "Windows", "windows"))
        self.assertEqual(candidate.executable(qt).read_bytes(), PE)
        self.assertEqual(run.call_args.kwargs["desktop"].read_bytes(), PE + b"prior")
        self.assertEqual(list(cases.items()), [("words", word_case()), ("recovery", recovery_case())])
        report = json.loads((self.work / "report.json").read_bytes())
        self.assertEqual(report["rollback"]["previous_index_sha256"], digest(previous))
        self.assertEqual(set(report), {"words", "recovery", "rollback", "index", "revision"})

    def test_recovery_uses_current_qt_and_previous_desktop(self):
        self.build(self.packages)
        older = self.base / "previous"
        self.egui.write_bytes(PE + b"prior")
        (self.bin / "vrs-qt.exe").write_bytes(PE + b"old")
        self.build(older, revision="b")
        previous = older / "packages.json"
        with session.editors(self.index, previous, self.work, candidate.MSVC) as (qt, desktop, info):
            self.assertEqual(candidate.executable(qt).read_bytes(), PE)
            self.assertEqual(desktop.read_bytes(), PE + b"prior")
            self.assertEqual(info["index"], digest(self.index))
            self.assertEqual(info["rollback"]["previous_index_sha256"], digest(previous))
        with self.assertRaisesRegex(ValueError, "otra revisión"):
            with session.editors(self.index, self.index, self.base / "same", candidate.MSVC):
                self.fail("Se aceptó el mismo paquete como versión anterior")

    def test_recovery_verifies_both_installations_on_exit(self):
        self.build(self.packages)
        prior = self.base / "previous"
        self.egui.write_bytes(PE + b"prior")
        self.build(prior, revision="b")
        for change in ("qt", "egui", "index"):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "contenido|índice"):
                with session.editors(
                    self.index, prior / "packages.json", self.work / change, candidate.MSVC
                ) as (qt, desktop, _):
                    target = {"qt": qt / "bin/Qt6Gui.dll", "egui": desktop, "index": self.index}
                    target[change].write_bytes(b"modified")

    def test_restore_only_msvc_desktop(self):
        self.build(self.packages)
        (self.packages / f"vrs-qt-{candidate.MSVC}.zip").unlink()
        with self.assertRaises(ValueError):
            restore(self.index, digest(self.index), candidate.MINGW, self.work)
        binary = restore(self.index, digest(self.index), candidate.MSVC, self.work)
        self.assertEqual(binary.read_bytes(), PE)
        self.assertFalse((self.work / "vrs-qt").exists())

    def test_reproducible_with_different_timestamps_and_paths(self):
        self.build(self.packages)
        os.utime(self.egui, (1000, 1000))
        os.utime(self.bin / "Qt6Gui.dll", (1000, 1000))
        second = self.base / "otro"
        self.build(second)
        self.assertEqual(candidate.contents(self.packages), candidate.contents(second))
        candidate.unpack(self.index, self.work, candidate.MSVC)
        self.assertEqual((self.work / "vrs-desktop/bin/vrs-desktop.exe").read_bytes(), PE)
        for name in pair.LICENSES:
            self.assertEqual((self.work / "vrs-qt/notices" / name).read_bytes(), b"fixture")
        with self.assertRaises(FileExistsError):
            candidate.unpack(self.index, self.work, candidate.MSVC)
        with self.assertRaises(FileExistsError):
            self.build(self.packages)

    def test_reject_changed_zip_before_writing_any_files(self):
        self.build(self.packages)
        path = self.packages / f"vrs-qt-{candidate.MSVC}.zip"
        with path.open("r+b") as file:
            file.write(b"changed")
        with self.assertRaisesRegex(ValueError, "ZIP incorrecto"):
            candidate.unpack(self.index, self.work, candidate.MSVC)
        self.assertFalse(self.work.exists())

    def test_recheck_extracted_pair(self):
        self.build(self.packages)
        candidate.unpack(self.index, self.work, candidate.MSVC)
        for rel in ("vrs-qt/manifest.json", "vrs-desktop/bin/vrs-desktop.exe",
                    "vrs-qt/bin/platforms/qwindows.dll", "vrs-qt/notices/dependencies.json"):
            with self.subTest(path=rel):
                path = self.work / rel
                original = path.read_bytes()
                path.write_bytes(b"{}")
                with self.assertRaises(ValueError):
                    candidate.verify(self.index, self.work, candidate.MSVC)
                path.write_bytes(original)
        (self.work / "vrs-qt/bin/extra.dll").touch()
        with self.assertRaisesRegex(ValueError, "contenido"):
            candidate.verify(self.index, self.work, candidate.MSVC)

    def test_manifest_must_correspond_to_the_index(self):
        self.build(self.packages)
        data = json.loads(self.index.read_bytes())
        data["lock"] = "f" * 64
        candidate.write_json(self.index, data)
        with self.assertRaisesRegex(ValueError, "Identidad"):
            candidate.unpack(self.index, self.work, candidate.MSVC)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_do_not_mix_mingw_with_msvc(self):
        with self.assertRaises(FileNotFoundError):
            self.build(self.packages, candidate.MINGW)
        for name in ("libgcc_s_seh-1.dll", "libstdc++-6.dll", "libwinpthread-1.dll"):
            (self.bin / name).write_bytes(PE)
        with self.assertRaisesRegex(ValueError, "Instalación inesperada"):
            self.build(self.packages)
        self.build(self.packages, candidate.MINGW)
        with self.assertRaisesRegex(ValueError, "Destino"):
            candidate.unpack(self.index, self.work, candidate.MSVC)
        candidate.unpack(self.index, self.work, candidate.MINGW)
        self.assertEqual(digest(self.work / "vrs-qt/bin/libstdc++-6.dll"), digest(self.egui))

    def test_no_partial_archives_when_notices_are_missing(self):
        def missing(product, *args):
            if product == "vrs-desktop":
                return [dict(name="absent", version="1", files=[])]
            return inventory(product, *args)

        with self.assertRaisesRegex(ValueError, "absent"):
            self.build(self.packages, notices=missing)
        self.assertEqual(list(self.packages.iterdir()), [])

    def test_windows_paths_and_duplicate_names(self):
        seen = set()
        candidate.check_name("vrs-qt/bin/Qt6Gui.dll", "vrs-qt", seen)
        candidate.check_name("vrs-qt/bin/com10.txt", "vrs-qt", seen)
        candidate.check_name("vrs-qt/bin/東京.txt", "vrs-qt", seen)
        for name in ("bin/qt6gui.dll", "../escape", "a//b", "C:/data", "CON.txt",
                     "nul.txt", "COM1 .txt", "bin/lpt9", "LPT².txt", "conout$", "a/aux/b",
                     "folder./item", "a\\b", "bin/Qt6Core.dll:stream", "bin/*"):
            with self.subTest(path=name), self.assertRaises(ValueError):
                candidate.check_name("vrs-qt/" + name, "vrs-qt", seen)
        with self.assertRaises(ValueError):
            candidate.check_name("vrs-desktop/bin/vrs-desktop.exe", "vrs-qt", seen)

    def test_wine_evidence_matches_the_packaged_binaries_and_saved_bytes(self):
        root = candidate.ROOT / "parity/phase76g"
        for index, result in [("windows-zip/packages.json", "windows-zip/wine.json"),
                              ("rollback/windows.json", "rollback/wine.json")]:
            with self.subTest(index=index):
                self.check_wine(root / index, root / result)

    def test_older_windows_package_preserves_bytes_under_wine(self):
        root = candidate.ROOT / "parity/phase76g"
        self.check_wine(root / "rollback/windows.json", root / "rollback/wine-previous.json",
                        root / "windows-zip/packages.json")

    def test_word_and_recovery_saves_match_linux_under_wine(self):
        root = candidate.ROOT / "parity/phase76g"
        evidence = root / "paired-keys/wine.json"
        self.check_wine(root / "rollback/windows.json", evidence, root / "windows-zip/packages.json")
        wine = json.loads(evidence.read_bytes())
        linux = json.loads((root / "paired-keys/guided.json").read_bytes())
        for profile in ("xcb", "wayland"):
            for name, runs in [("words", [wine["words"]]), ("recovery", wine["recovery"])]:
                for run in runs:
                    for row, reference in zip(run, linux[profile][name], strict=True):
                        for key in ("before", "after", "bytes", "exit_code", "product"):
                            self.assertEqual(row[key], reference[key])

    def check_wine(self, index, result, fallback=None):
        def index_digest(path):
            # Git puede convertir los saltos de línea del JSON guardado en Linux.
            return hashlib.sha256(path.read_text("utf8").encode()).hexdigest()

        data = pair.read_index(index, candidate.MINGW)
        report = json.loads(result.read_bytes())
        self.assertEqual(report["index"], index_digest(index))
        binaries = {k: row["binary"] for k, row in data["packages"].items()}
        if fallback is None:
            self.assertNotIn("rollback", report)
        else:
            old = pair.read_index(fallback, candidate.MINGW)
            info = report["rollback"]
            self.assertEqual(info["previous_index_sha256"], index_digest(fallback))
            self.assertEqual(info["revisions"], {"vrs-qt": data["inventory_revision"],
                                                "vrs-desktop": old["inventory_revision"]})
            self.assertNotEqual(binaries["vrs-desktop"], old["packages"]["vrs-desktop"]["binary"])
            binaries["vrs-desktop"] = old["packages"]["vrs-desktop"]["binary"]
        self.assertEqual(report["binaries"], binaries)
        self.assertEqual(report["runtime"]["abi"], "mingw")
        self.assertEqual(report["installations"], 3)
        self.assertEqual(len(report["recovery"]), 3)
        for run in report["recovery"]:
            previous, steps = recovery_case()
            for row, (product, _, expected) in zip(run, steps, strict=True):
                self.assertEqual(row["product"], product)
                self.assertEqual(row["exit_code"], 0)
                self.assertEqual(row["before"], hashlib.sha256(previous.encode()).hexdigest())
                self.assertEqual(row["after"], hashlib.sha256(expected.encode()).hexdigest())
                previous = expected
