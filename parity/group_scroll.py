"""Estabilidad del texto de la segunda vista de P05 a 1280 × 800 en Linux."""

import argparse
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path

from PIL import Image, ImageChops

# Coordenadas del texto, sin cursor ni minimapa. En egui la primera fila
# visible es la 133, mientras que Code y Qt empiezan en la 132.
ORIGINS = {"code": (738, 132), "qt": (738, 132), "egui": (902, 133)}
TOP, BOTTOM = 90, 617


def crop(path, x):
    with Image.open(path) as image:
        if image.size != (1280, 800):
            raise ValueError("Perfil distinto de 1280 × 800")
        return image.convert("RGB").crop((x, TOP, x + 74, BOTTOM))


def measure(folder, name):
    x, first = ORIGINS[name]
    before, after = (crop(folder / f"{step}.png", x) for step in ("jump", "edited"))
    # La coincidencia resaltada por Code cambia al perder el foco.
    # Permitir solo esa banda y exigir que se conserve el resto del texto.
    changes = ImageChops.difference(before, after).getbbox()
    if changes and (name != "code" or changes[1] + TOP < 429 or changes[3] + TOP > 448
                    or changes[2] > 23):
        raise ValueError("Cambió el texto que permanecía visible")
    gray = after.convert("L")

    def ink(y):
        return gray.crop((0, y, gray.width, y + 1)).getextrema()[1] >= 140

    bands = []
    for visible, rows in groupby(range(gray.height), ink):
        if visible:
            ys = list(rows)
            bands.append((TOP + ys[0], TOP + ys[-1]))
    if len(bands) != 28 or any(b[1] - a[1] != 19 for a, b in zip(bands, bands[1:])):
        raise ValueError("La franja no contiene las 28 filas del perfil")
    return dict(first=first, row150=list(bands[150 - first]),
                jump=sha256(before.tobytes()).hexdigest(), edited=sha256(after.tobytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("editor", choices=ORIGINS)
    parser.add_argument("folder", type=Path, help="Carpeta P05 de la captura sin sondas de selección")
    args = parser.parse_args()
    observed = measure(args.folder, args.editor)
    print(json.dumps(observed))
    reference = Path(__file__).parent / "phase76g/groups/scroll.json"
    if observed != json.loads(reference.read_bytes())["xcb"][args.editor]:
        parser.error("La franja ya no coincide con el perfil calibrado. Revisar la primera línea visible.")
