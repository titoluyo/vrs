"""Diagnosticar la entrada de la referencia sin recompilar VRS ni publicar el escritorio."""

import os
from pathlib import Path
import platform
import re
import sys
from tempfile import TemporaryDirectory

from cargo_notices import ROOT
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
    def focus(self, pid):
        super().focus(pid)
        self.pid = pid

    def clipboard(self):
        text = super().clipboard()
        if text != "0":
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
        rows = pair(Probe(), "Darwin", None, "code", binary, base, document(128, 100), env, Tree)
        attempts = [row["selection_attempts"] for row in rows]
        print(f"::notice::Referencia {sha} · seis guardados · intentos {attempts}")


if __name__ == "__main__":
    main()
