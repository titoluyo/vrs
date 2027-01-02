"""Controlar la restitución del escritorio incluso si falla el recorrido."""

import os
import sys
import unittest
from unittest.mock import Mock, call, patch

from windows_desktop import isolated, launch, runner_desktop


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.user = Mock()
        self.user.GetThreadDesktop.return_value = 1
        self.user.OpenInputDesktop.return_value = 2
        self.user.CreateDesktopW.return_value = 3

    def test_restores_input_and_thread_on_failure(self):
        with self.assertRaisesRegex(RuntimeError, "fallo"):
            with isolated(self.user, 4) as target:
                self.assertEqual(target, self.user.CreateDesktopW.call_args.args[0])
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

    def test_launch_selects_desktop_and_stops_only_its_child(self):
        process, thread = Mock(), Mock()
        native = Mock()
        native.CreateProcess.return_value = process, thread, 123, 456
        events = Mock(WAIT_OBJECT_0=0)
        events.WaitForSingleObject.side_effect = [258, 0]
        with patch.dict(sys.modules, win32process=native, win32event=events):
            with launch(["editor.exe", "prueba 東京"], ".", {}, "test") as app:
                self.assertEqual(app.pid, 123)
                args = native.CreateProcess.call_args.args
                self.assertEqual(args[-1].lpDesktop, "test")
                self.assertEqual(args[1], 'editor.exe "prueba 東京"')
                self.assertFalse(args[4])
        native.TerminateProcess.assert_called_once_with(process, 1)
        process.Close.assert_called_once()
        thread.Close.assert_called_once()

    def test_refuses_local_or_self_hosted_desktop(self):
        with patch.dict(os.environ, {"RUNNER_ENVIRONMENT": "self-hosted", "RUNNER_OS": "Windows"}):
            with self.assertRaises(RuntimeError):
                with runner_desktop():
                    self.fail("Escritorio fuera de CI")
