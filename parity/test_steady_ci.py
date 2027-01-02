"""La medición manual debe identificar la compilación y rechazar muestras parciales."""

from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from steady_ci import main, summary


ROOT = Path(__file__).parent / "phase76g/steady"


class NativeTimingTests(unittest.TestCase):
    def test_notice_includes_all_scenarios_and_digest_of_exact_file(self):
        data = json.loads((ROOT / "xcb.json").read_bytes())
        data["metadata"]["scope"] = "tree"
        raw = json.dumps(data).encode() + b"\r\n"
        lines = list(summary(raw, "xcb", "x86_64"))
        self.assertIn(hashlib.sha256(raw).hexdigest(), lines[0])
        self.assertIn(data["metadata"]["binary"], lines[0])
        self.assertIn("RSS_árbol_MiB", lines[1])
        self.assertEqual(len(lines), 14)
        self.assertEqual(sum("Aurora" in line for line in lines), 6)

    def test_native_launch_and_notice_for_each_binary_layout(self):
        for system, qpa, arch, exe in (
            ("Windows", "windows", "x86_64", "Release/steady-bench.exe"),
            ("Darwin", "cocoa", "arm64", "steady-bench"),
            ("Darwin", "cocoa", "x86_64", "steady-bench"),
        ):
            with self.subTest(system=system, arch=arch), TemporaryDirectory() as folder:
                root = Path(folder)
                binary = root / exe
                binary.parent.mkdir(exist_ok=True)
                binary.touch()
                output = root / "result.json"
                data = json.loads((ROOT / "xcb.json").read_bytes())
                data["metadata"].update(system=system, qpa=qpa, scope="tree")
                for row in data["rows"]:
                    row.update(arch=arch, qpa=qpa)
                raw = json.dumps(data).encode()
                args = ["steady_ci.py", folder, arch, qpa, str(output)]
                with patch.dict(os.environ), patch("steady_ci.platform.system", return_value=system), \
                     patch.object(sys, "argv", args), redirect_stdout(StringIO()) as captured, \
                     patch("steady_ci.run", side_effect=lambda *a: output.write_bytes(raw)) as run:
                    main()
                    if system == "Darwin":
                        self.assertEqual(os.environ["VRS_STEADY_COMPACT"], "1")
                run.assert_called_once_with(binary.resolve(), qpa, output)
                notice = captured.getvalue().splitlines()
                self.assertEqual(len(notice), 1)
                self.assertTrue(notice[0].startswith(f"::notice::VRS steady {qpa} {arch}"))
                self.assertEqual(notice[0].count("%0A"), 13)
                self.assertIn("CPU_árbol_%25", notice[0])

    def test_rejects_geometry_changes_before_running_the_remaining_documents(self):
        import steady

        data = json.loads((ROOT / "xcb.json").read_bytes())
        first, second = data["rows"][:2]
        with TemporaryDirectory() as folder, patch("steady.metadata", return_value=data["metadata"]), \
                patch("steady.measure", side_effect=[first, second | {"width": 999}]) as probe:
            output = Path(folder) / "partial.json"
            with self.assertRaisesRegex(ValueError, "width.*999"):
                steady.run(Path("probe"), "xcb", output)
            self.assertEqual(probe.call_count, 2)
            self.assertFalse(output.exists())

    def test_refuses_wrong_target_and_partial_data(self):
        baseline = (ROOT / "xcb.json").read_bytes()
        for qpa, arch in (("windows", "x86_64"), ("xcb", "arm64")):
            with self.assertRaises(ValueError):
                list(summary(baseline, qpa, arch))
        with self.assertRaises(ValueError):
            list(summary((ROOT / "isolated/xcb.json").read_bytes(), "xcb", "x86_64"))
        for change in (
            lambda d: d["metadata"].update(psutil="0"),
            lambda d: d["rows"].pop(),
            lambda d: d["rows"][0]["samples"].pop(),
            lambda d: d["rows"][0].update(qt="6.10.3"),
        ):
            data = json.loads(baseline)
            change(data)
            with self.assertRaises(ValueError):
                list(summary(json.dumps(data).encode(), "xcb", "x86_64"))
