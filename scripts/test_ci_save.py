from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
import unittest

from ci_save import mac_binary


class MacBinaryTests(unittest.TestCase):
    def test_read_bundle_executable_from_verified_app(self):
        with TemporaryDirectory() as tmp:
            contents = Path(tmp).resolve() / "Editor.app" / "Contents"
            directory = contents / "MacOS"
            directory.mkdir(parents=True)
            binary = directory / "Editor de texto"
            binary.touch()
            resources = contents / "Resources" / "app"
            for name in (binary.name, "", "..", "../Info.plist", str(binary), None):
                plist = contents / "Info.plist"
                plist.write_bytes(plistlib.dumps({"CFBundleExecutable": name}, fmt=plistlib.FMT_BINARY))
                if name == binary.name:
                    self.assertEqual(mac_binary(resources), binary)
                else:
                    with self.assertRaises(ValueError):
                        mac_binary(resources)
