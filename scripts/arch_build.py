"""Compilar el árbol extraído por makepkg con las opciones de la distribución."""

import os
from pathlib import Path
import subprocess

from build_paths import check_paths, remap
from cargo_notices import document, metadata_for, pending, run


def main():
    env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0")
    paths = remap(env, Path.cwd(), Path(run("rustc", "--print", "sysroot")))
    jobs = env.get("CMAKE_BUILD_PARALLEL_LEVEL") or "4"
    subprocess.run(["cmake", "-S", "qt", "-B", "build", "-G", "Ninja",
                    "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_INSTALL_PREFIX=/usr"],
                   env=env, check=True)
    subprocess.run(["cmake", "--build", "build", "--parallel", jobs], env=env, check=True)
    check_paths(Path("build/vrs-qt"), paths)
    target = "x86_64-unknown-linux-gnu"
    rows = document("vrs-qt", target, metadata_for(target), Path("build/notices"))
    if pending(rows):
        raise SystemExit(f"Avisos por revisar: {pending(rows)}")


if __name__ == "__main__":
    main()
