"""Dos procesos de la CLI editan y guardan el mismo archivo temporal."""

import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path, PureWindowsPath
import subprocess as sp
from tempfile import TemporaryDirectory, TemporaryFile
from time import monotonic, sleep

LINE = "東京é🦀ab\r\n".encode()
EDITS = ("甲", "乙")


def check(result):
    return (
        len(result["accepted"]) == 1
        and result["accepted"] == [result["on_disk"]]
        and set(result["rejected"]) == set(EDITS) - set(result["accepted"])
        and set(result["rejected"].values()) <= {"SaveBusy", "ExternalChange"}
    )


def trial(binary, size, reverse, wine=None):
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        path = Path(tmp) / "同時.txt"
        original = LINE * (size * 1024 * 1024 // len(LINE))
        path.write_bytes(original)
        copies = {mark: mark.encode() + original for mark in EDITS}
        editors = {}
        command = [wine, binary, "Z:" + str(PureWindowsPath(path))] if wine else [binary, path]
        for mark in EDITS:
            output = stack.enter_context(TemporaryFile())
            errors = stack.enter_context(TemporaryFile())
            proc = stack.enter_context(sp.Popen(
                command, stdin=sp.PIPE, stdout=output, stderr=errors
            ))
            stack.callback(proc.kill)
            proc.stdin.write(f"insert 0 {mark}\nprint\n".encode())
            proc.stdin.flush()
            editors[mark] = (proc, output, errors)
        # Esperar la lectura y edición de ambos procesos antes de liberar los guardados.
        deadline = monotonic() + 30
        for mark, (proc, output, _) in editors.items():
            while output.tell() < len(copies[mark]):
                if proc.poll() is not None or monotonic() > deadline:
                    raise RuntimeError("No se completó la edición inicial")
                sleep(0.002)
        for mark in reversed(EDITS) if reverse else EDITS:
            proc = editors[mark][0]
            proc.stdin.write(b"save\nprint\n")
            proc.stdin.close()
        accepted = []
        rejected = {}
        for mark, (proc, output, errors) in editors.items():
            status = proc.wait(timeout=30)
            output.seek(0)
            if any(output.read(len(copies[mark])) != copies[mark] for _ in range(2)) or output.read(1):
                raise ValueError("El editor perdió su versión en memoria")
            errors.seek(0)
            diagnostic = errors.read().decode()
            if status == 0 and not diagnostic:
                accepted.append(mark)
            elif status == 1 and "archivo ocupado" in diagnostic:
                rejected[mark] = "SaveBusy"
            elif status == 1 and "el archivo cambió o se eliminó" in diagnostic:
                rejected[mark] = "ExternalChange"
            elif wine and status == 1 and "(os error 5)" in diagnostic:
                rejected[mark] = "PermissionDenied"
            else:
                raise RuntimeError(diagnostic or f"Salida inesperada {status}")
        saved = path.read_bytes()
        if saved not in copies.values() or list(path.parent.iterdir()) != [path]:
            raise ValueError("Archivo incompleto o residuos en el directorio")
        return dict(mib=size, first=EDITS[int(reverse)], accepted=accepted, rejected=rejected,
                    on_disk=next(mark for mark in EDITS if copies[mark] == saved))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--control", action="store_true")
    parser.add_argument("--wine", help="Ejecutable de Wine en una sesión privada con Z:")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    samples = [trial(binary, size, bool(i % 2), args.wine) for size in (1, 10) for i in range(12)]
    result = dict(binary=hashlib.sha256(binary.read_bytes()).hexdigest(), samples=samples)
    if args.wine:
        result["wine"] = sp.check_output([args.wine, "--version"], text=True, timeout=10).strip()
    with args.out.open("x", encoding="utf8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    bad = sum(not check(row) for row in samples)
    print(f"{bad} de {len(samples)} pares sin resolución correcta del conflicto")
    if bad and not args.control:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
