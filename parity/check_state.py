"""Comprueba las señales registradas. La paridad visual requiere revisión."""
import argparse
from pathlib import Path
from compare import check_displays, document, events, read, trace


def verify_state(candidate, reference, *, qt_groups=False, qt_workbench=False, qt_input=False):
    check_displays(candidate, reference)
    count = 0
    cases = ("P05",) if qt_groups else ("P01", "P02", "P03", "P04", "P05", "P06")
    if qt_workbench:
        cases = ("P01", "P02", "P03", "P05")
    for case in cases:
        folder = candidate / case
        expected = reference / case
        if read(folder / "initial.json") != read(expected / "initial.json"):
            raise ValueError(f"{case}: archivos iniciales distintos")
        actual, baseline = trace(folder), trace(expected)
        if list(actual) != list(baseline):
            raise ValueError(f"{case}: secuencia incompleta o desordenada")
        for step, record in actual.items():
            other = baseline[step]
            if document(record) != document(other):
                raise ValueError(f"{case}/{step}: documento o indicador de cambios")
            for key in ("clipboard", "files", "focus"):
                if record[key] != other[key]:
                    raise ValueError(f"{case}/{step}: {key}")
            # Ajustes documentados de las entradas para los perfiles de Linux.
            expected_events = events(other)
            if qt_input:
                # Desde E, Qt recibe exactamente las entradas de referencia.
                pass
            elif qt_groups and step == "A":
                # El archivo inicial se pasa por la línea de comandos hasta D.
                expected_events = expected_events[1:]
            elif (qt_groups or qt_workbench) and step == "jump":
                # El diálogo nativo recibe el foco en una llamada separada.
                command, = expected_events
                expected_events = [command[:4], command[:3] + command[4:]]
            elif not qt_workbench and (case, step) == ("P02", "pinned"):
                expected_events[0][1] = 382
            elif (case, step) == ("P04", "filtered"):
                expected_events[0][-1] = "explorador"
            elif (case, step) == ("P06", "compose"):
                expected_events[0][-1] = "Escape"
            if events(record) != expected_events:
                raise ValueError(f"{case}/{step}: entradas distintas")
            if not (folder / (step + ".png")).is_file():
                raise ValueError(f"{case}/{step}: falta captura")
            count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("reference", type=Path)
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--qt-groups", action="store_true")
    profile.add_argument("--qt-workbench", action="store_true")
    profile.add_argument("--qt-input", action="store_true")
    args = parser.parse_args()
    print(verify_state(args.candidate, args.reference, qt_groups=args.qt_groups,
                       qt_workbench=args.qt_workbench, qt_input=args.qt_input), "pasos comprobados")
