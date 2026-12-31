"""Propiedades del ensayo sin conexión. No requiere el SDK de Qt."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import tempfile
import unittest
from unittest.mock import patch

from build_paths import remap
from cargo_notices import PRODUCTS, write_json
from check_install import digest
from native_recovery import recovery_case
import linux_rebuild as rebuild


def index_digest(path):
    # Las huellas del contenedor corresponden a los JSON con LF antes de pasar por Git.
    return sha256(path.read_text("utf8").encode()).hexdigest()


class LinuxRebuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()

    def test_fresh_output_and_source_paths(self):
        work = self.base / "work"
        cargo = self.base / "Cargo 東京"
        rust = self.base / "toolchain"
        with patch.dict(os.environ, dict(CARGO_HOME=str(cargo), CARGO_TARGET_DIR="old",
                                         RUSTC_WRAPPER="wrapper", CARGO_INCREMENTAL="1")):
            env, mappings = rebuild.build_env(work, rust, "1234")
            self.assertEqual(os.environ["CARGO_TARGET_DIR"], "old")
        self.assertNotIn("RUSTC_WRAPPER", env)
        self.assertEqual(env["SOURCE_DATE_EPOCH"], "1234")
        self.assertEqual(env["CARGO_NET_OFFLINE"], "true")
        self.assertEqual(env["CARGO_INCREMENTAL"], "0")
        self.assertEqual(Path(env["CARGO_TARGET_DIR"]), work / "build/cargo")
        for path in (work, cargo, rust):
            pair = f"{path}={mappings[path]}"
            self.assertIn("--remap-path-prefix=" + pair, env["CARGO_ENCODED_RUSTFLAGS"].split("\x1f"))
            self.assertIn("-ffile-prefix-map=" + pair, shlex.split(env["CXXFLAGS"]))

    def test_distribution_flags_survive_path_mapping(self):
        work = self.base / "Trabajo 東京"
        cargo = self.base / "registro"
        cargo.mkdir()
        link = cargo / ".." / "registro"
        env = dict(CARGO_HOME=str(link), RUSTFLAGS="-C force-frame-pointers=yes",
                   CFLAGS="-O2 -pipe", CXXFLAGS="-D_FORTIFY_SOURCE=3 -fstack-protector-strong")
        paths = remap(env, work, self.base / "rust")
        self.assertEqual(paths[link], paths[cargo])
        rust = env["CARGO_ENCODED_RUSTFLAGS"].split("\x1f")
        self.assertEqual(rust[:2], ["-C", "force-frame-pointers=yes"])
        self.assertEqual(shlex.split(env["CFLAGS"])[:2], ["-O2", "-pipe"])
        cxx = shlex.split(env["CXXFLAGS"])
        self.assertEqual(cxx[:2], ["-D_FORTIFY_SOURCE=3", "-fstack-protector-strong"])
        for path, alias in paths.items():
            self.assertIn(f"-ffile-prefix-map={path}={alias}", cxx)
            self.assertIn(f"--remap-path-prefix={path}={alias}", rust)

    def test_system_rust_shares_prefix_with_xdg_lookup_paths(self):
        binary = self.base / "vrs-qt"
        for prefix in (Path("/usr"), Path("/usr/local")):
            paths = remap({}, self.base, prefix)
            self.assertNotIn(prefix, paths)
            self.assertIn(prefix / "lib/rustlib", paths)
            binary.write_bytes(b"/usr/local/share/:/usr/share/")
            rebuild.check_paths(binary, paths)
            binary.write_bytes(os.fsencode(prefix / "lib/rustlib") + b"/src/rust/library/core")
            with self.assertRaisesRegex(ValueError, "ruta de compilación"):
                rebuild.check_paths(binary, paths)

    def test_encoded_cargo_flags_have_priority(self):
        env = dict(CARGO_ENCODED_RUSTFLAGS="-C\x1flink-arg=/a b", RUSTFLAGS="-C opt-level=0")
        remap(env, self.base, self.base / "rust")
        flags = env["CARGO_ENCODED_RUSTFLAGS"].split("\x1f")
        self.assertEqual(flags[:2], ["-C", "link-arg=/a b"])
        self.assertNotIn("opt-level=0", flags)

    def test_build_directory_leak_in_binary(self):
        exe = self.base / "vrs-qt"
        exe.write_bytes(b"\x00/src/vrs/crates/core\x00")
        rebuild.check_paths(exe, [self.base])
        exe.write_bytes(b"\x00" + os.fsencode(self.base) + b"/source/file.rs\x00")
        with self.assertRaisesRegex(ValueError, "ruta de compilación"):
            rebuild.check_paths(exe, [self.base])

    def test_both_complete_packages_and_index_must_match(self):
        first, second = self.base / "one", self.base / "two"
        for root in (first, second):
            root.mkdir()
        with self.assertRaisesRegex(ValueError, "dos paquetes"):
            rebuild.compare(first, second)
        for root in (first, second):
            index = {}
            for product in PRODUCTS:
                archive = root / (product + ".tar.gz")
                archive.write_bytes(b"data")
                index[product] = {"archive": digest(archive)}
            write_json(root / "packages.json", index)
        self.assertEqual(set(rebuild.compare(first, second)), set(PRODUCTS))
        name = "vrs-qt.tar.gz"
        (second / name).write_bytes(b"edit")
        with self.assertRaisesRegex(ValueError, "distintos"):
            rebuild.compare(first, second)
        (first / name).write_bytes(b"edit")
        with self.assertRaisesRegex(ValueError, "índice"):
            rebuild.compare(first, second)

    def test_rebuilt_binaries_reopen_same_bytes_on_clean_runtime(self):
        self.verify_recovery(rebuild.ROOT / "parity/phase76g/rebuild")

    def test_arch_extraction_and_guided_recovery_use_the_same_executables(self):
        root = rebuild.ROOT / "parity/phase76g/arch"
        packages, runtime = self.verify_recovery(root)
        report = json.loads((root / "result.json").read_text("utf8"))
        self.assertEqual(report["binary"], packages["vrs-qt"]["binary"])
        guided = json.loads((root / "guided.json").read_text("utf8"))
        for qpa in ("xcb", "wayland"):
            session = guided[qpa]
            self.assertEqual(session["diagnostic"]["qpa"], qpa)
            self.assertEqual(session["diagnostic"]["binary"], report["binary"])
            for name, package in packages.items():
                self.assertEqual(session["binaries"][name], package["binary"])
            for step, recorded in zip(session["recovery"], runtime[qpa]["recovery"], strict=True):
                for field in ("product", "exit_code", "before", "after", "bytes"):
                    self.assertEqual(step[field], recorded[field])

    def test_previous_egui_recovers_files_from_current_qt(self):
        root = rebuild.ROOT / "parity/phase76g/rollback"
        current, control = self.verify_recovery(root)
        prior_index = root.parent / "rebuild/packages.json"
        previous = json.loads(prior_index.read_bytes())
        selected = {"vrs-qt": current["vrs-qt"], "vrs-desktop": previous["vrs-desktop"]}
        runtime = json.loads((root / "previous.json").read_bytes())
        self.assertEqual(runtime["index_sha256"], control["index_sha256"])
        self.assertNotIn("rollback", control)
        info = runtime["rollback"]
        self.assertEqual(info["previous_index_sha256"], index_digest(prior_index))
        self.assertEqual(info["revisions"], {k: v["revision"] for k, v in selected.items()})
        self.assertEqual(len(set(info["revisions"].values())), 2)
        self.assertNotEqual(current["vrs-desktop"]["binary"], selected["vrs-desktop"]["binary"])
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "packages.json"
            write_json(path, selected)
            self.assertEqual(info["selected_index_sha256"], index_digest(path))
        self.check_steps(selected, runtime)

    def verify_recovery(self, root):
        index = root / "packages.json"
        packages = json.loads(index.read_text("utf8"))
        runtime = json.loads((root / "debian.json").read_text("utf8"))
        self.assertEqual(runtime["index_sha256"], index_digest(index))
        self.assertEqual(len({p["revision"] for p in packages.values()}), 1)
        self.check_steps(packages, runtime)
        return packages, runtime

    def check_steps(self, packages, runtime):
        self.assertEqual(runtime["offscreen"]["binary"], packages["vrs-qt"]["binary"])
        for qpa in ("xcb", "wayland"):
            session = runtime[qpa]
            self.assertEqual(session["relocation"]["binary"], packages["vrs-qt"]["binary"])
            self.assertEqual(session["relocation"]["qpa"], qpa)
            initial, steps = recovery_case()
            previous = sha256(initial.encode()).hexdigest()
            for (name, _, text), step in zip(steps, session["recovery"], strict=True):
                self.assertEqual(step["product"], name)
                self.assertEqual(step["binary"], packages[name]["binary"])
                self.assertEqual(step["exit_code"], 0)
                self.assertEqual(step["before"], previous)
                previous = sha256(text.encode()).hexdigest()
                self.assertEqual(step["after"], previous)
                self.assertEqual(step["bytes"], len(text.encode()))
