"""Validar los guardados de los tres editores y mostrar las muestras, sin promediarlas."""

import argparse
import hashlib
import json
from math import isfinite
from pathlib import Path
import re
from statistics import median

from process_metrics import document
from reference_archive import ARCHIVES


def check_records(records, width=128, kib=100, rotation=0):
    editors = ["egui", "code", "qt"]
    if [r["editor"] for r in records] != editors[rotation:] + editors[:rotation]:
        raise ValueError("Falta un editor o se alteró el orden")
    if len({r["binary"] for r in records}) != 3 or not all(
        re.fullmatch("[0-9a-f]{64}", r["binary"]) for r in records
    ):
        raise ValueError("Binarios duplicados o sin identificar")
    if len({r["qpa"] for r in records}) != 1:
        raise ValueError("Se mezclaron escritorios")
    expected = hashlib.sha256(b"z" + document(width, kib)).hexdigest()
    for record in records:
        if [r["profile"] for r in record["rows"]] != ["new", "reuse"]:
            raise ValueError("Falta el control de perfil")
        for row in record["rows"]:
            if row["final"] != expected:
                raise ValueError("El contenido final no corresponde al piloto")
            times = [row[key] for key in ("ready_ms", "first_save_ms", "gap_ms")]
            saves = row["saves_ms"]
            if (len(saves) != 3
                    or not all(type(t) in (int, float) and isfinite(t) and t > 0 for t in times)
                    or not all(type(t) in (int, float) and isfinite(t) and t >= 0 for t in saves)):
                raise ValueError("Duración incorrecta o serie incompleta")
            for field in ("selection_attempts", "repeat_attempts"):
                if field in row and (type(row[field]) is not int or row[field] not in (1, 2, 3)):
                    raise ValueError("Cantidad de selecciones incorrecta")
            if "dirty_ms" in row:
                dirty = row["dirty_ms"]
                if len(dirty) != 3 or not all(type(t) in (int, float) and 0 < t <= total
                                              for t, total in zip(dirty, saves)):
                    raise ValueError("El indicador de cambios debe preceder al guardado")
            if row["first_save_ms"] < row["ready_ms"] + row["saves_ms"][0] + 999:
                raise ValueError("Falta la estabilización antes del primer guardado")
            cpu = row["idle_pct"]
            if (type(cpu) not in (int, float) or not isfinite(cpu) or cpu < 0
                    or type(row["peak_kib"]) is not int or row["peak_kib"] <= 0
                    or type(row["samples"]) is not int or row["samples"] < 2):
                raise ValueError("Medición incompleta del árbol de procesos")


def package_target(job):
    runner, = job["labels"]
    qpa, arch, target = {
        "windows-11-arm": ("windows", "x86_64", "win32-x64-archive"),
        "windows-latest": ("windows", "x86_64", "win32-x64-archive"),
        "macos-15": ("cocoa", "arm64", "darwin-arm64"),
        "macos-15-intel": ("cocoa", "x86_64", "darwin"),
    }[runner]
    if job["conclusion"] != "success" or not re.fullmatch("[0-9a-f]{64}", job["index"]):
        raise ValueError("Falta la verificación del paquete")
    for r in job["records"]:
        if (r["qpa"] != qpa or r["arch"] != arch
                or r["index"] != job["index"] or r["isolated_desktop"] is not (runner == "windows-11-arm")):
            raise ValueError("El trabajo no corresponde al destino o al par verificado")
    return runner, qpa, target


def verify_job(job):
    runner, qpa, target = package_target(job)
    for r in job["records"]:
        if r["reference"] != ARCHIVES[target]["sha256"]:
            raise ValueError("No corresponde al archivo de referencia")
        for row in r["rows"]:
            if qpa == "cocoa" and not {"selection_attempts", "repeat_attempts"} <= row.keys():
                raise ValueError("Falta comprobar la estabilidad de la selección en macOS")
            if r["editor"] == "code":
                if qpa == "cocoa" and "dirty_ms" not in row:
                    raise ValueError("Falta la señal de edición de la referencia en macOS")
                if runner == "windows-11-arm" and type(row.get("focused_at_close")) is not bool:
                    raise ValueError("Falta el estado de foco de la referencia en Windows 11")


