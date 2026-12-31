import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from compare import compare, difference
from fixture import files, prepare, verify, LOCK


class ParityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)

    def test_clean_copy(self):
        first = prepare(self.base / "one")
        self.assertEqual(files(first), files(prepare(self.base / "two")))
        data = (first / "a.txt").read_bytes().split(b"\r\n")
        self.assertEqual(len(data), 200)
        self.assertEqual(data[0].decode(), "001 café e\u0301 🌍")
        with self.assertRaises(FileExistsError):
            prepare(first.parent)

    def test_wrong_commit(self):
        (self.base / "package.json").write_text(
            json.dumps({"version": LOCK["version"]})
        )
        (self.base / "product.json").write_text('{"commit":"other"}')
        with self.assertRaises(ValueError):
            verify(self.base)

    def test_pixels(self):
        a = Image.new("RGB", (2, 2))
        b = a.copy()
        b.putpixel((0, 1), (1, 1, 0))
        self.assertEqual(difference(a, b), 25)
        self.assertEqual(difference(a, a.crop((0, 0, 1, 1))), "size")

    def test_noise_actions_and_missing_step(self):
        folders = [self.base / str(i) for i in range(4)]
        for i, folder in enumerate(folders):
            root = prepare(folder)
            row = dict(
                step="A",
                inputs=[["windowsize", i, 800, 600]],
                focus=True,
                title="A",
                clipboard=str(i == 0),
                files=files(root),
            )
            rows = [row] if i == 0 else [row, dict(row, step="B")]
            (folder / "trace.json").write_text(json.dumps(rows))
            Image.new("RGB", (2, 2), (i, 0, 0)).save(folder / "A.png")
        result = list(compare(self.base / "result", "P01", folders))
        self.assertEqual(result[0][2:], [100, 100, "clipboard", ""])
        self.assertEqual(result[1][2], "missing")


class ReferenceTests(unittest.TestCase):
    def test_recorded_state(self):
        from check_state import verify_state

        base = Path(__file__).parent
        for backend in ("glow", "wgpu"):
            with self.subTest(backend=backend):
                count = verify_state(base / "phase7" / backend, base / "linux/ref1")
                self.assertEqual(count, 46)
