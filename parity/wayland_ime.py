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


def edge_rectangles(trace, *, hidden=False):
    # El proceso puede responder después de consultar el contexto. Leer la
    # secuencia completa de text-input-v3 en el orden del cliente.
    before, begin, rest = trace.rpartition('.preedit_string("日", 3, 3)')
    preview, end, after = rest.partition('.preedit_string("", 0, 0)')
    if not begin or not end:
        raise ValueError("No se encontró la composición final y su cancelación")
    # Si el cliente ya informó un rectángulo vacío al componer, puede
    # omitir el envío del mismo rectángulo al cancelar.
    missing = hidden and ".set_cursor_rectangle(" not in after
    return {"edge-rect": cursor_rect(before), "candidate-rect": cursor_rect(preview),
            "cancel-rect": None if missing else cursor_rect(after, 0)}


def cursor_rect(trace, index=-1):
    matches = re.findall(r"\.set_cursor_rectangle\((-?\d+), (-?\d+), (\d+), (\d+)\)", trace)
    if not matches:
        raise ValueError("Falta el rectángulo de entrada de Wayland")
    return list(map(int, matches[index]))


def verify_edge(records):
    start, preview, restored = (records[f"{key}-rect"] for key in ("edge", "candidate", "cancel"))
    # En el perfil de 1280 × 800, el grupo termina en x=980 y el editor
    # deja ocho píxeles libres al final de la línea.
    if (start != restored or start[2] != 2 or preview[2] != 1 or preview[3] != start[3]
            or preview[1] != start[1] or abs(preview[0] - start[0]) > 1
            or not 969 <= start[0] <= 972 or not 969 <= preview[0] <= 972):
        raise ValueError(f"Cursor al borde del editor · {start}, {preview}, {restored}")
    tail = short_context([LONG.encode()[-4000:].decode(), 4000, 4000])
    if not tail == records["edge"] == records["candidate"] == records["cancel"]:
        raise ValueError("Cambió el contexto durante la composición")


def verify_vertical(records):
    if any(records[key] != [FIRST, 3, 0] for key in ("selected", "scrolled", "preview", "cancelled")):
        raise ValueError("La composición cambió la selección o el texto")
    start_x, start_y, _, line_height = records["edge-rect"]
    x, y, width, height = records["candidate-rect"]
    if not (0 < x <= start_x and y == start_y and width == 1 and height == line_height > 0):
        raise ValueError(f"Cursor provisional fuera de la primera fila · {x, y, width, height}")
    rect = records["cancel-rect"]
    if not rect or rect[2:] != [0, 0]:
        raise ValueError("El cursor debe volver a quedar fuera de la vista")


def switch_tabs(app, ime, screen):
    """Consultar el IME tras cada cambio de pestaña, sin teclas que lo reactiven."""
    records = {}
    for name, key, title in (("first", "ctrl+n", "Untitled-1"), ("second", "ctrl+n", "Untitled-2"),
                             ("back", "ctrl+Next", "a.txt")):
        xd("key", "--delay", 80, key)
        wait(app, lambda: title in screen.title(), title, 0.05)
        sleep(0.25)
        records[name] = ask(ime)["active"]
    return records


def verify_tabs(records):
    if records != dict(first=True, second=True, back=True):
        raise ValueError(f"El método de entrada quedó inactivo al cambiar de pestaña · {records}")


def exercise(app, ime, path, first, *, edge=False, vertical=False):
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
    if vertical:
        xd("mousemove", 380, 295, "click", "--repeat", 12, "--delay", 45, 5)
        sleep(0.5)
        step("scrolled")
    step("preview", "preedit")
    step("cancelled", "cancel")
    if vertical:
        return records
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
    if edge:
        for name, action in (("edge", "End"), ("candidate", "preedit"), ("cancel", "cancel")):
            step(name, action)
        save("edge-file", first)
        step("return", "Home")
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
    tail = "\r\n".join(f"{i:03} texto" for i in range(2, 201)) if args.vertical else LONG
    original = (first + "\r\n" + tail + "\r\n").encode()
    path.write_bytes(original)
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
                    records = (switch_tabs(app, ime, screen) if args.tabs else
                               exercise(app, ime, path, first, edge=args.edge, vertical=args.vertical))
                    if args.vertical:
                        # La respuesta de la sonda precede a la entrega de Qt.
                        # No terminar el cliente con la cancelación en tránsito.
                        def cancelled():
                            trace = (out / "app.log").read_text(errors="replace")
                            _, event, rest = trace.partition('.preedit_string("", 0, 0)')
                            return event and (args.control or ".set_cursor_rectangle(" in rest)

                        wait(app, cancelled, "cancelación del IME", 0.05)
                        if path.read_bytes() != original:
                            raise ValueError("El archivo cambió durante la composición")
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
    if args.edge or args.vertical:
        records.update(edge_rectangles(trace, hidden=args.vertical))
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
    if args.tabs:
        if not args.control:
            verify_tabs(records)
    elif not args.control and args.vertical:
        verify_vertical(records)
    elif not args.control:
        verify_commits(records, first)
        if args.edge:
            verify_edge(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("probe", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--qt", type=Path)
    parser.add_argument("--vertical", action="store_true",
                        help="Componer tras desplazar la selección fuera de la pantalla")
    parser.add_argument("--tabs", action="store_true",
                        help="Comprobar que el método de entrada sigue activo al cambiar de pestaña")
    parser.add_argument("--edge", action="store_true",
                        help="Verificar el cursor provisional al final de una línea larga")
    parser.add_argument("--ideograph", action="store_true",
                        help="Sustituir 𠮷 por 月 para probar un cursor inmóvil con Noto CJK")
    parser.add_argument("--control", action="store_true",
                        help="Permitir los contextos atrasados del binario de referencia")
    args = parser.parse_args()
    if args.vertical and (args.edge or args.ideograph):
        parser.error("--vertical usa su propio documento de 200 filas")
    if args.tabs and (args.vertical or args.edge or args.ideograph):
        parser.error("--tabs es un recorrido independiente")
    if os.environ.get("VRS_PRIVATE_XVFB") != "1" or not os.environ.get("XAUTHORITY"):
        parser.error("Se requiere Xvfb privado")
    with TemporaryDirectory() as temp:
        measure(args, Path(temp))
