"""Diagnosticar la entrada de la referencia sin recompilar VRS ni publicar el escritorio."""

import json
import os
from pathlib import Path
import platform
import re
import sys
from tempfile import TemporaryDirectory

from cargo_notices import ROOT
from ci_packages import diagnostic
from ci_save import reference
from native_input import Mac
from save_trial import pair
from smoke_install import environment


def category(text):
    if text == "VRS":
        return "intacta"
    if text == "0":
        return "correcta"
    if not text:
        return "vacía"
    return "otra"


class Probe(Mac):
    launches = 0
    last = "arranque"

    def focus(self, pid):
        self.launches += 1
        self.last = "foco"
        self.pid = pid
        super().focus(pid)
        self.last = "título"

    def press(self, mods, name):
        self.last = "+".join([*mods, name])
        if self.last == "cmd+s":
            title = self.title(self.pid)
            print(f"::notice::Antes de guardar · documento {'a.txt' in title} · cambio {'●' in title}", flush=True)
            if not self.focused(self.pid):
                raise RuntimeError("Se perdió el foco al consultar el título")
        super().press(mods, name)

    def clipboard(self):
        text = super().clipboard()
        if text == "0":
            print(f"::notice::Selección correcta en arranque {self.launches}", flush=True)
        else:
            self.describe(category(text))
        return text

    def describe(self, state):
        process = f"(first process whose unix id is {self.pid})"
        query = f'get role of (value of attribute "AXFocusedUIElement" of {process})'
        role = self.script(query).stdout.strip()
        if not re.fullmatch(r"AX[A-Za-z]{1,40}", role):
            role = "desconocido"
        title = "a.txt" in self.title(self.pid)
        print(f"::notice::Selección {state} · foco {role} · documento en título {title}", flush=True)


def file_state(original, current):
    if current == original:
        return "original"
    if current == b"x" + original:
        return "inserción prevista"
    if current == b"z" + original:
        return "final previsto"
    delta = len(current) - len(original)
    first = next((i for i, (a, b) in enumerate(zip(original, current)) if a != b),
                 min(len(original), len(current)))
    return f"diferencia de tamaño {delta} · primer cambio {first}"


def main():
    if (os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or platform.system() != "Darwin" or platform.machine() != "arm64"):
        raise RuntimeError("Se requiere un runner desechable de Apple Silicon")
    sys.path.insert(0, str(ROOT / "parity"))
    from fixture import prepare
    from process_metrics import Tree, document

    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        binary, sha = reference(work, "Darwin", "arm64")
        base = work / "save-code"
        prepare(base)
        home = base / "home"
        home.mkdir()
        env = environment(home, "Darwin", "cocoa")
        env.pop("VRS_INSTALL_REPORT")
        settings = base / "profile/User/settings.json"
        options = json.loads(settings.read_bytes())
        options["window.title"] = "${dirty}${activeEditorShort}"
        settings.write_text(json.dumps(options), "utf8")
        driver = Probe()
        data = document(128, 100)
        try:
            rows = pair(driver, "Darwin", None, "code", binary, base, data, env, Tree)
        except Exception:
            current = (base / "project/a.txt").read_bytes()
            print(f"::error::Arranque {driver.launches} · última acción {driver.last} · "
                  f"archivo {file_state(data, current)}", flush=True)
            raise
        attempts = [row["selection_attempts"] for row in rows]
        print(f"::notice::Referencia {sha} · seis guardados · intentos {attempts}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        cause = error
        while cause.__cause__ is not None:
            cause = cause.__cause__
        print(f"::error::{diagnostic(cause)}", flush=True)
        raise
