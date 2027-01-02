"""Observar P03 en la referencia de Windows 11 sin compilar los dos productos."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import sleep

from cargo_notices import ROOT
from ci_packages import diagnostic
from ci_save import reference
from native_input import Windows
from save_trial import launch_command
from smoke_install import environment
from windows_desktop import runner_desktop


def measure(work, binary, desktop, return_row):
    from fixture import prepare
    from switch_trial import exercise

    root = prepare(work)
    home = work / "home"
    home.mkdir()
    env = environment(home, "Windows", "windows")
    env.pop("VRS_INSTALL_REPORT")
    command = launch_command("Windows", "code", binary, work, env)
    return exercise(root, command, "Windows", Windows(), env, desktop, True, return_row=return_row)


@contextmanager
def workspace():
    """Dar tiempo a Windows para liberar los archivos después de cerrar Code."""
    temp = TemporaryDirectory()
    try:
        yield Path(temp.name)
    finally:
        for attempt in range(6):
            try:
                temp.cleanup()
                break
            except OSError as error:
                if attempt == 5 or getattr(error, "winerror", None) not in (5, 32, 145):
                    raise
                sleep(2)


def main():
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted" or os.environ.get("RUNNER_OS") != "Windows":
        raise RuntimeError("Se requiere el escritorio desechable de Windows")
    sys.path.insert(0, str(ROOT / "parity"))
    from switch_trial import SwitchTimeout

    failed = []
    with workspace() as work:
        binary, archive = reference(work, "Windows", "x86_64")
        with runner_desktop() as desktop:
            for name in ("escape1", "up1", "escape2", "up2", "escape3", "up3"):
                try:
                    data = measure(work / name, binary, desktop, name.startswith("up"))
                except Exception as error:
                    detail = str(error) if type(error) is SwitchTimeout else diagnostic(error)
                    print(f"::error::P03 referencia {name} · {detail}", flush=True)
                    failed.append(name)
                    continue
                data.update(trial=name, archive=archive)
                print("::notice::VRS reference " + json.dumps(data, separators=(",", ":")), flush=True)
    if failed:
        raise RuntimeError("Controles incompletos · " + ", ".join(failed))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"::error::P03 referencia · {diagnostic(error)}", flush=True)
        raise
