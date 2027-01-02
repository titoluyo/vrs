import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from steady_ci import summary
from steady_receipt import TARGETS, read_sample, verify
from steady_report import schedule


ROOT = Path(__file__).parent / "phase76g/steady/native"


class ReceiptTests(unittest.TestCase):
    def test_same_linux_binary_and_documents_in_both_sessions(self):
        series = []
        for qpa in ("xcb", "wayland"):
            raw = (ROOT / f"{qpa}.json").read_bytes()
            self.assertEqual(len(list(summary(raw, qpa, "x86_64"))), 14)
            data = json.loads(raw)
            series.append((data["metadata"]["binary"], [r["document"] for r in data["rows"]]))
        self.assertEqual(*series)

    def test_each_job_records_all_twelve_scenarios(self):
        cases = sorted({(kib, width, theme) for _, width, kib, theme in schedule()})
        for runner, (qpa, arch) in TARGETS.items():
            with self.subTest(runner=runner):
                name = runner + ("-compact" if qpa == "cocoa" else "")
                job = json.loads((ROOT / f"{name}.json").read_bytes())
                self.assertEqual(job["labels"], [runner])
                self.assertEqual(job["conclusion"], "success")
                header, fields, *rows = job["summary"]
                self.assertTrue(header.startswith(f"VRS steady {qpa} {arch} Qt 6.8.2 "))
                if qpa == "cocoa":
                    self.assertIn(" 960x640 ", header)
                self.assertRegex(header, r" binario [a-f0-9]{64} JSON [a-f0-9]{64}$")
                self.assertIn("RSS_árbol_MiB", fields)
                self.assertEqual(len(rows), len(cases))
                for row, (kib, width, theme) in zip(rows, cases, strict=True):
                    columns = row.split()
                    self.assertEqual(columns[:3], [str(kib), str(width), "Aurora" if theme else "base"])
                    self.assertEqual(len(columns), len(fields.split()))
                    self.assertLessEqual(float(columns[4]), float(columns[5]))
                    if kib * 1024 // width <= 40:
                        self.assertEqual(columns[6:8], ["—", "—"])
                    else:
                        self.assertLessEqual(float(columns[6]), float(columns[7]))

    def test_exact_bytes_and_all_summary_fields_are_required(self):
        data = json.loads((ROOT / "xcb.json").read_bytes())
        data["metadata"].update(qpa="cocoa", system="Darwin")
        for row in data["rows"]:
            row.update(qpa="cocoa")
        raw = json.dumps(data).encode()
        lines = list(summary(raw, "cocoa", "x86_64"))
        job = dict(labels=["macos-15-intel"], summary=lines, conclusion="success")
        verify(job, raw)
        for variant in (dict(labels=["macos-15"]), dict(conclusion="failure"),
                        dict(summary=lines[:-1]), dict(summary=[])):
            with self.assertRaises(ValueError):
                verify(job | variant, raw)
        with self.assertRaisesRegex(ValueError, "huella"):
            verify(job, raw + b"\n")

    def test_zip_content_is_read_without_extracting(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "steady.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("steady.json", b"{}\r\n")
            self.assertEqual(read_sample(path), b"{}\r\n")
            with zipfile.ZipFile(path, "a") as archive:
                archive.writestr("another.json", b"{}")
            with self.assertRaises(ValueError):
                read_sample(path)
            self.assertEqual(list(path.parent.iterdir()), [path])
