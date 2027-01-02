"""Controlar la restitución del escritorio incluso si falla el recorrido."""

import os
import unittest
from unittest.mock import Mock, call, patch

from windows_desktop import isolated, runner_desktop


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.user = Mock()
        self.user.GetThreadDesktop.return_value = 1
        self.user.OpenInputDesktop.return_value = 2
        self.user.CreateDesktopW.return_value = 3

    def test_restores_input_and_thread_on_failure(self):
        with self.assertRaisesRegex(RuntimeError, "fallo"):
            with isolated(self.user, 4) as target:
                self.assertEqual(target, 3)
                raise RuntimeError("fallo")
        self.assertEqual(self.user.method_calls[-6:], [
            call.SetThreadDesktop(3), call.SwitchDesktop(3), call.SwitchDesktop(2),
            call.SetThreadDesktop(1), call.CloseDesktop(3), call.CloseDesktop(2),
        ])

    def test_failed_switch_releases_both_owned_handles(self):
        self.user.SwitchDesktop.side_effect = OSError
        with self.assertRaises(OSError):
            with isolated(self.user, 4):
                self.fail("No debe enviar entrada")
        self.assertEqual(self.user.method_calls[-3:], [
            call.SetThreadDesktop(1), call.CloseDesktop(3), call.CloseDesktop(2),
        ])

    def test_refuses_local_or_self_hosted_desktop(self):
        with patch.dict(os.environ, {"RUNNER_ENVIRONMENT": "self-hosted", "RUNNER_OS": "Windows"}):
            with self.assertRaises(RuntimeError):
                with runner_desktop():
                    self.fail("Escritorio fuera de CI")
