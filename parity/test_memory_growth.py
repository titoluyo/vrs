from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from growth_report import report
from memory_growth import open_target, schedule
from native_input import Mac, shortcut
from memory_notices import notices, series
from save_receipt import FIELDS, INPUT, verify

ROOT = Path(__file__).parent / "phase76g/save-trial/memory/growth"


class GrowthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "xcb.json").read_bytes())

    def test_order_and_measurements(self):
        sequence = list(schedule())
        self.assertEqual(len(sequence), 24)
        for kib in (0, 100, 10240):
            names = [name for name, size in sequence if size == kib]
            self.assertEqual(names, ["egui", "qt", "qt", "egui", "qt", "egui", "egui", "qt"])
        for path in ROOT.glob("*.json"):
            self.assertEqual(len(list(report(json.loads(path.read_bytes())))), 6)

    def test_sway_requires_private_native_clients_and_verified_filter(self):
        data = json.loads((ROOT / "wayland.json").read_bytes())
        baseline = json.loads((ROOT / "xcb-checked.json").read_bytes())
        self.assertEqual(data["qpa"], "wayland")
        self.assertEqual(data["binaries"], baseline["binaries"])
        self.assertEqual(data["documents"], baseline["documents"])
        self.assertEqual(len(list(report(data))), 6)
        for change in (dict(qpa="xcb"), dict(initial_size=[960, 640]), dict(compositor="other"),
                       dict(xwayland=True), dict(query_verified=False)):
            with self.assertRaises(ValueError):
                list(report(data | change))

    def test_sway_size_only_for_original_focused_process(self):
        from growth_wayland import Tiled

        screen = Mock()
        driver = Tiled(screen)
        node = dict(focused=True, pid=42, rect=dict(width=1280, height=800))
        screen.current.return_value = node
        driver.resize(42)
        screen.resize.assert_called_once_with(960, 640)
        for other in (None, node | dict(pid=43), node | dict(focused=False)):
            screen.current.return_value = other
            with self.assertRaisesRegex(RuntimeError, "cliente Wayland"):
                driver.size(42)

    @patch("memory_growth.sleep")
    @patch("memory_growth.subprocess.run")
    def test_wayland_clipboard_uses_nested_display(self, external, sleep):
        driver, app = Mock(), Mock(pid=37)
        app.poll.return_value = None
        driver.title.side_effect = ["a.txt", "z.txt"]
        driver.clipboard.return_value = "z"
        open_target(driver, app, "Linux", wayland=True)
        driver.seed.assert_called_once_with(b"VRS")
        external.assert_not_called()

    def test_changes_are_paired_by_process(self):
        data = deepcopy(self.data)
        values = iter([(1, 2), (2, 8), (10, 11), (11, 13)])
        for row in data["rows"]:
            if row["editor"] == "egui" and row["kib"] == 0:
                a, b = next(values)
                row["before"]["rss_kib"] = [1024 * a] * 10
                row["after"]["rss_kib"] = [1024 * b] * 10
        self.assertEqual(next(report(data))["growth"], 1.5)

    def test_reject_mixed_protocol(self):
        for mutate in (
            lambda data: data["rows"].pop(),
            lambda data: data["documents"].pop("0"),
            lambda data: data["rows"][0].update(kib=False),
            lambda data: data["rows"][2]["before"].update(size=[1040, 720]),
            lambda data: data["rows"][5]["after"]["rss_kib"].pop(),
        ):
            data = deepcopy(self.data)
            mutate(data)
            with self.assertRaises(ValueError):
                list(report(data))

    @patch("memory_growth.sleep")
    @patch("memory_growth.subprocess.run")
    def test_open_target_uses_native_keys(self, seed, sleep):
        driver, app = Mock(), Mock(pid=37)
        app.poll.return_value = None
        driver.title.side_effect = ["a.txt — VRS", "z.txt — VRS"]
        driver.clipboard.return_value = "z"
        open_target(driver, app, "Darwin")
        expected = [shortcut("Darwin", key) for key in ("ctrl+p", "z", "shift+Left", "ctrl+c", "Right", "Return")]
        self.assertEqual([c.args for c in driver.press.call_args_list], expected)
        for _, key in expected:
            self.assertIn(key, Mac.KEYS)

    @patch("memory_growth.sleep")
    @patch("memory_growth.subprocess.run")
    def test_do_not_confirm_a_stale_or_misdirected_query(self, seed, sleep):
        for copied, title in (("VRS", "a.txt"), ("z", "● a.txt"), ("z", "b.txt")):
            driver, app = Mock(), Mock(pid=37)
            driver.clipboard.return_value = copied
            driver.title.return_value = title
            app.poll.return_value = None
            with self.assertRaises(RuntimeError):
                open_target(driver, app, "Darwin")
            self.assertNotIn("Return", [c.args[1] for c in driver.press.call_args_list])

    def test_segments_fit_actions_and_cannot_be_mixed(self):
        parts = notices(self.data)
        self.assertEqual(len(parts), 4)
        self.assertLessEqual(max(len(p.encode()) for p in parts), 4096)
        self.assertEqual(series(reversed(parts)), self.data)
        alternate = notices(self.data | dict(qpa="cocoa"))
        for invalid in (parts[:-1], parts + [parts[1]], [parts[0], *parts[:-1]],
                        [alternate[0], *parts[1:]], [parts[0][:-1], *parts[1:]]):
            with self.assertRaises(ValueError):
                series(invalid)
        with self.assertRaises(ValueError):
            notices(self.data | dict(extra="x" * 4096))
        with self.assertRaises(ValueError):
            notices(self.data | dict(rows=self.data["rows"][:-1]))

    def test_mac_notice_must_match_every_reading(self):
        host = json.loads((ROOT.parent / "macos-15.json").read_bytes())
        job = {key: host[key] for key in FIELDS}
        payload = self.data | dict(qpa="cocoa", arch="arm64", index=host["index"])
        messages = [INPUT, "Dos pares idénticos y arranque de Qt 6.8.2 · SHA-256 de packages.json "
                    + host["index"], *reversed(notices(payload))]
        notes = [dict(annotation_level="notice", message=m) for m in messages]
        data = deepcopy(payload) | job
        verify(data, job, notes)
        data["rows"][4]["after"]["rss_kib"][1] += 1
        with self.assertRaises(ValueError):
            verify(data, job, notes)
