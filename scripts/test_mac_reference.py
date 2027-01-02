from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import Mock, patch

from mac_reference import Probe, category, file_state, main


class MacReferenceTests(unittest.TestCase):
    def test_does_not_start_on_a_personal_machine(self):
        with patch.dict("os.environ", RUNNER_ENVIRONMENT="self-hosted"), patch("mac_reference.reference") as ref:
            with self.assertRaises(RuntimeError):
                main()
            ref.assert_not_called()

    def test_output_does_not_include_clipboard_title_or_unexpected_role(self):
        for text, expected in (("0", "correcta"), ("VRS", "intacta"), ("", "vacía"), ("privado", "otra")):
            self.assertEqual(category(text), expected)
        driver = Mock(pid=100)
        driver.title.return_value = "a.txt · privado"
        driver.script.return_value.stdout = "AXButton\n::notice::privado"
        output = StringIO()
        with redirect_stdout(output):
            Probe.describe(driver, category("privado"))
        self.assertEqual(output.getvalue(), "::notice::Selección otra · foco desconocido · documento en título True\n")

    def test_tracks_the_last_key_and_launch_without_a_desktop(self):
        with (patch("mac_reference.Mac.__init__", return_value=None),
              patch("mac_reference.Mac.focus"), patch("mac_reference.Mac.press"),
              patch("mac_reference.Mac.title", return_value="a.txt"),
              patch("mac_reference.Mac.focused", return_value=True)):
            probe = Probe()
            probe.focus(123)
            with redirect_stdout(StringIO()):
                probe.press(["cmd"], "s")
            self.assertEqual((probe.launches, probe.last), (1, "cmd+s"))
            probe.focus(456)
            self.assertEqual((probe.launches, probe.last), (2, "título"))

    def test_reports_offsets_without_printing_text(self):
        self.assertEqual(file_state(b"abc", b"abc"), "original")
        self.assertEqual(file_state(b"abc", b"xabc"), "inserción prevista")
        self.assertEqual(file_state(b"abc", b"abxc"), "diferencia de tamaño 1 · primer cambio 2")
        self.assertEqual(file_state(b"abc", b"ab"), "diferencia de tamaño -1 · primer cambio 2")
