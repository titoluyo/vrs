"""Pruebas del formato para macOS sin SDK de Apple ni ejecución de imágenes."""

import json
import os
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from restore_desktop import restore
import candidate_pair as pair
import ci_packages
from check_install import digest
import macos_candidate as mac
from native_cases import instructions
import packaged_recovery as session


def notices(product, target, metadata, directory):
    directory.mkdir(parents=True)
    rows = [] if product == "vrs-qt" else [dict(name="dispatch", version="0.2.0", files=[])]
    pair.write_json(directory / "dependencies.json", rows)
    return rows


@unittest.skipUnless(os.name == "posix", "Requiere permisos y enlaces POSIX")
class MacPackages(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.qt = self.base / "vrs-qt"
        self.app = self.qt / mac.APP / "Contents"
        self.framework = self.app / "Frameworks/QtCore.framework"
        self.lib = self.framework / "Versions/A/QtCore"
        self.lib.parent.mkdir(parents=True)
        self.lib.write_bytes(b"library")
        self.lib.chmod(0o755)
        (self.framework / "Versions/Current").symlink_to("A")
        (self.framework / "QtCore").symlink_to("Versions/Current/QtCore")
        self.binary = mac.executable(self.qt)
        self.binary.parent.mkdir()
        self.binary.write_bytes(b"fixture")
        self.binary.chmod(0o755)
        self.desktop = self.base / "vrs-desktop"
        self.desktop.write_bytes(b"\xcf\xfa\xed\xfe\x0c\x00\x00\x01")
        self.desktop.chmod(0o755)
        for name in pair.LICENSES:
            (self.base / name).write_bytes(b"license")
        self.out = self.base / "first"
        self.index = self.out / "packages.json"
        self.copy = self.base / "VRS edición 東京"
        self.target = mac.TARGETS["arm64"]

    def build(self, dest, arch="arm64", *, probe=True, revision="a"):
        with patch.object(pair, "run", return_value=revision * 40), \
             patch.object(mac, "metadata_for", return_value={}), \
             patch.object(mac, "document", side_effect=notices), \
             patch.object(mac, "layout"), patch.object(mac, "check"):
            mac.build(self.qt, self.desktop, self.base, dest, arch, probe)

    def test_restore_desktop_for_both_architectures_ignores_qt_and_rejects_probes(self):
        self.build(self.out)
        with self.assertRaisesRegex(ValueError, "tipo de ensayo"):
            restore(self.index, digest(self.index), self.target, self.copy)
        for arch, cpu in [("arm64", 0x0100000C), ("x86_64", 0x01000007)]:
            self.desktop.write_bytes(b"\xcf\xfa\xed\xfe" + cpu.to_bytes(4, "little"))
            target = mac.TARGETS[arch]
            folder = self.base / arch
            self.build(folder, arch, probe=False)
            (folder / f"vrs-qt-{target}.tar.gz").unlink()
            index = folder / "packages.json"
            binary = restore(index, digest(index), target, self.copy / arch)
            self.assertEqual(binary.read_bytes(), self.desktop.read_bytes())
            self.assertTrue(binary.stat().st_mode & 0o100)

    def test_ci_repeats_native_archives_and_rejects_a_different_runtime(self):
        with patch.object(pair, "run", return_value="a" * 40), \
             patch.object(mac, "metadata_for", return_value={}), \
             patch.object(mac, "document", side_effect=notices), \
             patch.object(mac, "layout"), patch.object(mac, "check"), \
             patch.object(ci_packages.smoke_install, "run") as smoke:
            runtime = {"qt": ci_packages.QT, "qt_build": ci_packages.QT}
            smoke.return_value = dict(binary=digest(self.binary), runtime=runtime)
            result = ci_packages.verify_pair(self.qt, self.desktop, self.copy, "Darwin", "arm64")
            rollback = self.copy / "respaldo"
            self.assertFalse((rollback / "vrs-qt").exists())
            self.assertEqual(digest(next((rollback / "vrs-desktop/bin").iterdir())), digest(self.desktop))
            smoke.assert_called_once_with(self.copy / "edición 東京/vrs-qt", "Darwin", "cocoa", "arm64", windows_arm=False)
            self.assertFalse(result["inventory"]["static_probe"])
            self.assertEqual(result["inventory"]["target"], self.target)
            runtime["qt"] = "6.9.0"
            with self.assertRaisesRegex(ValueError, "textos de Qt"):
                ci_packages.verify_pair(self.qt, self.desktop, self.out, "Darwin", "arm64")

    def test_native_recovery_cannot_run_a_static_probe(self):
        self.build(self.out)
        with self.assertRaisesRegex(ValueError, "tipo de ensayo"):
            with session.editors(self.index, None, self.copy, self.target):
                self.fail("Se aceptó la sonda estática")

    def test_combined_session_uses_the_native_package_for_each_mac(self):
        for arch, cpu in [("arm64", 0x0100000C), ("x86_64", 0x01000007)]:
            self.desktop.write_bytes(b"\xcf\xfa\xed\xfe" + cpu.to_bytes(4, "little"))
            packages = self.base / f"packages-{arch}"
            self.build(packages, arch=arch, probe=False)
            index = packages / "packages.json"
            dest = self.base / f"output-{arch}"
            argv = ["packaged_recovery.py", str(index), str(dest), "--with-editing", "--ime", "--conflict"]
            with (self.subTest(arch=arch), patch("sys.argv", argv), patch("builtins.print"),
                  patch.object(session.platform, "system", return_value="Darwin"),
                  patch.object(session.platform, "machine", return_value=arch),
                  patch.object(session, "guided", return_value={"words": [], "recovery": []}) as run):
                session.main()
                run.assert_called_once()
                qt, _, system, backend, cases = run.call_args.args
                self.assertTrue(run.call_args.kwargs["conflict"])
                self.assertEqual((system, backend), ("Darwin", "cocoa"))
                self.assertEqual(list(cases), ["words", "ime", "recovery"])
                keys = instructions(system, cases["ime"][1][0][1])
                self.assertEqual((keys[0], keys[-3]), ("Cmd+Arriba", "Fn+Retroceso"))
                self.assertEqual(mac.executable(qt).read_bytes(), self.binary.read_bytes())
                report = json.loads((dest / "report.json").read_bytes())
                self.assertEqual(report["index"], digest(index))
                self.assertEqual(report["revision"], "a" * 40)

    def test_recovery_keeps_the_qt_bundle_and_selects_the_old_desktop(self):
        self.build(self.out, probe=False)
        prior = self.base / "previous"
        self.desktop.write_bytes(self.desktop.read_bytes() + b"prior")
        self.binary.write_bytes(b"unused")
        self.build(prior, probe=False, revision="b")
        with session.editors(self.index, prior / "packages.json", self.copy, self.target) as (qt, app, info):
            self.assertEqual(mac.executable(qt).read_bytes(), b"fixture")
            self.assertEqual(app.read_bytes(), self.desktop.read_bytes())
            self.assertEqual(info["rollback"]["revisions"]["vrs-desktop"], "b" * 40)

    def test_rebuild_and_relocate_framework_and_decomposed_names(self):
        resource = self.app / "cafe\u0301.txt"
        resource.write_bytes(b"contents")
        (self.app / "alias").symlink_to(resource.name)
        (self.app / "Resources").mkdir()
        self.build(self.out)
        os.utime(self.lib, (1, 1))
        second = self.base / "second"
        self.build(second)
        for path in self.out.iterdir():
            self.assertEqual(digest(path), digest(second / path.name))
        data = pair.read_index(self.index, self.target)
        self.assertEqual(data["packages"]["vrs-desktop"]["review"], ["dispatch-0.2.0"])
        mac.unpack(self.index, self.copy, self.target, True)
        root = self.copy / "vrs-qt"
        app = root / mac.APP / "Contents"
        self.assertTrue((app / "Resources").is_dir())
        self.assertEqual((app / "alias").read_bytes(), b"contents")
        self.assertIn("vrs-qt.app/Contents/café.txt", mac.contents(root))
        lib = app / "Frameworks/QtCore.framework/QtCore"
        self.assertTrue(lib.is_symlink())
        self.assertEqual(lib.read_bytes(), b"library")
        self.assertTrue(lib.stat().st_mode & 0o100)
        self.assertTrue(mac.executable(self.copy / "vrs-desktop").stat().st_mode & 0o100)
        self.assertFalse((app / "notices").exists())

    def test_architecture_and_probe_cannot_be_switched(self):
        with self.assertRaisesRegex(ValueError, "arquitectura"):
            self.build(self.out, "x86_64")
        self.build(self.out)
        with self.assertRaisesRegex(ValueError, "Destino"):
            mac.unpack(self.index, self.copy, mac.TARGETS["x86_64"], True)
        with self.assertRaisesRegex(ValueError, "ensayo"):
            mac.unpack(self.index, self.copy, self.target, False)
        self.assertEqual(list(self.copy.iterdir()), [])

    def test_detect_permission_change_and_retargeted_link_to_identical_bytes(self):
        self.build(self.out)
        mac.unpack(self.index, self.copy, self.target, True)
        data = pair.read_index(self.index, self.target)
        root = self.copy / "vrs-qt"
        binary = mac.executable(root)
        binary.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "contenido"):
            mac.verify_contents(data, self.copy, True)
        binary.chmod(0o755)
        link = root / mac.APP / "Contents/Frameworks/QtCore.framework/QtCore"
        link.unlink()
        link.symlink_to("Versions/A/QtCore")
        self.assertEqual(digest(link), digest(self.lib))
        with self.assertRaisesRegex(ValueError, "contenido"):
            mac.verify_contents(data, self.copy, True)

    def test_absolute_external_and_broken_links(self):
        for dest in (self.lib, "../../../vrs-desktop", "missing"):
            link = self.app / "alias"
            link.symlink_to(dest)
            with self.subTest(dest=dest), self.assertRaises((ValueError, FileNotFoundError)):
                mac.contents(self.qt)
            link.unlink()

    def test_reject_wrong_product_parent_reference_and_duplicate_entries(self):
        path = self.base / "invalid.tar.gz"
        for names in (["vrs-desktop/a"], ["vrs-qt/../a"], ["vrs-qt/Café", "vrs-qt/cafe\u0301"]):
            with tarfile.open(path, "w:gz") as tar:
                for name in names:
                    tar.addfile(tarfile.TarInfo(name))
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "Entrada"):
                mac.extract(path, self.copy, "vrs-qt")
            self.assertFalse(self.copy.exists())


class ProbeEvidence(unittest.TestCase):
    def test_two_architectures_one_universal_probe_and_separate_recovery_images(self):
        base = pair.ROOT / "parity/phase76g"
        notices = json.loads((base / "notices/summary.json").read_bytes())
        binaries = {product: set() for product in pair.PRODUCTS}
        for arch, target in mac.TARGETS.items():
            data = pair.read_index(base / f"macos/{arch}.json", target)
            self.assertIs(data["static_probe"], True)
            self.assertEqual(data["lock"], notices["lock"])
            for product, entry in data["packages"].items():
                binaries[product].add(entry["binary"])
                expected = notices["targets"][target][product]
                self.assertEqual(entry["review"], expected["review"])
                self.assertEqual(entry["rust_packages"], expected["packages"])
        self.assertEqual(len(binaries["vrs-qt"]), 1)
        self.assertEqual(len(binaries["vrs-desktop"]), 2)