def check_rounds(data):
    width, kib = data["width"], data["kib"]
    if width not in (128, 65536) or kib not in (100, 1024, 10240) or len(data["rounds"]) != 3:
        raise ValueError("Documento o cantidad de rondas incorrectos")
    for i, records in enumerate(data["rounds"]):
        check_records(records, width, kib, i)
        protocols = {("dirty_ms" in row, "selection_attempts" in row)
                     for r in records for row in r["rows"]}
        if len(protocols) != 1:
            raise ValueError("Se mezclaron protocolos de entrada")
        packages = {r["editor"]: (r["binary"], r["qpa"], protocols) for r in records}
        if i == 0:
            first = packages
        elif packages != first:
            raise ValueError("Se cambió de ejecutable, escritorio o protocolo entre rondas")


def samples_for(rounds, editor, profile):
    return [row for records in rounds for r in records if r["editor"] == editor
            for row in r["rows"] if row["profile"] == profile]


def ranges(rounds):
    yield "editor perfil primer_guardado_ms(min mediana máx) RSS_MiB(min mediana máx)"
    for item in rounds[0]:
        editor = item["editor"]
        for profile in ("new", "reuse"):
            rows = samples_for(rounds, editor, profile)
            values = []
            for samples in ([r["first_save_ms"] for r in rows], [r["peak_kib"] / 1024 for r in rows]):
                values.extend(f"{value:.2f}" for value in (min(samples), median(samples), max(samples)))
            yield " ".join((editor, profile, *values))


def regressions(rounds):
    """Avisar solo si las tres muestras de Qt superan el máximo de egui."""
    for profile in ("new", "reuse"):
        observations = {}
        for editor in ("egui", "qt"):
            rows = samples_for(rounds, editor, profile)
            observations[editor] = [(r["first_save_ms"], r["peak_kib"], r["idle_pct"], *r["saves_ms"])
                                    for r in rows]
        labels = ("primer_guardado_ms", "RSS_KiB", "CPU_%", "insertar_ms", "borrar_ms", "reinsertar_ms")
        for label, control, qt in zip(labels, zip(*observations["egui"]), zip(*observations["qt"]), strict=True):
            if (label == "CPU_%" or min(*qt, *control) > 0) and min(qt) > max(control):
                yield f"Revisar {profile} {label} · mínimo Qt {min(qt)} > máximo egui {max(control)}"


def report(data):
    if isinstance(data, dict) and set(data) == {"rounds", "width", "kib"}:
        check_rounds(data)
        for i, records in enumerate(data["rounds"], 1):
            yield f'Ronda {i} · {data["kib"]} KiB · líneas de {data["width"]} bytes'
            yield from table(records)
        yield from ranges(data["rounds"])
        yield from regressions(data["rounds"])
        return
    if isinstance(data, dict):
        verify_job(data)
        data = data["records"]
    check_records(data)
    yield from table(data)


def table(data):
    yield "editor perfil ventana_ms primer_guardado_ms insertar_ms borrar_ms reinsertar_ms CPU_% RSS_MiB intervalo_ms"
    for item in data:
        for row in item["rows"]:
            yield " ".join(map(str, (item["editor"], row["profile"], row["ready_ms"], row["first_save_ms"],
                                     *(t or "sin_resolver" for t in row["saves_ms"]), row["idle_pct"], round(row["peak_kib"] / 1024, 2),
                                     row["gap_ms"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    args = parser.parse_args()
    try:
        print(*report(json.loads(args.data.read_bytes())), sep="\n")
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.error(str(error))
