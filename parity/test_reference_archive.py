"""Control de referencias sin descargar las aplicaciones durante las pruebas."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from reference_archive import ARCHIVES, LOCK, inspect_archive, notice, url


class ReferenceArchiveTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "ref.zip"

    def make(self, *prefixes, version=LOCK["version"], commit=LOCK["commit"], extensions=True):
        with ZipFile(self.path, "w") as archive:
            for prefix in prefixes:
                archive.writestr(f"{prefix}/package.json", json.dumps(dict(version=version)))
                archive.writestr(f"{prefix}/product.json", json.dumps(dict(commit=commit)))
                if extensions:
                    for name in ("z", "a"):
                        archive.writestr(f"{prefix}/extensions/{name}/package.json", b"{}")
        return dict(sha256=hashlib.sha256(self.path.read_bytes()).hexdigest())

    def test_each_platform_and_versioned_resources(self):
        for target in ARCHIVES:
            windows = target == "win32-x64-archive"
            prefix = "123abc/resources/app" if windows else "Visual Studio Code.app/Contents/Resources/app"
            with patch.dict(ARCHIVES, {target: self.make(prefix)}):
                result = inspect_archive(self.path, target)
            self.assertEqual(result["resources"], prefix)
            self.assertEqual(result["target"], target)
            self.assertEqual(result["manifests"], dict.fromkeys("az", hashlib.sha256(b"{}").hexdigest()))
            self.assertEqual(list(result["manifests"]), ["a", "z"])
            self.assertIn(f"/{LOCK['version']}/{target}/stable", url(target))
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_official_archives_match_the_linux_manifest_inventory(self):
        root = Path(__file__).parent
        job = json.loads((root / "phase76g/reference-job.json").read_bytes())
        self.assertEqual(job["conclusion"], "success")
        self.assertEqual([a["target"] for a in job["archives"]], sorted(ARCHIVES))
        linux = json.loads((root / "builtin-linux.json").read_bytes())
        for entry in job["archives"]:
            target = entry["target"]
            with self.subTest(target=target):
                self.assertEqual(entry["version"], LOCK["version"])
                self.assertEqual(entry["commit"], LOCK["commit"])
                self.assertEqual(entry["sha256"], ARCHIVES[target]["sha256"])
                self.assertEqual(entry["count"], len(linux))
                self.assertEqual(entry["delta"], {})
                self.assertEqual(entry["manifest_sha256"], hashlib.sha256(json.dumps(linux, sort_keys=True).encode()).hexdigest())

    def test_notice_recovers_changed_added_and_removed_hashes(self):
        baseline = json.loads(Path(__file__).with_name("builtin-linux.json").read_bytes())
        changed, removed = list(baseline)[:2]
        expected = {**baseline, changed: "0" * 64, "extra": "1" * 64}
        del expected[removed]
        report = json.loads(notice(dict(manifests=expected)))
        self.assertEqual(report["delta"], {changed: "0" * 64, "extra": "1" * 64, removed: None})
        restored = {k: v for k, v in (baseline | report["delta"]).items() if v is not None}
        self.assertEqual(report["manifest_sha256"], hashlib.sha256(json.dumps(restored, sort_keys=True).encode()).hexdigest())

    def test_checksum_precedes_zip_parsing(self):
        self.path.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            inspect_archive(self.path, "darwin")

    def test_rejects_wrong_build_missing_manifest_or_multiple_apps(self):
        target = "win32-x64-archive"
        for options in (dict(version="0"), dict(commit="other"), dict(extensions=False)):
            with patch.dict(ARCHIVES, {target: self.make("resources/app", **options)}), self.assertRaises(ValueError):
                inspect_archive(self.path, target)
        for prefixes in (("other",), ("resources/app", "b/resources/app")):
            with patch.dict(ARCHIVES, {target: self.make(*prefixes)}), self.assertRaises(ValueError):
                inspect_archive(self.path, target)
