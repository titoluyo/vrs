"""Simular decisiones y modificaciones entre los dos editores del ensayo guiado."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from compare_recovery import check_steps
from native_cases import recovery_case, recovery_cases
from native_conflict import writer_steps
from native_recovery import play_case


class ConflictTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name)
        self.apps = {"vrs-qt": "qt", "vrs-desktop": "egui"}
        self.file = self.folder / "sesión 東京.txt"
        self.initial, self.steps = recovery_case()
        self.prompts = 0
        self.profiles = []

    def exercise(self, *, overwrite=False, accept=True, exit_early=False, restore=True):
        def answer(_):
            self.prompts += 1
            if self.prompts == 2:
                self.assertEqual(self.file.read_bytes(), ("r" + self.initial).encode())
                if overwrite:
                    self.file.write_bytes(self.steps[0][2].encode())
                if not accept:
                    return "n"
            return "s"

        def edit(command, *, cwd, env, check):
            self.assertTrue(check)
            self.assertNotIn("VRS_INSTALL_REPORT", env)
            self.assertEqual(env["HOME"], str(cwd))
            self.assertNotIn(cwd, self.profiles)
            self.profiles.append(cwd)
            index = len(self.profiles) - 1
            expected_app = "qt" if index == 3 else "egui"
            self.assertEqual(command, [expected_app, self.file])
            versions = ["r" + self.initial, self.initial, self.steps[1][2], self.steps[2][2]]
            if index != 1 or restore:
                self.file.write_bytes(versions[index].encode())

        def retry():
            self.assertEqual(self.file.read_bytes(), self.initial.encode())
            self.file.write_bytes(self.steps[0][2].encode())
            return 0

        with (patch.dict(os.environ, DISPLAY=":1"), patch("builtins.input", side_effect=answer),
              patch("builtins.print"), patch.object(subprocess, "run", side_effect=edit),
              patch.object(subprocess, "Popen") as launch):
            qt = launch.return_value.__enter__.return_value
            qt.poll.return_value = 0 if exit_early else None
            qt.wait.side_effect = retry
            result = play_case(self.folder, "Linux", "xcb", (self.initial, self.steps),
                               self.apps, lambda: None, conflict=True)
            self.assertEqual(launch.call_args.args[0], ["qt", self.file])
            self.assertNotIn(launch.call_args.kwargs["cwd"], self.profiles)
            return result

    def test_restores_bytes_then_retries_in_the_same_qt_process(self):
        records = self.exercise()
        self.assertEqual(len(self.profiles), 4)
        self.assertEqual(self.prompts, 2)
        check_steps({"recovery": records}, "Linux", recovery_cases(False))
        self.assertEqual(self.file.read_bytes(), self.steps[0][2].encode())

    def test_early_exit_prevents_external_write(self):
        with self.assertRaisesRegex(ValueError, "se cerró"):
            self.exercise(exit_early=True)
        self.assertFalse(self.profiles)

    def test_cannot_replace_external_text_or_skip_confirmation(self):
        with self.assertRaisesRegex(ValueError, "No se confirmó"):
            self.exercise(accept=False)
        self.assertEqual(self.file.read_bytes(), ("r" + self.initial).encode())
        self.assertEqual(len(self.profiles), 1)

    def test_overwrite_fails_even_after_confirmation(self):
        with self.assertRaisesRegex(ValueError, "archivo cambió"):
            self.exercise(overwrite=True)
        self.assertEqual(len(self.profiles), 1)

    def test_incomplete_restore_prevents_retry(self):
        with self.assertRaisesRegex(ValueError, "archivo cambió"):
            self.exercise(restore=False)
        self.assertEqual(len(self.profiles), 2)

    def test_mac_uses_forward_delete(self):
        self.assertEqual(writer_steps("Darwin")[1],
                         ["Cmd+Arriba", "Fn+Retroceso", "Cmd+S", "Cmd+Mayús+W"])
