"""P04 y P05. Diferencia de píxeles del selector y la apertura lateral."""

import argparse
import csv
from itertools import combinations
from pathlib import Path
import sys

from PIL import Image

from compare import difference, read
from quick_files import PATH_QUERIES, validate
import middle_close
import palette_shortcut
import quick_cycle
import quick_forget
import quick_location
import quick_side
import tab_hover
import tab_keys
import tab_labels
import tab_order
import secondary as secondary_bar

# Rectángulos del perfil de referencia. Coordenadas derechas e inferiores exclusivas.
BOXES = {
    "filter-0": (340, 6, 942, 121),
    "third": (340, 6, 942, 121),
    **{f"filter-{i}": (340, 6, 942, 77) for i in range(1, len(PATH_QUERIES))},
}
CYCLE_BOXES = {
    "query3": (340, 6, 942, 121),
    **{f"held{i}": (340, 6, 942, 121)
       for i, (_, count, _, _) in enumerate(quick_cycle.CASES) if count},
}
PALETTE_BOXES = {
    f"{step}-{i}": box
    for i in range(len(palette_shortcut.CASES))
    for step, box in (("palette", (340, 6, 942, 77)), ("keyboard", (128, 94, 1152, 242)),
                      ("back", (0, 35, 980, 768)))
}
LOCATION_BOXES = {
    **{f"filter-{i}": (340, 6, 942, 77) for i in range(len(quick_location.CASES))},
    **{f"opened-{i}": (352, 35, 980, 768) for i in range(len(quick_location.CASES))},
}
SIDE_BOXES = {
    **{f"filter-{step}": (340, 6, 942, 77) for step in ("initial", "shortcut", "button")},
    **{step: (352, 35, 980, 768) for step in quick_side.EXPECTED},
}


def region(root, step, box):
    with Image.open(root / f"{step}.png") as image:
        if image.size != (1280, 800):
            raise ValueError(f"Dimensiones incorrectas en {root}/{step}")
        return image.convert("RGB").crop(box)


def measure(before, after, controls, *, side=False, location=False, palette=False, cycle=False,
            forget=False, middle=False, tabs=False, order=False, keys=False, hover=False, secondary=False):
    initial = read(after / "initial.json")
    for folder in (before, after, *controls):
        if read(folder / "initial.json") != initial:
            raise ValueError(f"Proyecto distinto en {folder}")
    if secondary:
        boxes = {step: (980, 35, 1280, 768) for step in secondary_bar.STEPS}
        check = secondary_bar.validate
    elif hover:
        boxes = {step: (352, 35, 616, 67) for step in tab_hover.STEPS}
        check = tab_hover.validate
    elif keys:
        boxes = {step: (352, 35, 980, 67) for step, _, _ in tab_keys.STEPS}
        check = tab_keys.validate
    elif tabs or order:
        probe = tab_order if order else tab_labels
        boxes = {step: (352, 35, 980, 67) for step in probe.STEPS}
        check = probe.validate
    elif middle:
        boxes = {step: (352, 35, 980, 67) for step, _, _ in middle_close.EXPECTED}
        check = middle_close.validate
    elif forget:
        boxes = {name: (340, 6, 942, 55 + 22 * count)
                 for name, (count, _) in quick_forget.LISTS.items()}
        check = quick_forget.validate
    elif cycle:
        boxes, check = CYCLE_BOXES, quick_cycle.validate
    elif palette:
        boxes, check = PALETTE_BOXES, palette_shortcut.validate
    elif location:
        boxes, check = LOCATION_BOXES, quick_location.validate
    elif side:
        boxes, check = SIDE_BOXES, quick_side.validate
    else:
        boxes, check = BOXES, lambda states: validate(states, PATH_QUERIES)
    for folder in (after, *controls):
        check(read(folder / "states.json"))
    for step, box in boxes.items():
        old, new, *refs = [region(folder, step, box) for folder in (before, after, *controls)]
        if hover:
            for strip in (new, *refs):
                tab_hover.check_indicator(step, strip)
        noise = max(difference(a, b) for a, b in combinations(refs, 2))
        yield step, difference(old, refs[0]), difference(new, refs[0]), noise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("controls", type=Path, nargs=3)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--secondary", action="store_true", help="Medir la barra lateral secundaria")
    mode.add_argument("--tab-hover", action="store_true", help="Medir los botones al pasar por las pestañas")
    mode.add_argument("--tab-keys", action="store_true", help="Medir los saltos entre pestañas")
    mode.add_argument("--tab-order", action="store_true", help="Medir el orden de las pestañas")
    mode.add_argument("--tabs", action="store_true", help="Medir los nombres de las pestañas")
    mode.add_argument("--middle", action="store_true", help="Medir las pestañas al cerrar con el botón central")
    mode.add_argument("--forget", action="store_true", help="Quitar archivos de recientes")
    mode.add_argument("--cycle", action="store_true", help="Medir el recorrido de recientes")
    mode.add_argument("--palette", action="store_true", help="Medir la consulta de atajos")
    mode.add_argument("--location", action="store_true", help="Medir la apertura en una posición")
    mode.add_argument("--side", action="store_true", help="Medir la apertura lateral")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["state", "before_pct", "after_pct", "noise_pct"])
    writer.writerows(measure(args.before, args.after, args.controls, side=args.side,
                             location=args.location, palette=args.palette, cycle=args.cycle,
                             forget=args.forget, middle=args.middle, tabs=args.tabs,
                             secondary=args.secondary, order=args.tab_order, keys=args.tab_keys,
                             hover=args.tab_hover))


if __name__ == "__main__":
    main()
