"""Comparar los paquetes de VRS y la referencia verificada en el escritorio de CI."""

import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import zipfile

from cargo_notices import ROOT
from check_install import digest
from native_input import DRIVERS
from save_trial import pair
from smoke_install import environment


def mac_title(base):
    settings = base / "profile/User/settings.json"
    options = json.loads(settings.read_bytes())
    options["window.title"] = "${dirty}${activeEditorShort}"
    settings.write_text(json.dumps(options), "utf8")


def mac_binary(resources):
    contents = resources.parent.parent
    metadata = plistlib.loads((contents / "Info.plist").read_bytes())
    name = metadata["CFBundleExecutable"]
    if not isinstance(name, str) or not name or Path(name).name != name or name == "..":
        raise ValueError("Nombre de ejecutable de macOS inválido")
    directory = contents / "MacOS"
    binary = (directory / name).resolve(strict=True)
    if binary.parent != directory or not binary.is_file():
        raise ValueError("Ejecutable ajeno al paquete de macOS")
    return binary


def reference(work, system, arch):
    from fixture import verify
    from reference_archive import inspect_archive, url

    windows = system == "Windows"
    target = "win32-x64-archive" if windows else ("darwin-arm64" if arch == "arm64" else "darwin")
    archive = work / "reference.zip"
    subprocess.run(["curl.exe" if windows else "curl", "--proto", "=https", "--proto-redir", "=https",
                    "--retry", "2", "--max-time", "120", "-fsSL", url(target), "-o", archive], check=True)
    info = inspect_archive(archive, target)
    if info["manifests"] != json.loads((ROOT / "parity/builtin-linux.json").read_bytes()):
        raise ValueError("Cambió el inventario de referencia")
    dest = work / "reference"
    if windows:
        with zipfile.ZipFile(archive) as package:
            package.extractall(dest)
        binary = dest / "Code.exe"
    else:
        subprocess.run(["ditto", "-x", "-k", archive, dest], check=True)
        binary = mac_binary(dest / info["resources"])
    if verify(dest / info["resources"]) != info["manifests"]:
        raise ValueError("La copia extraída difiere del ZIP de referencia")
    return binary.resolve(strict=True), info["sha256"]


def run(work, system, arch, qt, egui, graphics, desktop, index):
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise RuntimeError("Usar solo un escritorio desechable de GitHub")
    sys.path.insert(0, str(ROOT / "parity"))
    from fixture import prepare
    from process_metrics import Tree, document

    code, archive = reference(work, system, arch)
    if graphics:
        # No colocar bibliotecas auxiliares en la instalación verificada.
        copy = work / "software" / egui.name
        copy.parent.mkdir()
        shutil.copyfile(egui, copy)
        shutil.copyfile(graphics, copy.parent / "opengl32.dll")
        egui = copy
    driver = DRIVERS[system]()
    data = document(128, 100)
    qpa = "windows" if system == "Windows" else "cocoa"
    for name, binary in (("egui", egui), ("code", code), ("qt", qt)):
        base = work / ("save-" + name)
        prepare(base)
        home = base / "home"
        home.mkdir()
        env = environment(home, system, qpa)
        env.pop("VRS_INSTALL_REPORT")
        confirm = system == "Darwin" and name == "code"
        if confirm:
            mac_title(base)
        try:
            rows = pair(driver, system, desktop, name, binary, base, data, env, Tree, confirm=confirm)
        except Exception as error:
            message = str(error) if isinstance(error, (RuntimeError, TimeoutError)) else type(error).__name__
            print(f"::error::Guardado {name} · {message}", flush=True)
            raise
        report = dict(editor=name, binary=digest(binary), index=index, reference=archive,
                      arch=arch, qpa=qpa, isolated_desktop=desktop is not None, rows=rows)
        print("::notice::VRS save " + json.dumps(report, separators=(",", ":")), flush=True)
