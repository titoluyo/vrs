"""Proyecto, escritorio y perfil desechables para recorridos por teclado."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from fixture import prepare, verify

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from native_input import DRIVERS
from save_trial import launch_command
from smoke_install import environment


def session(exercise, base, binary, system, desktop=None, *, wayland=False, code=False, container=False, **options):
    root = prepare(base)
    home = base / "home"
    home.mkdir()
    if system == "Linux":
        if os.environ.get("VRS_PRIVATE_XVFB") != "1" or not os.environ.get("XAUTHORITY"):
            raise RuntimeError("Falta la pantalla privada de Xvfb")
        from save_linux import linux_session

        if code:
            inventory = verify(binary.parent / "resources/app")
            if inventory != json.loads(Path(__file__).with_name("builtin-linux.json").read_bytes()):
                raise ValueError("Extensiones de referencia distintas")
        with linux_session(base, wayland) as (driver, env):
            command = launch_command(system, "code" if code else "vrs", binary, base, env, container)
            return exercise(root, command, system, driver, env, desktop, code, **options)
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise RuntimeError("Usar un runner desechable")
    env = environment(home, system, {"Windows": "windows", "Darwin": "cocoa"}[system])
    env.pop("VRS_INSTALL_REPORT")
    return exercise(root, [binary], system, DRIVERS[system](), env, desktop, False, **options)


def compare(work, system, arch, qt, egui, desktop, index):
    """Probar los tres recorridos incluso cuando falle uno, sin publicar títulos ni rutas."""
    import group_trial
    import quick_trial
    import switch_trial

    failures = []
    for name, binary in (("qt", qt), ("egui", egui)):
        results = {}
        trials = (("P05", group_trial, {}), ("P04", quick_trial, {"egui": name == "egui"}),
                  ("P03", switch_trial, {}))
        if system == "Windows" and desktop is not None:
            trials += (("P03-up", switch_trial, {"return_row": True}),)
        for case, trial, options in trials:
            try:
                results[case] = trial.run(work / f"{case}-{name}", binary, system, desktop, **options)
            except Exception as error:
                safe = (group_trial.PositionError, switch_trial.SwitchTimeout)
                detail = str(error) if type(error) in safe else type(error).__name__
                print(f"::error::{case} {name} · {detail}", flush=True)
                failures.append(f"{case} {name}")
        if not {"P04", "P05"} <= results.keys():
            continue
        data = results["P05"]
        if any(data[k] != r[k] for r in results.values() for k in ("binary", "qpa")):
            raise ValueError("P03, P04 y P05 requieren el mismo binario y plataforma")
        data.update(editor=name, arch=arch, index=index, isolated_desktop=desktop is not None,
                    quick=results["P04"]["steps"])
        if "P03" in results:
            data["switch"] = results["P03"]["steps"]
        if "P03-up" in results:
            data["up"] = results["P03-up"]["steps"]
        notice = "VRS groups " + json.dumps(data, separators=(",", ":"))
        if len(notice.encode()) > 4096:
            raise ValueError("La anotación excede el límite de Actions")
        print("::notice::" + notice, flush=True)
    if failures:
        raise RuntimeError("Recorridos incompletos · " + ", ".join(failures))


def linux_cli(run, description, *, option=None):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    if option == "return_row":
        parser.add_argument("--return-row", action="store_true", help="Volver a la primera fila con ↑ en vez de Escape")
    if option == "views":
        parser.add_argument("--views", action="store_true", help="Intercalar dos cambios de ida y vuelta entre grupos")
    parser.add_argument("--wayland", action="store_true")
    parser.add_argument("--code", action="store_true")
    parser.add_argument("--container", action="store_true", help="Solo en un contenedor desechable aislado")
    if option == "egui":
        parser.add_argument("--egui", action="store_true")
    args = parser.parse_args()
    if option == "egui" and args.code and args.egui:
        parser.error("Elegir solo un editor")
    if args.container and not args.code:
        parser.error("--container solo corresponde a la referencia")
    if args.output.exists():
        parser.error("Indicar una salida nueva")
    if not os.environ.get("VRS_PRIVATE_XVFB"):
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1440x960x24 -dpi 96 -noreset",
                        "dbus-run-session", "--", sys.executable, *sys.argv], check=True,
                       env=dict(os.environ, VRS_PRIVATE_XVFB="1"))
    else:
        options = {option: getattr(args, option)} if option else {}
        with TemporaryDirectory() as tmp:
            data = run(Path(tmp) / "case", args.binary.resolve(strict=True), "Linux",
                       wayland=args.wayland, code=args.code, container=args.container, **options)
        with args.output.open("x", encoding="utf8") as stream:
            json.dump(data, stream, indent=2)
            stream.write("\n")
