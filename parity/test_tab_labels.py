"""Una etiqueta repetida no basta para comprobar qué archivo se abrió."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tab_labels import setup, validate


class TabLabelsTest(unittest.TestCase):
    def test_selection_and_close_order(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "project"
            setup(root)
            states = [
                dict(step=step, title="readme.txt — VRS", focus=True,
                     clipboard=(root / path / "readme.txt").read_text("utf8"))
                for step, path in [
                    ("one", "one"), ("two", "two"), ("three", "three/one"),
                    ("back", "two"), ("single", "one"),
                ]
            ]
            validate(states)
            for changed in (dict(clipboard="segundo"), dict(focus=False),
                            dict(title="other.txt — VRS"), dict(step="two")):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    validate([*states[:-1], {**states[-1], **changed}])
            with self.assertRaises(ValueError):
                validate(states[:-1])

    def test_three_references_and_the_captured_tabs(self):
        root = Path(__file__).parent / "phase76g/tab-labels"
        data = json.loads((root / "sessions.json").read_bytes())
        for profile in ("x11", "wayland"):
            for key in ("ref1", "ref2", "ref3", "old", "qt"):
                binary = "code" if key.startswith("ref") else key
                states = data["states"][binary]
                validate(states)
                trace = (json.dumps(states, indent=2) + "\n").encode()
                self.assertEqual(data[profile][key]["trace"], sha256(trace).hexdigest())
                if key not in ("ref2", "ref3"):
                    png = root / f"{profile}-{binary}.png"
                    self.assertEqual(data[profile][key]["three"], sha256(png.read_bytes()).hexdigest())

    def test_reader_distinguishes_tabs_close_buttons_and_focused_editors(self):
        report = Path(__file__).parent / "phase76g/tab-labels/orca.json"
        data = json.loads(report.read_bytes())
        record = data["session"]
        tabs = ["same & name.txt one", "same & name.txt two"]
        for step, choice in (("before_cycle", tabs[1]), ("after_cycle", tabs[0])):
            self.assertEqual(record[step]["selected"], choice)
            self.assertEqual(record[step]["tabs"], tabs)
            self.assertEqual(record[step]["close"], ["Cerrar " + tab for tab in tabs])
            self.assertEqual(record[step]["speech"], f"Editor de texto {choice}, grupo 0 text")
        self.assertEqual(record["after_cancel"], {"one": "xbase\r\n", "two": "ybase\r\n"})
        trace = (json.dumps(record, ensure_ascii=False, indent=2) + "\n").encode()
        self.assertEqual(data["reports"], [sha256(trace).hexdigest()] * 3)
