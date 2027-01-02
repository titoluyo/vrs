"""La referencia debe eliminar los perfiles temporales incluso después de un fallo."""

from unittest import TestCase
from unittest.mock import patch

from ci_switch_reference import workspace


@patch("ci_switch_reference.sleep")
@patch("ci_switch_reference.TemporaryDirectory")
class CleanupTests(TestCase):
    def setUp(self):
        self.locked = OSError("archivo en uso")
        self.locked.winerror = 32

    def test_retry_only_cleanup_without_repeating_input(self, factory, sleep):
        temp = factory.return_value
        temp.name = "perfil"
        temp.cleanup.side_effect = [self.locked, None]
        with self.assertRaisesRegex(ValueError, "recorrido"):
            with workspace():
                raise ValueError("recorrido")
        self.assertEqual(temp.cleanup.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_persistent_or_unexpected_error_fails(self, factory, sleep):
        temp = factory.return_value
        temp.name = "perfil"
        for error, count in [(self.locked, 6), (OSError("otro fallo"), 1)]:
            temp.reset_mock()
            temp.cleanup.side_effect = error
            with self.assertRaises(OSError):
                with workspace():
                    pass
            self.assertEqual(temp.cleanup.call_count, count)
