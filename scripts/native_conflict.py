"""Coordinar una edición pendiente en Qt con dos guardados externos de egui."""

import hashlib
import subprocess
import sys

from native_cases import instructions
from smoke_install import environment


def conflict_option(parser):
    parser.add_argument("--conflict", action="store_true",
                        help="Probar un conflicto con egui durante la recuperación. Requiere terminal.")


def writer_steps(system):
    return [instructions(system, [key]) for key in ("r", "Delete")]


def confirm(prompt):
    try:
        response = input(f"{prompt} [s/N] ")
    except EOFError as error:
        raise ValueError("El ensayo de conflicto necesita una terminal interactiva") from error
    if response.strip().lower() != "s":
        raise ValueError("No se confirmó el paso. Se conserva el directorio de prueba.")


def run_conflict(path, system, qpa, apps, home, env, sequence, initial, verify_installation):
    """Mantener el primer proceso Qt abierto y verificar la versión en disco en cada transición."""
    original = initial.encode()
    external = b"r" + original
    commands = writer_steps(system)
    print("Conflicto · deja Qt abierto y vuelve a la terminal después de cada instrucción.")
    print("En Qt ejecuta solo", " → ".join(sequence[:-2]), flush=True)
    with subprocess.Popen([apps["vrs-qt"], path], cwd=home, env=env) as pending:
        def verify(expected):
            if pending.poll() is not None:
                raise ValueError("Qt se cerró antes de resolver el conflicto")
            verify_installation()
            actual = path.read_bytes()
            if actual != expected:
                raise ValueError("El archivo cambió durante el conflicto")
            return hashlib.sha256(actual).hexdigest()

        def write(index, expected):
            profile = path.parent / f"externo-{index + 1}"
            profile.mkdir()
            settings = environment(profile, system, qpa)
            settings.pop("VRS_INSTALL_REPORT")
            print(f"Mantén Qt abierto. En egui ({index + 1}/2) ejecuta", " → ".join(commands[index]), flush=True)
            subprocess.run([apps["vrs-desktop"], path], cwd=profile, env=settings, check=True)
            return verify(expected)

        try:
            confirm("¿Qt muestra la x al principio sin guardar? Responde en esta terminal.")
            verify(original)
            written = write(0, external)
            print("Vuelve a Qt y pulsa", sequence[-2], flush=True)
            confirm("¿Apareció el error de cambio externo y se mantuvo la x pendiente? Responde aquí.")
            blocked = verify(external)
            restored = write(1, original)
            print("En Qt vuelve a guardar y cierra", " → ".join(sequence[-2:]), flush=True)
        except BaseException:
            if pending.poll() is None:
                print("Cierra la ventana de prueba de Qt sin guardar para finalizar.", flush=True)
            raise
        code = pending.wait()
        if code:
            raise subprocess.CalledProcessError(code, pending.args)
    return dict(writer="vrs-desktop", instructions=commands, written=written, blocked=blocked,
                restored=restored, confirmed=True, terminal=sys.stdin.isatty())
