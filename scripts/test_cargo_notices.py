"""Pruebas del inventario de Rust con paquetes sintéticos, sin red ni SDK."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cargo_notices as notices


class NoticeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.source = self.base / "download"
        self.source.mkdir()
        self.package = dict(
            name="fixture", version="1.0.0", source="registry",
            license="MIT", repository="fixture",
            manifest_path=str(self.source / "Cargo.toml"),
        )

    def test_placeholder_and_rust_code_are_not_license_text(self):
        for name, text in [
            ("LICENSE", "../LICENSE"),
            ("LICENSE-MIT", "..\\LICENSE-MIT"),
            ("COPYING", ""),
            ("copying.rs", "pub trait NSCopying {}"),
        ]:
            (self.source / name).write_text(text, "utf8")
        rows = notices.notices([self.package], self.base / "out")
        self.assertEqual(rows[0]["files"], [])
        self.assertEqual(notices.pending(rows), ["fixture-1.0.0"])

    def test_apple_references_are_preserved_for_review(self):
        self.package["repository"] = "https://github.com/madsmtm/objc2"
        (self.source / "LICENSE.md").write_text("Referencias", "utf8")
        rows = notices.notices([self.package], self.base / "docs")
        self.assertEqual(rows[0]["files"], ["LICENSE.md"])
        self.assertEqual(notices.pending(rows), ["fixture-1.0.0"])

    def prepare_legacy(self):
        revision = "b" * 40
        recovery = self.base / "packaging/recovery"
        notice = recovery / revision / "LICENSE"
        notice.parent.mkdir(parents=True)
        notice.write_bytes(b"Original\r\n")
        self.base.joinpath("Cargo.lock").write_text(
            '[[package]]\nname = "fixture"\nversion = "1.0.0"\nsource = "registry"\n'
            'checksum = "pinned"\n', "utf8"
        )
        record = dict(
            repository="fixture", source="registry", checksum="pinned", revision=revision,
            notices={"LICENSE": notices.digest(notice)},
        )
        (recovery / "legacy.json").write_text(json.dumps({"fixture-1.0.0": record}), "utf8")
        return notice

    def test_legacy_requires_exact_locked_source_without_vcs_metadata(self):
        original = self.prepare_legacy()
        dest = self.base / "out"
        with patch.object(notices, "ROOT", self.base):
            for change in (dict(repository="other"), dict(source="other"), dict(version="2.0.0")):
                row, = notices.notices([dict(self.package, **change)], dest)
                self.assertFalse(row["files"])
            row, = notices.notices([self.package], dest)
            self.assertEqual(row["upstream"], "b" * 40)
            self.assertEqual((dest / "fixture-1.0.0/LICENSE").read_bytes(), original.read_bytes())
            lock = self.base / "Cargo.lock"
            saved = lock.read_text("utf8")
            for text in (saved.replace("pinned", "changed"), saved + saved):
                lock.write_text(text, "utf8")
                row, = notices.notices([self.package], self.base / "changed")
                self.assertFalse(row["files"])
            lock.write_text(saved, "utf8")
            (self.source / ".cargo_vcs_info.json").write_text(
                json.dumps({"git": {"sha1": "c" * 40}}), "utf8"
            )
            row, = notices.notices([self.package], self.base / "new")
            self.assertFalse(row["files"])

    def test_legacy_rejects_missing_or_modified_notices(self):
        original = self.prepare_legacy()
        with patch.object(notices, "ROOT", self.base):
            original.write_bytes(b"Original\n")
            with self.assertRaisesRegex(ValueError, "Avisos"):
                notices.notices([self.package], self.base / "changed")
            original.unlink()
            with self.assertRaisesRegex(ValueError, "Avisos"):
                notices.notices([self.package], self.base / "absent")

    def test_recovered_notices_match_the_project_lock(self):
        registry = notices.ROOT / "packaging/recovery/legacy.json"
        for tag, entry in json.loads(registry.read_text("utf8")).items():
            name, version = tag.rsplit("-", 1)
            package = dict(self.package, name=name, version=version,
                           source=entry["source"], repository=entry["repository"])
            row, = notices.notices([package], self.base / "verified")
            self.assertEqual(row["upstream"], entry["revision"])
            self.assertEqual(row["files"], sorted(entry["notices"]))

    @patch("cargo_notices.run")
    def test_target_applies_to_both_commands_and_versions_remain_distinct(self, run):
        meta = {"packages": [self.package, dict(self.package, version="2.0.0")]}
        run.side_effect = [json.dumps(meta), "fixture v2.0.0\nfixture v1.0.0 (*)"]
        target = "aarch64-apple-darwin"
        packages = notices.inventory("vrs-desktop", notices.metadata_for(target), target)
        self.assertEqual([x["version"] for x in packages], ["1.0.0", "2.0.0"])
        for invocation, flag in zip(run.call_args_list, ["--filter-platform", "--target"], strict=True):
            args = invocation.args
            self.assertEqual(args[args.index(flag) + 1], target)
            self.assertIn("--offline", args)
            self.assertIn("--locked", args)

    @patch("cargo_notices.run", return_value="fixture v1.0.0")
    def test_missing_and_ambiguous_sources_are_rejected(self, run):
        duplicate = dict(self.package, source="different")
        for packages in ([], [self.package, duplicate]):
            with self.assertRaises(ValueError):
                notices.inventory("vrs-desktop", {"packages": packages}, "x86_64-pc-windows-msvc")

    @patch("cargo_notices.metadata_for", return_value={})
    def test_hash_covers_license_bytes_and_outputs_use_new_directories(self, metadata):
        target = "x86_64-pc-windows-msvc"
        with patch.object(notices, "inventory", return_value=[self.package]):
            path = self.source / "LICENSE"
            path.write_text("Original", "utf8")
            first = notices.audit(target, self.base / "a")
            with self.assertRaises(FileExistsError):
                notices.audit(target, self.base / "a")
            self.assertEqual(first, notices.audit(target, self.base / "b"))
            path.write_text("Modificado", "utf8")
            second = notices.audit(target, self.base / "c")
            for product, record in first.items():
                self.assertEqual(record["review"], [])
                self.assertNotEqual(record["hashes"], second[product]["hashes"])

    def test_upstream_license_only_for_matching_revision(self):
        rev = "a" * 40
        tree = self.base / "source"
        tree.mkdir()
        manifest = tree / "Cargo.toml"
        data = dict(
            name="fixture",
            version="1",
            license="MIT",
            repository="fixture",
            manifest_path=str(manifest),
        )
        path = self.base / "packaging/recovery" / rev
        path.mkdir(parents=True)
        (path / "LICENSE").write_text("license", "utf8")
        with patch.object(notices, "ROOT", self.base):
            for key in ["../untrusted", "b" * 40, rev]:
                (tree / ".cargo_vcs_info.json").write_text(
                    json.dumps({"git": {"sha1": key}})
                )
                row = notices.notices([data], self.base / "docs")[0]
                self.assertEqual(row["files"], ["LICENSE"] if key == rev else [])
