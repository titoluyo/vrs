import json
from pathlib import Path
import signal
import unittest
from unittest.mock import call, patch

from release_order import ORDERS, queued, validate


class ReleaseOrderTests(unittest.TestCase):
    @unittest.skipUnless(hasattr(signal, "SIGSTOP"), "Señales POSIX de Xvfb")
    def test_resumes_own_child_if_injection_fails(self):
        with (patch("release_order.os.kill") as send, patch("release_order.xd", side_effect=OSError) as xd):
            with self.assertRaises(OSError):
                queued(42, ORDERS[1])
            self.assertEqual(send.call_args_list, [call(42, signal.SIGSTOP), call(42, signal.SIGCONT)])
            xd.assert_called_once_with("keydown", "ctrl", "keydown", "shift", "keydown", "x",
                                       "keyup", "ctrl", "keyup", "shift", "keyup", "x")

    def test_regression_requires_selection_unchanged_in_all_orders(self):
        folder = Path(__file__).parent / "phase76g/release-order"
        qt = json.loads((folder / "qt.json").read_bytes())
        validate(qt)
        validate(json.loads((folder / "wgpu.json").read_bytes()))
        for rows in (qt[:-1], json.loads((folder / "vrs.json").read_bytes()),
                     [qt[0] | {"selected": None}, *qt[1:]], [qt[0] | {"clipboard": "001"}, *qt[1:]]):
            with self.assertRaises(ValueError):
                validate(rows)
