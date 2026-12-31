"""Ensayo del inventario sin requerir Arch, zstd ni acceso a la red."""

import gzip
import hashlib
import io
from pathlib import Path
import tempfile
import tarfile
import unittest
from unittest.mock import patch

from compare_arch import BINARY, REQUIRED, arch_binary, compare, inventory


def payload(directory, *, executable=b"vrs", mode=0o755, packager=b"test",
            repeat=False, corrupt=False, omitted=None):
    info = b"builddir = " + directory + b"\nstartdir = " + directory + b"\npackager = " + packager
    checksum = hashlib.sha256(info).hexdigest()
    record = f"./.BUILDINFO time=12 size={len(info)} sha256digest={checksum}\n"
    contents = {BINARY: executable, ".BUILDINFO": info + (b"x" if corrupt else b""),
                ".MTREE": gzip.compress(record.encode(), mtime=0)}
    stream = io.BytesIO()
    with tarfile.open(mode="w", fileobj=stream) as archive:
        for name in sorted(REQUIRED - {omitted}) + ([BINARY] if repeat else []):
            item = tarfile.TarInfo(name)
            data = contents.get(name, b"sample")
            item.size = len(data)
            item.mode = mode if name == BINARY else 0o644
            archive.addfile(item, io.BytesIO(data))
    stream.seek(0)
    return stream


def package(directory, **options):
    with tarfile.open(mode="r:", fileobj=payload(directory, **options)) as archive:
        return inventory(archive)


class ArchComparisonTests(unittest.TestCase):
    def test_guided_trial_only_extracts_the_checked_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "vrs local.pkg.tar.zst"
            archive.write_bytes(b"compressed")
            checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
            (root / (archive.name + ".sha256")).write_text(f"{checksum}  {archive.name}\n")
            for mode in [0o644, 0o755]:
                with tarfile.open(mode="r:", fileobj=payload(b"/one", mode=mode)) as source, \
                        patch("compare_arch.open_package", return_value=source):
                    if mode == 0o644:
                        with self.assertRaisesRegex(ValueError, "ejecución"):
                            arch_binary(archive, root)
                        self.assertFalse((root / "usr").exists())
                    else:
                        self.assertEqual(arch_binary(archive, root), checksum)
            self.assertEqual((root / BINARY).read_bytes(), b"vrs")
            self.assertFalse((root / "usr/share").exists())

    def test_origins_are_reported_separately(self):
        first = package(b"/one")
        self.assertEqual(compare(first, first)["metadata_changed"], [])
        result = compare(first, package(b"/another"))
        self.assertEqual(result["metadata_changed"], [".BUILDINFO", ".MTREE"])
        self.assertEqual(result["installed_files"], 3)
        self.assertEqual(result["binary"], hashlib.sha256(b"vrs").hexdigest())

    def test_changed_mode_contents_and_packager_are_detected(self):
        for change in (dict(mode=0o644), dict(executable=b"other"), dict(packager=b"other")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Diferencias"):
                compare(package(b"/one"), package(b"/two", **change))

    def test_incomplete_duplicate_or_inconsistent_package_is_rejected(self):
        for change in (dict(omitted=BINARY), dict(repeat=True), dict(corrupt=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                package(b"/one", **change)
