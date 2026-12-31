"""Relaciona la traza de Speech Dispatcher 0.12 con el PCM privado de ALSA."""

import json
import os
from pathlib import Path
import re
from struct import iter_unpack
import sys

from atspi_cycle import ANNOUNCEMENTS as CYCLE
from atspi_files import ANNOUNCEMENTS, EMPTY
from atspi_history import ANNOUNCEMENTS as HISTORY
from atspi_unicode import ANNOUNCEMENTS as UNICODE


def signal(pcm):
    if len(pcm) % 2:
        raise ValueError("Muestra PCM incompleta")
    samples = [value for value, in iter_unpack("<h", pcm)]
    # Excluir silencio, un impulso aislado y un nivel constante.
    if sum(value > 0 for value in samples) < 100 or sum(value < 0 for value in samples) < 100:
        raise ValueError("Sin señal de voz suficiente")
    return dict(samples=len(samples), peak=max(map(abs, samples)))


def utterances(log, pcm):
    offset = 0
    blocks = re.split(r"speechd: +Desired output module is ", log)
    if "ALSA: Sent " in blocks[0]:
        raise ValueError("Audio sin módulo identificado")
    for block in blocks[1:]:
        size = sum(map(int, re.findall(r"ALSA: Sent (\d+) of ", block)))
        end = offset + size
        # La lectura de una línea puede incluir su salto dentro de <speak>.
        commands = re.findall(
            r"Command sent to output module: \|(<speak>.*?</speak>|[^\n]+?)\| \(0\)", block, re.S
        )
        if not block.startswith("espeak-ng\n") or len(commands) != 1 or size % 2:
            raise ValueError("Se esperaba una intervención de eSpeak NG")
        text = re.sub(r"<[^>]+>", "", commands[0])
        yield text, block, pcm[offset:end]
        offset = end
    if offset != len(pcm):
        raise ValueError("Los bytes de ALSA y la captura difieren")


def complete(text, block, audio):
    for setting in ("sample format to S16_LE", "sample rate to 22050", "channel count to 1"):
        if f"ALSA: Setting {setting}\n" not in block:
            raise ValueError(f"Configuración ALSA inesperada en {text}")
    if ("playback thread reporting end." not in block
            or "playback thread detected stop." in block):
        raise ValueError(f"Lectura interrumpida de {text}")
    return dict(message=text, **signal(audio))


def analyze(log, pcm, *, mode="files"):
    expected = {"cycle": CYCLE, "history": HISTORY, "unicode": UNICODE}.get(mode, ANNOUNCEMENTS)
    started = mode not in ("history", "cycle")
    records = []
    for text, block, audio in utterances(log, pcm):
        # Para crear el historial antes de la prueba también hay que abrir ambas rutas.
        if text == expected[0]:
            started = True
        if mode == "unicode":
            if text.startswith("Editor de texto ") or text in expected:
                records.append(complete(text, block, audio))
        elif started and ("/nota.txt" in text or EMPTY in text):
            records.append(complete(text, block, audio))
    if [item["message"] for item in records] != expected:
        raise ValueError("Secuencia de anuncios incompleta o incorrecta")
    return records


if __name__ == "__main__":
    root = Path(sys.argv[1])
    log = (root / "log/speech-dispatcher.log").read_text("utf8")
    pcm = (root / "voice.raw").read_bytes()
    print(json.dumps(analyze(log, pcm, mode=os.getenv("VRS_FILES")), indent=2))
