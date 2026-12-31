"""Contrastar cada máquina de la matriz con el host real del compilador Rust."""

import argparse
import os
import platform
import subprocess


# El nombre comercial del runner no basta para distinguir los dos Mac.
TARGETS = {
    "ubuntu-latest": ("Linux", "x86_64", "x86_64-unknown-linux-gnu"),
    "windows-latest": ("Windows", "x86_64", "x86_64-pc-windows-msvc"),
    "macos-15": ("Darwin", "arm64", "aarch64-apple-darwin"),
    "macos-15-intel": ("Darwin", "x86_64", "x86_64-apple-darwin"),
}


def verify(runner, system, machine, compiler, override):
    expected = TARGETS[runner]
    arch = {"amd64": "x86_64", "aarch64": "arm64"}.get(machine.lower(), machine.lower())
    hosts = [line[6:] for line in compiler.splitlines() if line.startswith("host: ")]
    if len(hosts) != 1:
        raise ValueError(f"No se pudo determinar el host de rustc · {hosts}")
    observed = system, arch, hosts[0]
    if observed != expected:
        raise ValueError(f"{runner} requiere {expected} y se obtuvo {observed}")
    if override and override != hosts[0]:
        raise ValueError(f"CARGO_BUILD_TARGET={override} impide validar {hosts[0]}")
    return arch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", choices=TARGETS)
    args = parser.parse_args()
    compiler = subprocess.check_output(["rustc", "-vV"], text=True)
    arch = verify(
        args.runner, platform.system(), platform.machine(), compiler,
        os.environ.get("CARGO_BUILD_TARGET"),
    )
    print(args.runner, platform.system(), arch, compiler, sep="\n")
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as output:
            print(f"arch={arch}", file=output)


if __name__ == "__main__":
    main()
