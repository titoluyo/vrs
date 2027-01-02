"""Validar la evidencia de recuperación con el mismo Qt que el piloto de latencia."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from native_cases import recovery_cases

ROOT = Path(__file__).resolve().parents[1] / "parity/phase76g"
SAMPLES = ROOT / "debian13/groups"


def index(path):
    data = path.read_text("utf8").encode()
    return json.loads(data), sha256(data).hexdigest()


class GroupRecoveryTests(unittest.TestCase):
    def test_isolated_egui_matches_all_saves_with_previous_pair(self):
        expected = json.loads((SAMPLES / "previous.json").read_bytes())
        isolated = json.loads((SAMPLES / "isolated.json").read_bytes())
        self.assertIs(isolated["rollback"].pop("standalone"), True)
        self.assertEqual(isolated, expected)

    def test_installed_and_previous_packages(self):
        current, checksum = index(SAMPLES / "packages.json")
        old, previous = index(ROOT / "scroll/track/split-packages.json")
        pilot = json.loads((ROOT / "compare-groups/xcb/metadata.json").read_bytes())
        self.assertEqual(current["vrs-qt"]["binary"], pilot["binaries"]["qt"])
        self.assertEqual(old["vrs-desktop"]["binary"], pilot["binaries"]["egui"])
        self.assertNotEqual(current["vrs-desktop"]["binary"], old["vrs-desktop"]["binary"])
        for name, desktop in (("current", current), ("previous", old)):
            report = json.loads((SAMPLES / f"{name}.json").read_bytes())
            self.assertEqual(report["index_sha256"], checksum)
            self.assertEqual(report["interfaces"], ["lo"])
            self.assertTrue(report["read_only_root"])
            self.assertNotEqual(report["uid"], 0)
            selected = {"vrs-qt": current["vrs-qt"], "vrs-desktop": desktop["vrs-desktop"]}
            if name == "previous":
                encoded = (json.dumps(selected, indent=2, sort_keys=True) + "\n").encode()
                self.assertEqual(report["rollback"], dict(
                    previous_index_sha256=previous,
                    selected_index_sha256=sha256(encoded).hexdigest(),
                    revisions={k: v["revision"] for k, v in selected.items()},
                ))
            else:
                self.assertNotIn("rollback", report)
            for backend in ("offscreen", "xcb", "wayland"):
                check = report[backend] if backend == "offscreen" else report[backend]["relocation"]
                self.assertEqual(check["binary"], selected["vrs-qt"]["binary"])
                self.assertEqual(check["qpa"], backend)
                self.assertEqual(check["exit_code"], 0)
            for backend in ("xcb", "wayland"):
                with self.subTest(pair=name, backend=backend):
                    self.check_saves(report[backend], selected)

    def check_saves(self, session, selected):
        for label, (before, steps) in recovery_cases(False, clipboard=True).items():
            for row, (product, _, after) in zip(session[label], steps, strict=True):
                self.assertEqual(row["product"], product)
                self.assertEqual(row["binary"], selected[product]["binary"])
                self.assertEqual(row["exit_code"], 0)
                self.assertEqual(row["before"], sha256(before.encode()).hexdigest())
                self.assertEqual(row["after"], sha256(after.encode()).hexdigest())
                self.assertEqual(row["bytes"], len(after.encode()))
                before = after
