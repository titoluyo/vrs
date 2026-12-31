"""Sonda de text-input-v3 en una sesión de Sway anidada y privada."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from select import select
import subprocess as sp
from tempfile import TemporaryDirectory
from time import sleep

from fixture import digest, files
from sway_session import nested
from transition import configure
from x11 import process, run, wait, xd

FIRST = "foo café 🌍"
IDEOGRAPH = "foo café 𠮷"
LONG = "q" + "東京🌍" * 800 + "終"


def file_hash(first):
    return hashlib.sha256((first + "\r\n" + LONG + "\r\n").encode()).hexdigest()


def ask(ime, command="query"):
    print(command, file=ime.stdin, flush=True)
    if not select([ime.stdout], [], [], 5)[0]:
        raise TimeoutError("El compositor dejó de responder")
    return json.loads(ime.stdout.readline())


def short_context(context):
    text, cursor, anchor = context
    data = text.encode()
    if len(data) > 4000 or not 0 <= min(cursor, anchor) <= max(cursor, anchor) <= len(data):
        raise ValueError("Contexto fuera del límite del protocolo")
    data[:cursor].decode()
    data[:anchor].decode()
    if len(data) > 80:
        return [dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()), cursor, anchor]
    return context


def exercise(app, ime, path, first):
    records = {}

    def step(name, *commands):
        for command in commands:
            if command in ("preedit", "cancel", "commit", "amend"):
                ask(ime, command)
            else:
                xd("key", "--delay", 80, command)
            sleep(0.25)
        answer = ask(ime)
        if not answer["active"] or not answer["context"] or app.poll() is not None:
            raise ValueError(f"Se perdió el editor en {name}")
        records[name] = short_context(answer["context"])

    def save(name, first):
        xd("key", "--delay", 80, "ctrl+s")
        expected = file_hash(first)
        wait(app, lambda: path.exists() and digest(path) == expected, name, 0.05)
        records[name] = digest(path)

    step("initial", "ctrl+Home")
    step("selected", "ctrl+shift+Right")
    step("preview", "preedit")
    step("cancelled", "cancel")
    save("cancel-file", first)
    step("committed", "preedit", "commit")
    step("following", "commit")
    save("following-file", "曰曰" + first[3:])
    step("previous", "ctrl+z")
    save("commit-file", "曰" + first[3:])
    step("restored", "ctrl+z")
    save("undo-file", first)
    step("end", "End")
    step("amended", "amend")
    step("appended", "commit")
    save("appended-file", "foo café 月曰")
    step("previous-amend", "ctrl+z")
    save("amend-file", "foo café 月")
    step("undone", "ctrl+z")
    save("final-file", first)
    step("long-start", "Down", "Home")
    step("long-forward", "shift+End")
    step("long-backward", "Right", "shift+Home")
    step("back", "ctrl+Home")
    return records


def verify_commits(records, first=FIRST):
    # El compositor debe publicar el nuevo contexto antes de la orden siguiente.
    expected = {
        "committed": ["曰" + first[3:], 3, 3],
        "following": ["曰曰" + first[3:], 6, 6],
        "previous": ["曰" + first[3:], 3, 3],
        "restored": [first, 3, 0],
        "amended": ["foo café 月", 13, 13],
        "appended": ["foo café 月曰", 16, 16],
        "previous-amend": ["foo café 月", 13, 13],
        "undone": [first, 14, 10],
    }
    stale = [name for name, value in expected.items() if records.get(name) != value]
    if stale:
        raise ValueError(f"Contexto incorrecto en {', '.join(stale)}")


def measure(args, runtime):
    out = args.output.resolve()
    path, cmd, env = configure(out, "qt", args.binary.resolve(), "base", False)
    first = IDEOGRAPH if args.ideograph else FIRST
    path.write_bytes((first + "\r\n" + LONG + "\r\n").encode())
    for key in ("QT_IM_MODULE", "QT_IM_MODULES", "WAYLAND_SOCKET"):
        env.pop(key, None)
    (out / "initial.json").write_text(json.dumps(files(path.parent)))
    with nested(out, runtime, env) as screen:
        with (out / "ime.log").open("w") as log, sp.Popen(
            [args.probe.resolve()], env=env, stdin=sp.PIPE, stdout=sp.PIPE, stderr=log,
            text=True, encoding="utf8",
        ) as ime:
            try:
                if ask(ime)["active"]:
                    raise ValueError("La sesión debe empezar sin aplicaciones")
                env["WAYLAND_DEBUG"] = "client"
                if args.qt:
                    root = args.qt.resolve()
                    env.update(QT_PLUGIN_PATH=str(root / "plugins"),
                               LD_LIBRARY_PATH=str(root / "lib") + ":" + env.get("LD_LIBRARY_PATH", ""))
                with process(cmd + [path], env, out / "app.log") as app:
                    wait(app, lambda: "a.txt" in screen.title() and screen.focused(), "editor", 0.1)
                    wait(app, lambda: ask(ime)["active"], "activación del IME", 0.1)
                    sleep(0.5)
                    records = exercise(app, ime, path, first)
                    mapped = Path(f"/proc/{app.pid}/maps").read_text()
                    libs = {Path(line.split()[-1]) for line in mapped.splitlines()
                            if "libQt6WaylandClient.so." in line}
                    if len(libs) != 1:
                        raise ValueError("No se pudo identificar el cliente Wayland")
                    lib = libs.pop()
            finally:
                ime.stdin.close()
                if ime.wait(timeout=5):
                    raise RuntimeError("Error de la sonda")
    trace = (out / "app.log").read_text()
    evidence = re.findall(
        r'zwp_text_input_v3#\d+\.((?:preedit_string|commit_string|delete_surrounding_text)\(.*?\))',
        trace,
    )
    contexts = [line.split(".set_surrounding_text", 1)[1] for line in trace.splitlines()
                if ".set_surrounding_text(" in line and len(line) < 180]
    result = dict(contexts=contexts, editor=digest(args.binary), ime=digest(args.probe), library=lib.name,
                  library_hash=digest(lib), sway=run("sway", "-v"), records=records, protocol=evidence)
    if args.ideograph:
        # Desde el borrado hasta la siguiente confirmación, sin teclas intermedias.
        after = trace.split(".delete_surrounding_text(4, 0)", 1)
        if len(after) != 2 or ".commit_string(" not in after[1]:
            raise ValueError("Falta la secuencia de sustitución")
        middle = after[1].split(".commit_string(", 1)[0]
        result["stationary"] = {
            "published": bool(re.search(r"zwp_text_input_v3#\d+\.commit\(\)", middle)),
            "moved": ".set_cursor_rectangle(" in middle,
        }
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf8")
    if args.ideograph and result["stationary"]["moved"]:
        raise ValueError("Los caracteres tienen distinto ancho en este perfil")
    if not args.control:
        verify_commits(records, first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--qt", type=Path)
    parser.add_argument("--ideograph", action="store_true",
                        help="Sustituir 𠮷 por 月 para probar un cursor inmóvil con Noto CJK")
    parser.add_argument("--control", action="store_true",
                        help="Permitir los contextos atrasados del binario de referencia")
    args = parser.parse_args()
    if os.environ.get("VRS_PRIVATE_XVFB") != "1" or not os.environ.get("XAUTHORITY"):
        parser.error("Se requiere Xvfb privado")
    with TemporaryDirectory() as temp:
        measure(args, Path(temp))
