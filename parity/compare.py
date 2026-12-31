"""Compara capturas RGB y trazas sin inferir aprobaciones del parecido visual."""

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from PIL import Image, ImageChops


def read(path):
    return json.loads(path.read_text("utf8"))


def check_displays(*roots):
    """Los perfiles históricos de Xvfb carecen de compositor anidado."""
    profiles = []
    for root in roots:
        path = root / "meta.json"
        metadata = read(path) if path.is_file() else {}
        profiles.append((metadata.get("compositor"), metadata.get("config")))
    if any(item != profiles[0] for item in profiles[1:]):
        raise ValueError("Compositor o configuración de pantalla distintos")


def changed_pixels(diff):
    """Contar cada píxel RGB una vez si difiere cualquiera de sus canales."""
    r, g, b = diff.split()
    return sum(ImageChops.lighter(ImageChops.lighter(r, g), b).histogram()[1:])


def difference(a, b, output=None):
    if a.size != b.size:
        return "size"
    diff = ImageChops.difference(a, b)
    if output:
        diff.save(output)
    unchanged = a.width * a.height - changed_pixels(diff)
    return round(100 * (1 - unchanged / (a.width * a.height)), 5)


def document(record):
    title = record["title"]
    name = title.removeprefix("* ").removeprefix("● ").split(" - ")[0].split(" — ")[0]
    return (name if name.endswith(".txt") else None, title.startswith(("● ", "* ")))


def events(record):
    result = []
    for command in record["inputs"]:
        args = command.copy()
        if args[0] == "windowsize":
            args[1] = "window"
        result.append(args)
    return result


def trace(folder):
    rows = read(folder / "trace.json")
    indexed = {r["step"]: r for r in rows}
    if (
        not rows
        or len(rows) != len(indexed)
        or any(
            not s.isidentifier() and not s.replace("-", "").isalnum() for s in indexed
        )
    ):
        raise ValueError(folder)
    return indexed


def compare(out, case, folders):
    starts = [read(f / "initial.json") for f in folders]
    if any(s != starts[0] for s in starts):
        raise ValueError(f"{case}: proyectos distintos")
    traces = list(map(trace, folders))
    order = list(traces[1])
    if any(list(t) != order for t in traces[2:]):
        raise ValueError(f"{case}: secuencias de referencia distintas")
    out.mkdir()
    for step in order + [s for s in traces[0] if s not in order]:
        if not all(step in t for t in traces):
            yield [case, step, "missing", "", "", ""]
            continue
        records = [t[step] for t in traces]
        actual, ref, *others = records
        images = []
        for folder in folders:
            with Image.open(folder / (step + ".png")) as im:
                images.append(im.convert("RGB"))
        delta = difference(images[0], images[1], out / (step + ".png"))
        noise = [difference(a, b) for a, b in combinations(images[1:], 2)]
        keys = ("focus", "clipboard", "files")
        changes = [k for k in keys if actual[k] != ref[k]]
        if document(actual) != document(ref):
            changes.append("document")
        if events(actual) != events(ref):
            changes.append("inputs")
        unstable = [k for k in (*keys, "title") if any(r[k] != ref[k] for r in others)]
        if any(events(r) != events(ref) for r in others):
            unstable.append("inputs")
        yield [
            case,
            step,
            delta,
            "size" if "size" in noise else max(noise),
            " ".join(changes),
            " ".join(unstable),
        ]


def report(out, roots, only=None):
    cases = [sorted(p.name for p in d.glob("P[0-9][0-9]") if p.is_dir()) for d in roots]
    if only is not None:
        cases = [[only] if only in available else [] for available in cases]
    if not cases[0] or any(c != cases[0] for c in cases):
        raise ValueError("Casos ausentes")
    check_displays(*roots)
    meta = [read(d / "meta.json") for d in roots]
    if len({m["platform"] for m in meta}) != 1 or any(
        any(m.get(k) != meta[1].get(k) for k in ("binary", "builtin", "font"))
        for m in meta[2:]
    ):
        raise ValueError("Plataformas o binarios de referencia distintos")
    out.mkdir(parents=True)
    with (out / "results.csv").open("w", newline="", encoding="utf8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            ["case", "step", "different_pct", "noise_max_pct", "changed", "unstable"]
        )
        for case in cases[0]:
            writer.writerows(compare(out / case, case, [d / case for d in roots]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("vrs", type=Path)
    parser.add_argument("references", type=Path, nargs=3)
    parser.add_argument("--case", help="Comparar solo un caso presente en las cuatro carpetas")
    args = parser.parse_args()
    report(args.output, [args.vrs, *args.references], args.case)
