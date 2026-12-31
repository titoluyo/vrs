"""Compara la columna de unidades en P01/A de Linux a 1280 × 800."""

import argparse
from pathlib import Path

from PIL import Image, ImageChops

from compare import changed_pixels


def measure(profile):
    with Image.open(profile / "P01" / "A.png") as capture:
        if capture.size != (1280, 800):
            raise ValueError("Se necesita el perfil de 1280 × 800 a escala 1")
        frame = capture.convert("RGB")

    def units(row):
        top = 90 + 19 * (row - 1)
        return frame.crop((389, top, 398, top + 19))

    # Evitar la línea activa y comprobar que no estamos midiendo una zona vacía.
    digits = [units(row) for row in range(2, 10)]
    distinct = {image.tobytes() for image in digits}
    if len(distinct) != len(digits) or any(len(image.getcolors()) == 1 for image in digits):
        raise ValueError("No se distinguen las ocho cifras de P01/A")
    return [
        changed_pixels(ImageChops.difference(image, units(row + 10)))
        for row, image in enumerate(digits, 2)
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    differences = measure(parser.parse_args().profile)
    print("Píxeles distintos en las unidades de 2…9 frente a 12…19", differences)
    raise SystemExit(int(any(differences)))
