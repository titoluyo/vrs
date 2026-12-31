"""Cotejar dos informes guiados de recuperación sin abrir los paquetes ni ejecutar editores."""

import argparse
import hashlib
import json
from pathlib import Path
import re

from check_install import MODULES
from native_cases import IME_CHECKS
from native_conflict import writer_steps
from native_recovery import backend, instructions, recovery_cases, rollback_info, validate_host
from smoke_install import check_abi, validate_runtime


def fingerprint(value, length=64):
    if not isinstance(value, str) or not re.fullmatch(f"[0-9a-f]{{{length}}}", value):
        raise ValueError(f"Se esperaba una huella de {length} dígitos hexadecimales")
    return value


def check_diagnostic(diagnostic):
    system = diagnostic["system"]
    qpa = diagnostic["qpa"]
    linux = qpa if system == "Linux" else None
    if system not in ("Linux", "Darwin", "Windows") or qpa != backend(system, linux):
        raise ValueError("Sistema o plataforma de Qt inesperados")
    if type(diagnostic["exit_code"]) is not int or diagnostic["exit_code"] != 0:
        raise ValueError("El diagnóstico no terminó correctamente")
    runtime = diagnostic["runtime"]
    validate_runtime(runtime, qpa)
    check_abi(runtime, system)
    validate_host(diagnostic, None)
    modules = diagnostic["modules"]
    required = set() if system == "Linux" else {*MODULES, "platform"}
    if not isinstance(modules, dict) or set(modules) != required:
        raise ValueError("Inventario de módulos de Qt incompleto")
    for checksum in modules.values():
        fingerprint(checksum)
    return system


def session_details(session, system, qpa):
    """Mostrar solo indicios conocidos, sin identificar la máquina ni asumir hardware físico."""
    flags = ["ssh"]
    context = {}
    if system == "Linux":
        kind = session["session_type"]
        if kind not in ("x11", "wayland", "tty", "unknown"):
            raise ValueError("Tipo de sesión XDG desconocido")
        context["session_type"] = kind
        flags.extend(("x_display", "wayland_display"))
        if not session["x_display" if qpa == "xcb" else "wayland_display"]:
            raise ValueError("Falta la pantalla necesaria para el perfil")
    elif system == "Windows":
        flags.append("rdp")
    for key in flags:
        if not isinstance(session[key], bool):
            raise ValueError(f"Indicador de sesión inválido · {key}")
        context[key] = session[key]
    return context


def check_steps(report, system, cases):
    for name, (previous, steps) in cases.items():
        records = report[name]
        if len(records) != len(steps):
            raise ValueError(f"Recorrido incompleto · {name}")
        for i, (record, (product, keys, saved)) in enumerate(zip(records, steps, strict=True), 1):
            expected = dict(product=product, instructions=instructions(system, keys), exit_code=0,
                            before=hashlib.sha256(previous.encode()).hexdigest(),
                            after=hashlib.sha256(saved.encode()).hexdigest(), bytes=len(saved.encode()))
            if name == "ime" and product == "vrs-qt":
                observation = record.get("observation")
                if (not isinstance(observation, dict) or observation.get("confirmed") is not True
                        or not isinstance(observation.get("terminal"), bool)):
                    raise ValueError(f"Falta la confirmación del IME en el paso {i}")
                expected["observation"] = dict(prompt=IME_CHECKS[i - 1], confirmed=True,
                                               terminal=observation["terminal"])
            if name == "recovery" and i == 1 and "conflict" in record:
                attempt = record["conflict"]
                if not isinstance(attempt["terminal"], bool) or attempt["confirmed"] is not True:
                    raise ValueError("Falta confirmar el conflicto durante la recuperación")
                external = hashlib.sha256(("r" + previous).encode()).hexdigest()
                expected["conflict"] = dict(
                    writer="vrs-desktop", instructions=writer_steps(system), written=external,
                    blocked=external, restored=expected["before"], confirmed=True,
                    terminal=attempt["terminal"],
                )
            if record != expected or type(record["exit_code"]) is not int:
                raise ValueError(f"Resultado inesperado en {name} · paso {i}")
            previous = saved


def compare(control, trial):
    if "rollback" in control or "rollback" not in trial:
        raise ValueError("Indica primero el control y después el ensayo con egui anterior")
    if control["mode"] != "guided" or trial["mode"] != "guided":
        raise ValueError("Se requieren dos informes guiados")
    for key in ("index", "revision", "diagnostic", "session"):
        if control[key] != trial[key]:
            raise ValueError(f"Difieren los informes en {key}")
    diagnostic = control["diagnostic"]
    system = check_diagnostic(diagnostic)
    context = session_details(control["session"], system, diagnostic["qpa"])
    revision = fingerprint(control["revision"], 40)
    index = fingerprint(control["index"])
    qt = fingerprint(diagnostic["binary"])
    rollback = trial["rollback"]
    prior = fingerprint(rollback["revisions"]["vrs-desktop"], 40)
    prior_index = fingerprint(rollback["previous_index_sha256"])
    if index == prior_index:
        raise ValueError("Los dos índices son idénticos")
    if system == "Linux":
        for key in ("archive", "source_sha256"):
            current = fingerprint(control[key])
            if current != trial[key] or current == fingerprint(rollback["previous_" + key]):
                raise ValueError(f"Paquetes incompatibles en {key}")
    cases = recovery_cases("words" in control, full_input="tabs" in control,
                           ime="ime" in control, clipboard="clipboard" in control)
    known = set(recovery_cases(True, full_input=True, ime=True, clipboard=True))
    for report in (control, trial):
        if known.intersection(report) != cases.keys():
            raise ValueError("Ambos ensayos deben incluir los mismos recorridos completos")
    desktops = []
    for report in (control, trial):
        binaries = report["binaries"]
        desktop = fingerprint(binaries["vrs-desktop"])
        if binaries["vrs-qt"] != qt or desktop == qt:
            raise ValueError("Binarios incompatibles con el diagnóstico de Qt")
        desktops.append(desktop)
        check_steps(report, system, cases)
    if control.get("ime") != trial.get("ime"):
        raise ValueError("Difieren las observaciones del IME")
    conflict = trial["recovery"][0].get("conflict")
    if control["recovery"][0].get("conflict") != conflict:
        raise ValueError("Difieren los ensayos de conflicto")
    selection = rollback_info(revision, prior, *desktops, prior_index)
    if selection["revisions"] != rollback["revisions"]:
        raise ValueError("Selección de editores inesperada")
    result = dict(system=system, qpa=diagnostic["qpa"], arch=diagnostic["runtime"]["qt_arch"],
                  session=context, qt_revision=revision, egui_previous=prior,
                  conflict=None if conflict is None else {"terminal": conflict["terminal"]},
                  saved_bytes={case: [step["bytes"] for step in trial[case]] for case in cases})
    if "ime" in cases:
        result["ime"] = dict(terminal=all(step["observation"]["terminal"] for step in trial["ime"]
                                          if step["product"] == "vrs-qt"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path, help="report.json con ambos editores de la misma revisión")
    parser.add_argument("trial", type=Path, help="report.json del ensayo con --fallback")
    args = parser.parse_args()
    try:
        result = compare(json.loads(args.control.read_bytes()), json.loads(args.trial.read_bytes()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.error(f"No se pudieron cotejar los informes · {error}")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
