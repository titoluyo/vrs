"""Recuperación de archivos entre paquetes locales de confianza en una pantalla privada."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tarfile
from time import monotonic, sleep

from native_cases import recovery_cases
from qt_runtime import libraries, replacement
from check_install import digest
from linux_candidate import PRODUCTS, verify, write_json


def extract(path, destination, name):
    with tarfile.open(path) as archive:
        seen = set()
        for entry in archive:
            member = Path(entry.name)
            if (not entry.isfile() or len(member.parts) < 2 or member.parts[0] != name
                    or ".." in member.parts or member in seen):
                raise ValueError(entry.name)
            seen.add(member)
        archive.extractall(destination, filter="data")


def unpack(packages, destination, index, *, restored=None):
    if set(index) != set(PRODUCTS):
        raise ValueError("Se requiere un par de candidatos")
    manifests = {}
    for name in PRODUCTS:
        root = destination / name
        if restored is not None and name == "vrs-desktop":
            shutil.copytree(restored, root, symlinks=True)
        else:
            path = packages / f"{name}.tar.gz"
            if path.stat().st_size != index[name]["bytes"] or digest(path) != index[name]["archive"]:
                raise ValueError(f"Paquete alterado · {name}")
            extract(path, destination, name)
        manifests[name] = verify(root, index[name])
    return manifests


def xd(*args):
    return sp.check_output(["xdotool", *map(str, args)], text=True, timeout=5).strip()


@contextmanager
def running(cmd, cwd, env, log):
    with log.open("xb") as stream:
        child = sp.Popen(cmd, cwd=cwd, env=env, stdout=stream, stderr=stream)
        try:
            yield child
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except sp.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)


def wait(child, predicate, timeout=20):
    end = monotonic() + timeout
    while monotonic() < end:
        if child.poll() is not None:
            raise RuntimeError(f"Salida inesperada · {child.returncode}")
        if result := predicate():
            return result
        sleep(0.05)
    raise TimeoutError(child.args)


def focus(child, wayland, *, wait_for_paint=False):
    from Xlib import X, display, error

    server = display.Display()
    try:

        def windows():
            for w in server.screen().root.query_tree().children:
                try:
                    if (
                        w.get_attributes().map_state == X.IsViewable
                        and w.get_geometry().width >= 800
                    ):
                        return w.id
                except (error.BadWindow, error.BadDrawable):
                    # Wine puede destruir una ventana auxiliar tras enumerarla.
                    continue
            return None

        window = wait(child, windows)
        if not wayland:
            xd("windowsize", window, 1280, 800, "windowmove", window, 0, 0)
        xd("windowfocus", window)
        # En Wayland la ventana X11 es la de Weston. Puede estar visible
        # mientras el cliente todavía prepara su primera imagen.
        if wayland or wait_for_paint:
            root = server.screen().root

            def painted():
                # Xvfb privado de 24 bits. Incluir las primeras líneas de documentos cortos.
                area = root.get_image(50, 60, 500, 160, X.ZPixmap, 0xFFFFFF)
                return len(set(area.data)) > 8

            wait(child, painted, timeout=90)
        sleep(0.8)
        xd("mousemove", 600, 260, "click", 1)
    finally:
        server.close()


def close_saved(child, path, expected):
    xd("key", "--delay", 80, "ctrl+shift+w")
    status = child.wait(timeout=15)
    if status != 0:
        raise RuntimeError(f"Error al cerrar · {status}")
    if path.read_bytes() != expected:
        raise ValueError("El archivo cambió al cerrar")
    return status


def edit_and_save(keys):
    # Dar tiempo al cliente para aplicar el foco y el clic antes de Ctrl+Inicio.
    sleep(0.3)
    for key in ["ctrl+Home", *keys, "ctrl+s"]:
        xd("key", "--delay", 80, key)
        sleep(0.3)


def check_relocation(out, env):
    smoke = sp.check_output(
        [
            sys.executable,
            Path(__file__).with_name("smoke_install.py"),
            out / "vrs-qt",
            "--linux",
            env["QT_QPA_PLATFORM"],
        ],
        env=env,
        text=True,
        timeout=45,
    )
    write_json(out / "relocation.json", json.loads(smoke))


def sequence(args, runtime, wayland):
    for label, case in recovery_cases(False, clipboard=args.clipboard).items():
        run_case(args, runtime, wayland, label, case)


def run_case(args, runtime, wayland, label, case):
    out = args.output.resolve()
    folder = out
    if label == "clipboard":
        folder = out / label
        folder.mkdir()
    path = folder / "sesión 東京.txt"
    initial, steps = case
    path.write_bytes(initial.encode())
    expected = initial
    records = []
    for index, (name, keys, result) in enumerate(steps):
        home = folder / f"home{index}"
        home.mkdir()
        binary = out / name / "bin" / name
        env = dict(
            PATH="/usr/bin:/bin",
            HOME=str(home),
            XDG_RUNTIME_DIR=str(runtime),
            LANG="C.UTF-8",
            LIBGL_ALWAYS_SOFTWARE="true",
            LP_NUM_THREADS="2",
        )
        if wayland:
            env.update(WAYLAND_DISPLAY="vrs-g", QT_QPA_PLATFORM="wayland")
        else:
            env.update(
                DISPLAY=os.environ["DISPLAY"],
                XAUTHORITY=os.environ["XAUTHORITY"],
                QT_QPA_PLATFORM="xcb",
                WINIT_UNIX_BACKEND="x11",
            )
        qt = name == "vrs-qt"
        alternate = args.qt_runtime if qt else None
        plugins = args.plugins if qt and wayland else None
        if alternate:
            env.update(
                LD_LIBRARY_PATH=str(alternate / "lib"),
                QT_PLUGIN_PATH=str(alternate / "plugins"),
            )
        elif plugins:
            env["QT_PLUGIN_PATH"] = str(plugins)
        if label == "recovery" and index == 0 and args.relocate:
            check_relocation(out, env)
        if path.read_bytes() != expected.encode():
            raise ValueError("El archivo cambió entre ventanas")
        before = digest(path)
        with running([binary, path], home, env, folder / f"window{index}.log") as child:
            focus(child, wayland)
            edit_and_save(keys)
            wait(child, lambda: path.exists() and path.read_bytes() == result.encode())
            libs = libraries(child, qt, wayland, plugins, alternate)
            status = close_saved(child, path, result.encode())
            records.append(
                dict(
                    product=name,
                    exit_code=status,
                    binary=digest(binary),
                    before=before,
                    after=digest(path),
                    libraries=sorted(libs),
                    library_sha256=libs,
                    bytes=path.stat().st_size,
                )
            )
            expected = result
        sleep(0.3)
    restore_original = label == "clipboard"
    target = initial if restore_original else steps[0][2]
    first_hash = records[0]["before" if restore_original else "after"]
    if path.read_bytes() != target.encode() or first_hash != records[-1]["after"]:
        raise ValueError(f"Falló el recorrido · {label}")
    write_json(out / f"{label}.json", records)


def exercise(args):
    out = args.output.resolve()
    runtime = out / "runtime"
    runtime.mkdir(mode=0o700)
    if not args.weston:
        sequence(args, runtime, False)
        return
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), HOME=str(runtime))
    cmd = [
        args.weston,
        "--backend=x11",
        "--renderer=pixman",
        "--shell=kiosk-shell.so",
        "--socket=vrs-g",
        "--no-config",
        "--width=1280",
        "--height=800",
        "--idle-time=0",
    ]
    with running(cmd, out, env, out / "weston.log") as weston:
        wait(weston, (runtime / "vrs-g").is_socket)
        sequence(args, runtime, True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("packages", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--restored", type=Path, help="Directorio de egui ya restaurado contra el índice")
    parser.add_argument("--weston", type=Path)
    parser.add_argument(
        "--relocate", action="store_true", help="Probar una copia con Qt del sistema"
    )
    parser.add_argument(
        "--clipboard", action="store_true", help="Probar corte y pegado en el display privado"
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--plugins", type=Path)
    source.add_argument(
        "--qt-runtime", type=Path, help="Qt compatible de confianza con lib y plugins"
    )
    parser.add_argument("--private", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.qt_runtime:
        args.qt_runtime = replacement(args.qt_runtime, bool(args.weston))
    if args.private:
        if not os.environ.get("VRS_PRIVATE_XVFB") or not os.environ.get("XAUTHORITY"):
            parser.error("Se requiere el Xvfb privado del lanzador")
        if args.plugins:
            args.plugins = args.plugins.resolve(strict=True)
        if args.weston:
            args.weston = args.weston.resolve(strict=True)
        exercise(args)
        return
    args.output.mkdir(parents=True, exist_ok=False)
    index = json.loads((args.packages / "packages.json").read_text("utf8"))
    unpack(args.packages, args.output, index, restored=args.restored)
    sp.run(
        [
            "xvfb-run",
            "-a",
            "-s",
            "-screen 0 1280x800x24 -dpi 96",
            sys.executable,
            __file__,
            *sys.argv[1:],
            "--private",
        ],
        env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
        check=True,
    )


if __name__ == "__main__":
    main()
