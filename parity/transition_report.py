"""Medianas por perfil, variación observada en egui y extremos de Qt."""

import argparse
from collections import defaultdict
import json
from math import ceil, isfinite
from pathlib import Path
from statistics import median

from sway_session import CONFIG
from transition import APPS, CASES, schedule

PROFILES = ("new", "reuse")
METRICS = ("edición", "p50", "p95", "AvPág", "CPU", "RSS")


def check(rows):
    expected = [(*key, profile) for key in schedule() for profile in PROFILES]
    check_rows(rows, expected)


def check_rows(rows, expected):
    fields = ("round", "width", "kib", "theme", "app", "profile")
    if [tuple(row[name] for name in fields) for row in rows] != expected:
        raise ValueError("Serie incompleta, duplicada o en otro orden")
    for row in rows:
        page = row["page_ms"]
        if (page is not None) != (row["kib"] * 1024 // row["width"] > 40):
            raise ValueError("Muestra de desplazamiento incoherente")
        times = [row["edit_ms"], row["rss_kib"], *row["samples_ms"]]
        if page is not None:
            times.append(page)
        if (
            len(row["samples_ms"]) != 20
            or not all(type(v) in (int, float) and isfinite(v) and v > 0 for v in times)
            or type(row["cpu_pct"]) not in (int, float)
            or not isfinite(row["cpu_pct"])
            or row["cpu_pct"] < 0
        ):
            raise ValueError("Métrica inválida")


def collect(directory):
    metadata = json.loads((directory / "metadata.json").read_text("utf8"))
    display_profile(metadata)
    rows = []
    for key in schedule():
        path = directory / ("-".join(map(str, key)) + ".json")
        rows.extend(json.loads(path.read_text("utf8")))
    check(rows)
    return dict(metadata=metadata, rows=rows)


def metrics(rows):
    keys = sorted(ms for row in rows for ms in row["samples_ms"])

    def central(name):
        return median(row[name] for row in rows)

    return (
        central("edit_ms"),
        median(keys),
        keys[ceil(0.95 * len(keys)) - 1],
        central("page_ms") if rows[0]["page_ms"] is not None else None,
        central("cpu_pct"),
        central("rss_kib") / 1024,
    )


def compare(control, candidate):
    # Intervalo por métrica de cada proceso. CPU puede ser cero.
    reference = list(zip(*(metrics([row]) for row in control), strict=True))
    measured = list(zip(*(metrics([row]) for row in candidate), strict=True))
    for name, base, qt in zip(METRICS, reference, measured, strict=True):
        if base[0] is not None:
            yield name, min(base), max(base), min(qt) > max(base)


def format_number(value):
    return "—" if value is None else f"{value:.2f}".replace(".", ",")


def display_profile(metadata):
    if metadata.get("pilot") is not None:
        raise ValueError("Una prueba piloto no cubre la matriz")
    return compositor_name(metadata)


def compositor_name(metadata):
    if not {"compositor", "config", "sway"}.intersection(metadata):
        return "Xvfb"
    if (
        not metadata.get("compositor", "").startswith("sway version ")
        or metadata.get("config") != CONFIG
        or not metadata.get("sway")
    ):
        raise ValueError("Perfil de Wayland incompleto o incompatible")
    return "Wayland con Sway anidado"


def report(rows, metadata=None):
    check(rows)
    index = defaultdict(list)
    for row in rows:
        index[
            row["width"], row["kib"], row["theme"], row["profile"], row["app"]
        ].append(row)
    yield f"# Medición por escenario en {display_profile(metadata or {})}"
    yield ""
    yield "Valores en orden egui / VS Code / Qt. Edición, p50, p95 y AvPág en ms."
    yield "CPU en porcentaje de un núcleo, RSS en MiB. El intervalo corresponde"
    yield "a los tres controles egui. Ver [método y límites](RENDIMIENTO.md)."
    for width in sorted({width for width, _ in CASES}):
        for theme in ("base", "aurora"):
            yield ""
            yield f"## Líneas de {width} bytes · {theme}"
            yield ""
            yield "| KiB | Perfil | Edición | p50 | p95 | AvPág | CPU | RSS |"
            yield "|---:|---|---|---|---|---|---|---|"
            ranges = []
            for w, kib in CASES:
                if w != width:
                    continue
                for profile in PROFILES:
                    egui, code, qt = [
                        index[w, kib, theme, profile, app] for app in APPS
                    ]
                    checks = list(compare(egui, qt))
                    columns = zip(
                        metrics(egui), metrics(code), metrics(qt), strict=True
                    )
                    values = [
                        (
                            " / ".join(map(format_number, col))
                            if col[0] is not None
                            else "—"
                        )
                        for col in columns
                    ]
                    label = "nuevo" if profile == "new" else "reutilizado"
                    prefix = f"| {kib} | {label} | "
                    yield prefix + " | ".join(values) + " |"
                    bounds = {
                        name: f"{format_number(a)}–{format_number(b)}"
                        for name, a, b, _ in checks
                    }
                    flags = ", ".join(name for name, _, _, flag in checks if flag)
                    ranges.append(
                        prefix
                        + " | ".join(bounds.get(name, "—") for name in METRICS)
                        + " | "
                        + (flags or "—")
                        + " |"
                    )
            yield ""
            yield "| KiB | Perfil | Edición | p50 | p95 | AvPág | CPU | RSS | Qt supera siempre el máximo de egui |"
            yield "|---:|---|---|---|---|---|---|---|---|"
            yield from ranges


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("--collect", type=Path)
    args = parser.parse_args()
    if args.collect:
        data = collect(args.collect)
        with args.samples.open("x", encoding="utf8") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
    else:
        data = json.loads(args.samples.read_text("utf8"))
    print(*report(data["rows"], data["metadata"]), sep="\n")
