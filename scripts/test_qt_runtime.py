"""Controles negativos para las pruebas del cargador dinámico."""

from pathlib import Path
import tempfile
import unittest

from qt_runtime import check_paths, replacement


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve() / "Qt local"
        self.modules = {
            self.root / "lib" / f"libQt6{m}.so.6" for m in ("Core", "Gui", "Widgets")
        }
        self.xcb = self.root / "plugins/platforms/libqxcb.so"
        self.files = self.modules | {self.xcb}
        for file in self.files:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()

    def test_require_own_modules_and_platform(self):
        self.assertEqual(replacement(self.root, False), self.root)
        with self.assertRaises(ValueError):
            replacement(self.root, True)
        for name in ("libqwayland-generic.so", "libqwayland.so"):
            plugin = self.xcb.with_name(name)
            plugin.touch()
            self.assertEqual(replacement(self.root, True), self.root)
            check_paths(self.modules | {plugin}, True, True, alternate=self.root)
            plugin.unlink()
        next(iter(self.modules)).unlink()
        with self.assertRaises(ValueError):
            replacement(self.root, False)

    def test_loader_lists_and_substitutions_rejected(self):
        for token in (";", "$ORIGIN"):
            location = self.root.with_name("Qt" + token)
            self.root.rename(location)
            with self.assertRaises(ValueError):
                replacement(location, False)
            location.rename(self.root)

    def test_reject_missing_wrong_platform_or_mixed_qt(self):
        paths = check_paths(self.files, True, False, alternate=self.root)
        self.assertEqual(set(paths.values()), self.files)
        with self.assertRaises(RuntimeError):
            check_paths(self.files, True, True, alternate=self.root)
        with self.assertRaises(RuntimeError):
            check_paths(self.files, True, False)
        for file in self.files:
            with self.assertRaises(RuntimeError):
                check_paths(self.files - {file}, True, False, alternate=self.root)
        for library in (
            "libQt6DBus.so.6.8.2",
            "qt6/plugins/imageformats/libqjpeg.so",
            "qt6/plugins/platforms/libqwayland.so",
        ):
            with self.assertRaises(RuntimeError):
                check_paths(
                    self.files | {Path("/usr/lib") / library},
                    True,
                    False,
                    alternate=self.root,
                )

    def test_reject_two_versions_of_a_module_and_qt_in_recovery_editor(self):
        duplicate = self.root / "lib/libQt6Core.so.6.8.2"
        with self.assertRaisesRegex(RuntimeError, "duplicado"):
            check_paths(self.files | {duplicate}, True, False, alternate=self.root)
        with self.assertRaisesRegex(RuntimeError, "recuperación"):
            check_paths({Path("/usr/lib/libQt6Core.so.6")}, False, False)

    def test_debian_and_egui_control(self):
        system = Path("/usr/lib")
        modules = {system / (m.name + ".8.2") for m in self.modules}
        check_paths(
            modules | {system / "qt6/plugins/platforms/libqxcb.so"}, True, False
        )
        check_paths(modules | {self.xcb}, True, False, plugins=self.root / "plugins")
        with self.assertRaises(RuntimeError):
            check_paths({self.xcb}, False, False, plugins=self.root / "plugins")
        with self.assertRaises(RuntimeError):
            check_paths(set(), False, True)
        check_paths({system / "libwayland-client.so.0.23.1"}, False, True)
