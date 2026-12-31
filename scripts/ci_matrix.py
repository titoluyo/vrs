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


def main():
    payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))
    why = reason(os.environ["GITHUB_EVENT_NAME"], payload, os.environ["GITHUB_REF"])
    runners = STANDARD + ([INTEL] if why else [])
    print(why or "Validación habitual", runners)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("runners=" + json.dumps(runners), file=output)
        print("full=" + json.dumps(bool(why)), file=output)


if __name__ == "__main__":
    main()
