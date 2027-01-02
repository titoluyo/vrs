"""Comprobaciones sin SDK para la preparación y verificación de paquetes."""

import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

from debian_runtime import standalone
from restore_desktop import restore
import check_install
import linux_candidate as candidate
from check_recovery import close_saved, focus, unpack


class CandidateTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()

    def package(self, name):
        root = self.base / name
        binary = root / "bin" / name
        binary.parent.mkdir(parents=True)
        binary.write_bytes(b"test")
        binary.chmod(0o755)
        manifest = root / "manifest.json"
        candidate.write_json(
            manifest, dict(product=name, files=candidate.contents(root), revision="current",
                           target=candidate.TRIPLE, internal_only=True, lock="same")
        )
        path = self.base / (name + ".tar.gz")
        candidate.archive(root, path)
        return dict(archive=candidate.digest(path), manifest=candidate.digest(manifest),
                    binary=candidate.digest(binary), bytes=path.stat().st_size, revision="current")

    @unittest.skipUnless(os.name == "posix", "Permisos POSIX")
    def test_restore_linux_without_the_qt_archive(self):
        index = self.base / "packages.json"
        candidate.write_json(index, {"vrs-desktop": self.package("vrs-desktop"), "vrs-qt": {}})
        checksum = candidate.digest(index)
        dest = self.base / "copia 東京"
        with self.assertRaisesRegex(ValueError, "índice"):
            restore(index, "0" * 64, candidate.TRIPLE, dest)
        binary = restore(index, checksum, candidate.TRIPLE, dest)
        self.assertEqual(binary.read_bytes(), b"test")
        self.assertEqual(list(dest.iterdir()), [dest / "vrs-desktop"])
        with self.assertRaises(FileExistsError):
            restore(index, checksum, candidate.TRIPLE, dest)
        archive = self.base / "vrs-desktop.tar.gz"
        archive.write_bytes(b"x" * archive.stat().st_size)
        bad = self.base / "bad"
        with self.assertRaisesRegex(ValueError, "huella"):
            restore(index, checksum, candidate.TRIPLE, bad)
        self.assertFalse((bad / "vrs-desktop").exists())

    @unittest.skipUnless(os.name == "posix", "Permisos POSIX")
    def test_standalone_requires_index_and_egui_only_and_rechecks_each_copy(self):
        packages = {name: self.package(name) for name in candidate.PRODUCTS}
        previous = self.base / "previous"
        previous.mkdir()
        index = previous / "packages.json"
        candidate.write_json(index, packages)
        checksum = candidate.digest(index)
        for name in candidate.PRODUCTS:
            archive = self.base / f"{name}.tar.gz"
            archive.rename(previous / archive.name)
        output = self.base / "restored"
        with self.assertRaisesRegex(ValueError, "únicamente"):
            standalone(previous, output, checksum)
        (previous / "vrs-qt.tar.gz").rename(self.base / "vrs-qt.tar.gz")
        with self.assertRaisesRegex(ValueError, "huella"):
            standalone(previous, output, "0" * 64)
        data, root = standalone(previous, output, checksum)
        self.assertEqual(data, packages)
        unpack(self.base, self.base / "xcb", packages, restored=root)
        (root / "bin/vrs-desktop").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "contenido"):
            unpack(self.base, self.base / "wayland", packages, restored=root)

    def test_roundtrip_reproducible_and_distinct_installations(self):
        packages = {name: self.package(name) for name in candidate.PRODUCTS}
        dest = self.base / "clean"
        unpack(self.base, dest, packages)
        for name, record in packages.items():
            other = self.base / (name + ".second")
            candidate.archive(dest / name, other)
            self.assertEqual(candidate.digest(other), record["archive"])
        app = dest / "vrs-qt"
        (app / "bin/vrs-qt").write_bytes(b"altered")
        with self.assertRaises(ValueError):
            candidate.verify(app)
        (self.base / "vrs-qt.tar.gz").write_bytes(b"altered")
        with self.assertRaises(ValueError):
            unpack(self.base, self.base / "next", packages)

    def test_unpack_checks_each_index_entry_even_when_archives_are_unchanged(self):
        packages = {name: self.package(name) for name in candidate.PRODUCTS}
        for key in ("revision", "bytes", "binary", "manifest"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                changed = dict(packages)
                changed["vrs-desktop"] = {**packages["vrs-desktop"], key: "wrong"}
                unpack(self.base, self.base / key, changed)
        with self.assertRaisesRegex(ValueError, "par de candidatos"):
            unpack(self.base, self.base / "partial", {"vrs-qt": packages["vrs-qt"]})

    def test_verify_rejects_wrong_product_or_platform(self):
        self.package("vrs-qt")
        root = self.base / "vrs-qt"
        original = candidate.verify(root)
        for key, value in [("product", "vrs-desktop"), ("target", "other"), ("internal_only", False)]:
            candidate.write_json(root / "manifest.json", {**original, key: value})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "Identidad"):
                candidate.verify(root)

    def test_duplicate_member_rejected_before_writing_it(self):
        packages = {name: self.package(name) for name in candidate.PRODUCTS}
        path = self.base / "vrs-qt.tar.gz"
        with tarfile.open(path, "w:gz") as archive:
            for name in ("vrs-qt/bin/vrs-qt", "vrs-qt/./bin/vrs-qt"):
                archive.addfile(tarfile.TarInfo(name))
        packages["vrs-qt"].update(archive=candidate.digest(path), bytes=path.stat().st_size)
        dest = self.base / "duplicate"
        with self.assertRaisesRegex(ValueError, "vrs-qt"):
            unpack(self.base, dest, packages)
        self.assertFalse((dest / "vrs-qt").exists())

    @patch("check_recovery.sleep")
    @patch("check_recovery.xd")
    def test_focus_skips_destroyed_windows(self, xd, sleep):
        class BadWindow(Exception):
            pass

        class BadDrawable(Exception):
            pass

        xlib = Mock()
        xlib.error.BadWindow = BadWindow
        xlib.error.BadDrawable = BadDrawable
        server = xlib.display.Display.return_value
        gone, transient, editor = Mock(), Mock(), Mock()
        gone.get_attributes.side_effect = BadWindow
        transient.get_geometry.side_effect = BadDrawable
        for window in (transient, editor):
            window.get_attributes.return_value.map_state = xlib.X.IsViewable
        editor.get_geometry.return_value.width = 1280
        root = server.screen.return_value.root
        root.query_tree.return_value.children = [gone, transient, editor]
        child = Mock()
        child.poll.return_value = None
        for wayland in (False, True):
            with self.subTest(wayland=wayland), patch.dict("sys.modules", Xlib=xlib):
                root.get_image.reset_mock()
                server.close.reset_mock()
                xd.reset_mock()
                root.get_image.side_effect = [Mock(data=bytes(40)), Mock(data=bytes(range(32)))]
                if wayland:
                    focus(child, True)
                else:
                    focus(child, False, wait_for_paint=True)
                self.assertEqual(root.get_image.call_count, 2)
                xd.assert_any_call("windowfocus", editor.id)
                server.close.assert_called_once()

    @patch("check_recovery.xd")
    def test_close_requires_normal_exit_and_preserved_bytes(self, xd):
        path = self.base / "sesión 東京.txt"
        expected = "👩🏽‍💻\r\n".encode()
        path.write_bytes(expected)
        child = Mock()
        child.poll.return_value = None
        child.wait.return_value = 0
        self.assertEqual(close_saved(child, path, expected), 0)
        xd.assert_called_once_with("key", "--delay", 80, "ctrl+shift+w")
        child.wait.assert_called_once_with(timeout=15)
        child.wait.return_value = -15
        with self.assertRaises(RuntimeError):
            close_saved(child, path, expected)

        def changed_on_exit(timeout):
            path.write_bytes(b"")
            return 0

        child.wait.side_effect = changed_on_exit
        with self.assertRaises(ValueError):
            close_saved(child, path, expected)

    def test_no_arbitrary_symlinks(self):
        self.package("vrs-qt")
        (self.base / "vrs-qt" / "extra").symlink_to(self.base)
        with self.assertRaises(ValueError):
            candidate.verify(self.base / "vrs-qt")

    def test_cross_package_requires_x64_including_compiler_runtime(self):
        folder = self.base / "bin"
        (folder / "platforms").mkdir(parents=True)
        header = b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0"
        for name in (
            "vrs-qt.exe",
            "Qt6Core.dll",
            "Qt6Gui.dll",
            "Qt6Widgets.dll",
            "platforms/qwindows.dll",
            "libgcc_s_seh-1.dll",
            "libstdc++-6.dll",
        ):
            (folder / name).write_bytes(header + b"\x64\x86")
        (folder / "qt.conf").write_text("[Paths]\nPrefix = .\nPlugins = .\n", "utf8")
        runtime = folder / "libwinpthread-1.dll"
        with self.assertRaises(FileNotFoundError):
            check_install.check_mingw(self.base)
        runtime.write_bytes(header + b"\x4c\x01")
        with self.assertRaises(ValueError):
            check_install.check_mingw(self.base)
        runtime.write_bytes(header + b"\x64\x86")
        self.assertEqual(len(check_install.check_mingw(self.base)), 8)

    def test_windows_widgets_uses_only_the_local_platform_plugin(self):
        root = self.base / "paquete 東京"
        folder = root / "bin"
        plugin = folder / "platforms/qwindows.dll"
        plugin.parent.mkdir(parents=True)
        plugin.touch()
        for name in ("vrs-qt.exe", "Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll"):
            (folder / name).touch()
        config = folder / "qt.conf"
        with self.assertRaises(FileNotFoundError):
            check_install.windows_widgets(root)
        for paths in ("Plugins=.", "Prefix=.", "Prefix=.\nPlugins=../SDK", "Prefix=C:/Qt\nPlugins=."):
            config.write_text("[Paths]\n" + paths, "utf8")
            with self.assertRaisesRegex(ValueError, "qt.conf"):
                check_install.windows_widgets(root)
        source = Path(__file__).resolve().parents[1] / "qt/windows/qt.conf"
        config.write_bytes(source.read_bytes())
        self.assertEqual(check_install.windows_widgets(root)[-1], plugin)
        override = folder / "qt6.conf"
        override.touch()
        with self.assertRaisesRegex(ValueError, "qt6.conf"):
            check_install.windows_widgets(root)
        override.unlink()
        second = root / "SDK/platforms/qwindows.dll"
        second.parent.mkdir(parents=True)
        second.touch()
        with self.assertRaisesRegex(ValueError, "qwindows"):
            check_install.windows_widgets(root)
        plugin.unlink()
        with self.assertRaisesRegex(ValueError, "qwindows"):
            check_install.layout(root, "Windows")

    def test_native_layout_requires_modules_and_plugin(self):
        for system, expected in (("Windows", 5), ("Darwin", 5)):
            prefix = self.base / system
            with self.assertRaises(FileNotFoundError):
                check_install.layout(prefix, system)
            if system == "Windows":
                paths = ["bin/vrs-qt.exe", "plugins/platforms/qwindows.dll"]
                paths += [f"bin/Qt6{m}.dll" for m in ("Core", "Gui", "Widgets")]
            else:
                base = "vrs-qt.app/Contents"
                paths = [
                    f"{base}/MacOS/vrs-qt",
                    f"{base}/Info.plist",
                    f"{base}/PlugIns/platforms/libqcocoa.dylib",
                ]
                paths += [
                    f"{base}/Frameworks/{m}.framework/{m}"
                    for m in ("QtCore", "QtGui", "QtWidgets")
                ]
            for name in paths:
                path = prefix / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            self.assertEqual(len(check_install.layout(prefix, system)), expected)
            if system == "Windows":
                with self.assertRaises(ValueError):
                    check_install.check_windows(prefix / paths[0])
                (prefix / paths[0]).unlink()
                with self.assertRaises(FileNotFoundError):
                    check_install.layout(prefix, system)
