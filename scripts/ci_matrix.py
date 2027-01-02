"""Elegir las pruebas nativas a partir del evento y el cambio completo de Git."""

import json
import os
import re
import subprocess
from pathlib import Path

STANDARD = ["ubuntu-latest", "windows-latest", "macos-15"]
INTEL = "macos-15-intel"
PLATFORM = re.compile(
    r"(^|/)(Cargo\.(toml|lock)|build\.rs|CMakeLists\.txt|rust-toolchain(\.toml)?)$"
    r"|^(\.cargo/|\.github/|scripts/ci_)"
    r"|macos|darwin|apple|x86_64|intel|\.cmake$|\.(cpp|cc|mm|h|hpp)$",
    re.IGNORECASE,
)


def reason(event, payload, ref):
    if event == "workflow_dispatch" or ref.startswith("refs/tags/"):
        return "Solicitud manual o etiqueta"
    if event == "pull_request":
        pr = payload["pull_request"]
        titles = [pr["title"]]
        revisions = f"{pr['base']['sha']}...{pr['head']['sha']}"
    else:
        titles = [commit["message"] for commit in payload["commits"]]
        revisions = f"{payload['before']}..{payload['after']}"
    if any(re.match(r"^(Fase +[0-9]|\[ci full\])", t, re.I) for t in titles):
        return "Hito o validación completa solicitada"

    # Incluir borrados y ambos nombres de archivos movidos. Ante una base
    # inaccesible (p. ej. un push forzado), conservar la cobertura completa.
    diff = ["git", "diff", "--no-renames", "--name-only", "-z", revisions]
    try:
        paths = subprocess.check_output([*diff, "--"]).decode(errors="replace")
        if any(PLATFORM.search(path) for path in paths.split("\0")):
            return "Dependencias, compilación, plataforma o CI"
        if subprocess.check_output(
            [
                *diff,
                "-Gmacos|darwin|apple|x86_64|target_arch|target_feature",
                "--",
                "*.rs",
            ]
        ):
            return "Código condicional de plataforma"
    except subprocess.CalledProcessError:
        return "No se pudo comparar el intervalo de Git"
    return None


def package_retry(event, payload):
    if event != "workflow_dispatch":
        return None
    inputs = payload.get("inputs", {})
    runner = inputs.get("retry_package", "none")
    if inputs.get("groups") == "true" and runner == "none":
        raise ValueError("Indicar un destino de grupos con retry_package")
    memory = [name for name in ("mac_memory", "mac_growth") if inputs.get(name) == "true"]
    if memory and (len(memory) != 1 or runner not in ("macos-15", INTEL)
                   or inputs.get("compare") == "true" or inputs.get("groups") == "true"):
        raise ValueError("Indicar un Mac con retry_package y separar los ensayos de guardado y grupos")
    if runner == "none":
        return None
    if runner not in ("windows-latest", "macos-15", INTEL):
        raise ValueError("Destino sin prueba de paquetes nativos")
    return runner


def timing_retry(event, payload):
    if event != "workflow_dispatch":
        return []
    inputs = payload.get("inputs", {})
    selected = inputs.get("retry_timing", "none")
    if selected == "none":
        return []
    if package_retry(event, payload) or inputs.get("packages") == "true" or inputs.get("compare") == "true":
        raise ValueError("Separar las repeticiones de rendimiento del empaquetado")
    if selected == "both-macs":
        return ["macos-15", INTEL]
    if selected not in ("windows-latest", "macos-15", INTEL):
        raise ValueError("Destino sin sonda de escritorio")
    return [selected]


def main():
    payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))
    event = os.environ["GITHUB_EVENT_NAME"]
    retry = package_retry(event, payload)
    why = "Repetición de paquete" if retry else reason(event, payload, os.environ["GITHUB_REF"])
    runners = [retry] if retry else STANDARD + ([INTEL] if why else [])
    timing = timing_retry(event, payload)
    if timing:
        why, runners = "Repetición de rendimiento", timing
    print(why or "Validación habitual", runners)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("runners=" + json.dumps(runners), file=output)
        print("full=" + json.dumps(bool(why) and not retry), file=output)
        print("timing_only=" + json.dumps(bool(timing)), file=output)
        print("package_only=" + json.dumps(bool(retry)), file=output)


if __name__ == "__main__":
    main()
