"""Pruebas del análisis de PCM sin procesos gráficos ni dispositivo de sonido."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

from atspi_cycle import ANNOUNCEMENTS as CYCLE
from atspi_files import ANNOUNCEMENTS
from atspi_history import ANNOUNCEMENTS as HISTORY
from orca_voice import analyze
from orca_wayland import MESSAGES, announcements


ROOT = Path(__file__).parent / "phase76g" / "quick-reader"
PULSE = b"\x00\x02\x00\xff" * 120
BLOCK = """speechd:     Desired output module is espeak-ng
speechd:     Command sent to output module: |<speak><mark name="0:1"/>{}</speak>| (0)
speechd: ALSA: Setting sample format to S16_LE
speechd: ALSA: Setting sample rate to 22050
speechd: ALSA: Setting channel count to 1
speechd: ALSA: Sent 240 of 240 remaining bytes
speechd: ALSA: Sent 240 of 240 remaining bytes
speechd:     speak_queue playback thread reporting end.
"""


class VoiceTest(unittest.TestCase):
    def setUp(self):
        self.log = "".join(BLOCK.format(text) for text in ANNOUNCEMENTS)
        self.pcm = PULSE * len(ANNOUNCEMENTS)

    def test_wayland_separates_interrupted_speech_from_intact_audio(self):
        log = "".join(BLOCK.format(t) for t in MESSAGES)
        audio = PULSE * len(MESSAGES)
        records = announcements(log.replace("hola café", "hola café\n"), audio)
        self.assertEqual([r["message"] for r in records], MESSAGES)
        cut = announcements(log.replace("reporting end.", "detected stop.", 1), audio)
        self.assertEqual(cut[0], dict(message=MESSAGES[0], interrupted=True))
        self.assertEqual(cut[1:], records[1:])
        with self.assertRaisesRegex(ValueError, "señal"):
            announcements(log, bytes(len(audio)))

    def test_skips_key_echo_without_shifting_audio(self):
        results = analyze(BLOCK.format("z") + self.log, bytes(len(PULSE)) + self.pcm)
        self.assertEqual(results, [
            dict(message=text, samples=240, peak=512) for text in ANNOUNCEMENTS
        ])

    def test_echo_cannot_mask_silent_selection(self):
        for quiet in (bytes(len(PULSE)), b"\x02\x01" * 240):
            with self.assertRaisesRegex(ValueError, "señal"):
                analyze(BLOCK.format("z") + self.log, PULSE + quiet + self.pcm[len(PULSE):])

    def test_rejects_missing_or_trailing_bytes(self):
        for pcm in (self.pcm[:-2], self.pcm + b"\x00", self.pcm + PULSE):
            with self.assertRaises(ValueError):
                analyze(self.log, pcm)

    def test_requires_complete_speech_in_order_and_known_format(self):
        for before, after in (("reporting end.", "detected stop."), ("espeak-ng", "dummy"),
                              ("22050", "48000"), ("S16_LE", "S16_BE"), ("count to 1", "count to 2"),
                              ("a/nota", "b/nota"), ("No matching files", "z")):
            with self.subTest(before=before), self.assertRaises(ValueError):
                analyze(self.log.replace(before, after, 1), self.pcm)

    def test_history_starts_after_opening_both_files(self):
        setup = BLOCK.format("1 of 1, a/nota.txt") + BLOCK.format("1 of 1, b/nota.txt")
        log = setup + "".join(BLOCK.format(text) for text in HISTORY)
        pcm = PULSE * (2 + len(HISTORY))
        self.assertEqual([r["message"] for r in analyze(log, pcm, mode="history")], HISTORY)
        with self.assertRaises(ValueError):
            analyze(log.replace(HISTORY[-1], "No recent files."), pcm, mode="history")
        with self.assertRaises(ValueError):
            analyze(log, pcm[:-len(PULSE)] + bytes(len(PULSE)), mode="history")

    def test_tab_cycle_checks_modified_status_and_repeated_path(self):
        sequence = ["1 of 1, a/nota.txt", "1 of 1, b/nota.txt", *CYCLE]
        pcm = PULSE * len(sequence)
        log = "".join(BLOCK.format(text) for text in sequence)
        self.assertEqual([r["message"] for r in analyze(log, pcm, mode="cycle")], CYCLE)
        with self.assertRaises(ValueError):
            analyze(log.replace(", unsaved changes", ""), pcm, mode="cycle")
        with self.assertRaises(ValueError):
            analyze(log + BLOCK.format(CYCLE[-1]), pcm + PULSE, mode="cycle")

    def test_recorded_signals_and_accessible_state(self):
        data = json.loads((ROOT / "voice.json").read_text("utf8"))
        controls = json.loads((ROOT / "controls.json").read_text("utf8"))
        self.assertEqual(data["binary"], controls["binary"])
        self.assertEqual(data["messages"], ANNOUNCEMENTS)
        self.assertEqual(set(data["runs"]), set(controls["runs"]))
        for name, run in data["runs"].items():
            with self.subTest(run=name):
                source = "qt.json" if name.startswith("key-") else "button.json"
                self.assertEqual(run["sha256"], sha256((ROOT / source).read_bytes()).hexdigest())
                self.assertEqual(len(run["samples"]), len(ANNOUNCEMENTS))
                self.assertEqual(len(run["peak"]), len(ANNOUNCEMENTS))
                self.assertTrue(all(n > 0 for n in run["samples"]))
                self.assertTrue(all(0 < peak <= 32768 for peak in run["peak"]))
