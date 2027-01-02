"""Duración de Actions y equivalente bruto si el repositorio fuera privado."""

import argparse
from datetime import datetime
import json
from math import ceil
import subprocess

# Milésimas de USD por minuto. Revisar al cambiar las máquinas o las tarifas.
# https://docs.github.com/en/billing/reference/actions-runner-pricing
RATES = {
    "ubuntu-latest": 6,
    "windows-latest": 10,
    "macos-15": 62,
    "macos-15-intel": 62,
    # Medir la sesión ARM sin asignarle la tarifa de Windows Server x64.
    "windows-11-arm": None,
}


def jobs(run_id):
    # Incluir intentos anteriores, incluso si se repitió solo el trabajo fallido.
    endpoint = (
        f"repos/{{owner}}/{{repo}}/actions/runs/{run_id}/jobs?filter=all&per_page=100"
    )
    data = subprocess.check_output(
        ["gh", "api", endpoint, "--paginate", "--jq", ".jobs[] | @json"]
    )
    return map(json.loads, data.splitlines())


def report(records):
    yield "### Cómputo de Actions por intento"
    yield ""
    yield "| Intento | Trabajo | Estado | Segundos | Minutos redondeados | USD en privado |"
    yield "|---:|---|---|---:|---:|---:|"
    total = 0
    total_minutes = 0
    unpriced = 0
    omitted = 0
    seen = set()
    for job in sorted(records, key=lambda j: j["run_attempt"]):
        start, end = job["started_at"], job["completed_at"]
        runner = next((label for label in job["labels"] if label in RATES), None)
        if not start or not end or not runner or not job["steps"]:
            omitted += 1
            continue
        # Al reintentar solo los fallos, GitHub copia los trabajos correctos
        # con otro ID, manteniendo el runner y los instantes originales.
        execution = (job["runner_id"], job["name"], start, end)
        if execution in seen:
            continue
        seen.add(execution)
        duration = datetime.fromisoformat(end) - datetime.fromisoformat(start)
        seconds = duration.total_seconds()
        minutes = ceil(seconds / 60)
        rate = RATES[runner]
        if rate is None:
            unpriced += minutes
            amount = "Sin estimación"
        else:
            cost = minutes * rate
            total += cost
            amount = f"{cost / 1000:.3f}"
        total_minutes += minutes
        name = job["name"].replace("|", " ").replace("\n", " ")
        yield (
            f"| {job['run_attempt']} | {name} | {job['conclusion']} | "
            f"{seconds:g} | {minutes} | {amount} |"
        )
    yield ""
    yield f"**Minutos redondeados de los trabajos medidos · {total_minutes}**"
    yield ""
    yield (
        "Con runners estándar de GitHub en un repositorio público, "
        "el cómputo es gratuito (0 USD)."
    )
    if unpriced:
        yield f"Estimación privada incompleta. Hay {unpriced} minutos sin tarifa verificada."
    else:
        yield f"En privado el equivalente bruto sería {total / 1000:.3f} USD."
    yield ""
    yield (
        f"Excluidos · {omitted} (en curso, sin pasos o con runner desconocido). "
        "El propio resumen se mide al volver a consultar la ejecución terminada. "
        "El cálculo omite almacenamiento y descuentos del plan."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", type=int)
    args = parser.parse_args()
    for line in report(jobs(args.run_id)):
        print(line)


if __name__ == "__main__":
    main()
