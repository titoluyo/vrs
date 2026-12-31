"""Integridad del recorrido de apertura desde un emisor externo."""

import hashlib
import json
from pathlib import Path
import unittest

from PIL import Image, ImageChops

ROOT = Path(__file__).with_name("phase76g") / "drag"


def read(name, n):
    return json.loads((ROOT / f"{name}-{n}" / "result.json").read_text("utf8"))


def pixels_changed(a, b):
    delta = ImageChops.difference(a, b)
    pixels = delta.width * delta.height
    same = next(n for n, rgb in delta.getcolors(pixels) if rgb == (0, 0, 0))
    return pixels - same


class DropTest(unittest.TestCase):
    def test_order_and_save(self):
        control = read("code", 1)
        names = ["á Uno 東京.txt", "segundo.txt", "tercero.txt"]
        expected = {"start.txt": b"123\r\n"}
        for i, name in enumerate(names):
            expected[name] = f"{i} uno\r\n".encode()
        for name, content in expected.items():
            self.assertEqual(
                control["initial"][name], hashlib.sha256(content).hexdigest()
            )
        final = {
            **control["initial"],
            "start.txt": hashlib.sha256(b"z123\r\n").hexdigest(),
        }
        for name in ("code", "qt", "wayland"):
            app = "code" if name == "code" else "qt"
            suffix = " - Visual Studio Code" if app == "code" else " — VRS"
            for n in (1, 2, 3):
                with self.subTest(name=name, n=n):
                    result = read(name, n)
                    self.assertEqual(result["app"], app)
                    self.assertEqual(result["sender"], control["sender"])
                    self.assertEqual(result["sha256"], read(app, 1)["sha256"])
                    if name == "wayland":
                        self.assertEqual(result["protocol"], "wl_data_device")
                    self.assertEqual(result["initial"], control["initial"])
                    self.assertEqual(result["final"], final)
                    self.assertEqual(
                        result["steps"],
                        [
                            dict(paths=names[:1], title=names[0] + suffix),
                            dict(paths=names[1:], title=names[1] + suffix),
                            dict(paths=["start.txt"], title="● start.txt" + suffix),
                        ],
                    )

    def test_x11_pixels(self):
        for i, count in enumerate((16057, 19064, 16139), start=1):
            images = {}
            for app in ("code", "qt"):
                for n in (1, 2, 3):
                    with Image.open(ROOT / f"{app}-{n}" / f"{i}.png") as image:
                        self.assertEqual(image.size, (980, 32))
                        frame = image.convert("RGB")
                        self.assertEqual(
                            frame.tobytes(), images.setdefault(app, frame).tobytes()
                        )
            self.assertEqual(pixels_changed(images["code"], images["qt"]), count)

    def test_standalone_files_preserve_results_and_improve_tab_strip(self):
        from check_state import verify_state
        from two_windows import check

        base = ROOT.parent / "standalone"
        binary = json.loads((base / "flow/meta.json").read_text("utf8"))["binary"]
        selection = json.loads((base / "selection.json").read_text("utf8"))
        check(selection)
        self.assertEqual(selection["sha256"], binary)
        for n in (1, 2, 3):
            reference = ROOT.parents[1] / "linux" / f"ref{n}"
            self.assertEqual(verify_state(base / "flow", reference, qt_input=True), 46)
            folder = base / f"qt-{n}"
            result = json.loads((folder / "result.json").read_text("utf8"))
            self.assertEqual(result, {**read("qt", n), "sha256": binary})
            for i, count in enumerate((3481, 4555, 4411), start=1):
                with Image.open(folder / f"{i}.png") as candidate, Image.open(
                    ROOT / f"code-{n}" / f"{i}.png"
                ) as control:
                    self.assertEqual(candidate.size, control.size)
                    self.assertEqual(
                        pixels_changed(
                            candidate.convert("RGB"), control.convert("RGB")
                        ),
                        count,
                    )
        wayland = json.loads((base / "wayland-1/result.json").read_text("utf8"))
        self.assertEqual(wayland, {**read("wayland", 1), "sha256": binary})
