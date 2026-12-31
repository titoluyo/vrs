from pathlib import Path
import plistlib
from subprocess import CalledProcessError
import tempfile
import unittest
from unittest.mock import patch

from check_install import layout
import macos_install as macos


class LoadCommands(unittest.TestCase):
    def test_loads_keep_spaces_and_ignore_identity(self):
        text = """sample (architecture arm64):
Load command 0
          cmd LC_ID_DYLIB
         name @rpath/QtGui (offset 24)
Load command 1
          cmd LC_RPATH
         path @loader_path/Qt 6 (offset 12)
Load command 2
          cmd LC_REEXPORT_DYLIB
         name @rpath/Qt Core (offset 24)
Load command 3
          cmd LC_LOAD_WEAK_DYLIB
         name /usr/lib/libSystem.B.dylib (offset 24)
"""
        self.assertEqual(macos.commands(text), (
            ["@loader_path/Qt 6"],
            [("@rpath/Qt Core", False), ("/usr/lib/libSystem.B.dylib", True)],
        ))

    def test_reject_incomplete_output(self):
        for text in ("", "Load command 0\n", "Load command 0\ncmd LC_LOAD_DYLIB\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                macos.commands(text)

    def test_incompatible_slice(self):
        with patch("subprocess.run", side_effect=CalledProcessError(1, "lipo")):
            with self.assertRaisesRegex(ValueError, "arm64 en QtDBus"):
                macos.inspect(Path("QtDBus"), "arm64", True)

    def test_target_slice(self):
        with patch("subprocess.run") as lipo, patch("subprocess.check_output") as otool:
            otool.return_value = "Load command 0\ncmd LC_MAIN\n"
            for cross, arch in ((False, "arm64"), (True, "x86_64")):
                prefix = "llvm-" if cross else ""
                macos.inspect("example", arch, cross)
                lipo.assert_called_with([prefix + "lipo", "example", "-verify_arch", arch], check=True)
                otool.assert_called_with(
                    [prefix + "otool", "-arch", arch, "-l", "example"], text=True
                )


class Application(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.app = self.root / "vrs-qt.app/Contents"
        self.libs = self.app / "Frameworks"
        self.plugin = self.app / "PlugIns/platforms/libqcocoa.dylib"
        self.dbus = self.libs / "QtDBus.framework/QtDBus"
        self.exe = self.app / "MacOS/vrs-qt"
        self.plist = self.app / "Info.plist"
        self.imports = {
            self.exe: (["@executable_path/../Frameworks"], [("@rpath/QtWidgets.framework/QtWidgets", False)]),
            self.plugin: ([], [("@rpath/QtGui.framework/QtGui", False)]),
            self.libs / "QtWidgets.framework/QtWidgets": ([], [("@rpath/QtGui.framework/QtGui", False)]),
            self.libs / "QtGui.framework/QtGui": (["@loader_path/.."], [
                ("@rpath/QtCore.framework/QtCore", False), ("@rpath/QtDBus.framework/QtDBus", False)
            ]),
            self.libs / "QtCore.framework/QtCore": ([], [("/usr/lib/libSystem.B.dylib", False)]),
            self.dbus: ([], [("@rpath/optional", True), ("@rpath/QtGui.framework/QtGui", False)]),
        }
        for path in self.imports:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.plist.write_bytes(plistlib.dumps(dict(CFBundleExecutable="vrs-qt")))

    def check(self, arch="arm64"):
        def lookup(binary, arch, cross):
            if arch != "arm64" and binary == self.dbus:
                raise CalledProcessError(1, "lipo")
            return self.imports[binary]
        with patch("macos_install.inspect", side_effect=lookup) as inspect:
            result = macos.check(self.app, layout(self.root, "Darwin"), arch)
            self.assertEqual(len(result), inspect.call_count)
            return result

    def test_inherited_paths_plugin_weak_and_cycle(self):
        self.assertCountEqual(self.check(), self.imports)

    def test_editor_needs_its_own_runpath_before_loading_qt(self):
        self.imports[self.exe][0].clear()
        with self.assertRaisesRegex(ValueError, "Dependencia ausente de vrs-qt · @rpath/QtWidgets"):
            self.check()

    def test_indirect_architecture(self):
        with self.assertRaises(CalledProcessError):
            self.check("x86_64")

    def test_missing_indirect_module(self):
        self.dbus.unlink()
        with self.assertRaisesRegex(ValueError, "QtGui.*QtDBus"):
            self.check()

    def test_plugin_requires_its_own_dependencies(self):
        self.imports[self.plugin][1].append(("@loader_path/helper", False))
        with self.assertRaisesRegex(ValueError, "libqcocoa.*helper"):
            self.check()

    def test_sdk_reference_and_escape(self):
        for path in ("/Users/build/Qt/QtGui.framework/Versions/A/QtGui",
                     "/usr/lib/../../opt/Qt", "@rpath/../../external"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.imports[self.dbus] = ([], [(path, False)])
                self.check()
        self.imports[self.dbus] = (["/Users/build/Qt"], [])
        with self.assertRaisesRegex(ValueError, "reubicable"):
            self.check()

    def test_unreachable_module(self):
        self.imports[self.exe][1].clear()
        with self.assertRaisesRegex(ValueError, "QtWidgets"):
            self.check()

    def test_plist(self):
        self.plist.write_bytes(plistlib.dumps(dict(CFBundleExecutable="other")))
        with self.assertRaisesRegex(ValueError, "CFBundleExecutable"):
            self.check()
