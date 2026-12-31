"""Mide P06 al abrir los atajos, sin realinear el diálogo ni ocultar el fondo."""

import csv
from itertools import combinations
from pathlib import Path
import sys

from PIL import Image, ImageChops

BASE = Path(__file__).resolve().parent
DIALOG = (128, 94, 1152, 706)
SIZE = (1280, 800)


def capture(profile):
    with Image.open(profile / "P06" / "chord.png") as image:
        if image.size != SIZE:
            raise ValueError("P06 requiere el perfil de 1280 × 800")
        return image.convert("RGB")


def counts(a, b):
    r, g, blue = ImageChops.difference(a, b).split()
    delta = ImageChops.lighter(r, ImageChops.lighter(g, blue))

    def region(crop):
        pixels = crop.width * crop.height
        return pixels, pixels - crop.histogram()[0]

    window = region(delta)
    dialog = region(delta.crop(DIALOG))
    return {
        "window": window,
        "dialog": dialog,
        "outside": tuple(w - d for w, d in zip(window, dialog)),
        "table": region(delta.crop((156, 180, 1151, 705))),
    }


def measure(before, after, *, wayland=False):
    root = BASE / "phase76g/sway" if wayland else BASE / "linux"
    refs = [capture(root / f"ref{n}") for n in range(1, 4)]
    controls = [counts(a, b) for a, b in combinations(refs, 2)]
    for name, folder in (("before", before), ("after", after)):
        frame = capture(folder)
        for n, ref in enumerate(refs, 1):
            for area, (total, changed) in counts(frame, ref).items():
                noise = max(pair[area][1] for pair in controls)
                yield name, n, area, total, changed, round(
                    100 * changed / total, 5
                ), round(100 * noise / total, 5)


def report(before, after, stream, *, wayland=False):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "version",
            "reference",
            "region",
            "pixels",
            "changed",
            "different_pct",
            "noise_max_pct",
        ]
    )
    writer.writerows(measure(before, after, wayland=wayland))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--wayland", action="store_true", help="Comparar con las referencias de Sway")
    args = parser.parse_args()
    report(args.before, args.after, sys.stdout, wayland=args.wayland)
