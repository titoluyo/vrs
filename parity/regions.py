"""Regiones de los perfiles de Linux fijadas sobre la referencia. No alinear ni enmascarar."""

import argparse
import csv
from itertools import combinations
from pathlib import Path

from PIL import Image

from compare import check_displays, difference, trace


def boxes(case, step, size):
    width, height = size
    if case == "P01" and step in ("820", "1440", "1280"):
        expected = {"820": (820, 600), "1440": (1440, 960), "1280": (1280, 800)}
        if size != expected[step]:
            raise ValueError("Dimensiones tras redimensionar")
        left = 304
    else:
        if size != (1280, 800):
            raise ValueError("Dimensiones de los perfiles de Linux")
        left = 52 if (case, step) == ("P01", "hidden") else 352
    right = width - 300
    bottom = height - 32
    end = 506 if (case, step) == ("P01", "panel") else bottom
    regions = {
        "title": (0, 0, width, 35),
        "activity": (0, 35, 48, bottom),
        "sidebar": (48, 35, left, bottom),
        "tabs": (left, 35, right, 90),
        "editor": (left, 90, right, end),
        "secondary": (right, 35, width, bottom),
        "status": (0, bottom, width, height),
    }
    if end < bottom:
        regions["panel"] = left, end, right, bottom
    if (case, step) == ("P03", "held"):
        regions["switcher"] = 340, 6, 942, 90
        # Tres filas de la referencia. Incluir el borde de la selección.
        for name, top in (("first", 11), ("selected", 33), ("last", 55)):
            regions[f"switcher-{name}"] = 347, top, 935, top + 22
    return regions


def measure(candidate, references):
    check_displays(candidate, *references)
    for path in sorted(candidate.glob("P[0-9][0-9]")):
        case = path.name
        for step in trace(path):
            images = []
            for root in (candidate, *references):
                with Image.open(root / case / (step + ".png")) as image:
                    images.append(image.convert("RGB"))
            size = images[1].size
            if any(im.size != size for im in images):
                raise ValueError(f"{case}/{step} cambió de tamaño")
            for name, region in boxes(case, step, size).items():
                actual, *refs = (im.crop(region) for im in images)
                noise = max(difference(a, b) for a, b in combinations(refs, 2))
                yield case, step, name, *region, difference(actual, refs[0]), noise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("references", type=Path, nargs=3)
    args = parser.parse_args()
    with args.output.open("x", newline="", encoding="utf8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["case", "step", "region", "x0", "y0", "x1", "y1",
                         "different_pct", "noise_max_pct"])
        writer.writerows(measure(args.candidate, args.references))
