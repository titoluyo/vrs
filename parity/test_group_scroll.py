import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from group_scroll import measure

HERE = Path(__file__).parent


class ScrollTests(unittest.TestCase):
    def test_control_crops(self):
        data = json.loads((HERE / "phase76g/groups/scroll.json").read_bytes())
        self.assertEqual(data["xcb"], data["wayland"])
        for root in (HERE / "linux", HERE / "phase76g/sway"):
            for n in (1, 2, 3):
                self.assertEqual(measure(root / f"ref{n}/P05", "code"), data["xcb"]["code"])
        for root in (HERE / "phase7/glow", HERE / "phase76g/sway/egui"):
            self.assertEqual(measure(root / "P05", "egui"), data["xcb"]["egui"])
        qt = data["xcb"]["qt"]
        self.assertEqual(qt["jump"], qt["edited"])
        self.assertEqual(qt["row150"], data["xcb"]["code"]["row150"])
        self.assertEqual(qt["row150"], [433, 442])

    def test_vertical_shift_and_empty_crop_are_not_stability(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            empty = Image.new("RGB", (1280, 800))
            empty.save(path / "jump.png")
            empty.save(path / "edited.png")
            with self.assertRaisesRegex(ValueError, "28 filas"):
                measure(path, "qt")
            with Image.open(HERE / "linux/ref1/P05/edited.png") as source:
                source.save(path / "jump.png")
                empty.paste(source, (0, 1))
                empty.save(path / "edited.png")
            with self.assertRaisesRegex(ValueError, "Cambió"):
                measure(path, "code")
