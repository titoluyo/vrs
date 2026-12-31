"""Preparar o comprobar los dos archivos Unicode del ensayo con lectores de pantalla."""

import argparse
from pathlib import Path

SAMPLES = (
    ("edición 東京.txt", "uno e\u0301 🌍\r\ndos", "e\u0301 🌍"),
    ("otro.txt", "a🌍\r\n東京\r\n", "東京"),
)


def write_samples(directory):
    for name, text, _ in SAMPLES:
        with (directory / name).open("xb") as stream:
            stream.write(text.encode())


def verify_samples(directory):
    for name, text, _ in SAMPLES:
        if (directory / name).read_bytes() != text.encode():
            raise ValueError(f"El archivo cambió durante el ensayo · {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true", help="Comprobar los archivos sin modificarlos")
    args = parser.parse_args()
    if not args.check:
        args.directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        write_samples(args.directory)
    verify_samples(args.directory)
    print("Ambos archivos coinciden con la muestra original.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from error
