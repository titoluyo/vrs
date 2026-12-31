"""Contrasta los dos clientes Wayland y la voz de Orca con la muestra de dos grupos."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from orca_voice import complete, utterances

FIRST = "Editor de texto reader.txt, grupo 0 text"
SECOND = "Editor de texto reader.txt, grupo 3 text"
MESSAGES = [FIRST, SECOND, "hola café", FIRST, "one", "selected", FIRST, "Keyboard Shortcuts text", FIRST]
OUTPUTS = ("views", "views-geometry", "keyboard", "restored", "restored-geometry")


def wayland(reader, qt):
    for trace in (reader, qt):
        if not re.search(r'(?:zxdg_output_v1|wl_output)#\d+\.name\("HEADLESS-1"\)', trace):
            raise ValueError("Falta la salida virtual de Wayland")
    for name in ("enter", "key"):
        if not re.search(rf"wl_keyboard#\d+\.{name}\(", qt):
            raise ValueError(f"Sin evento wl_keyboard.{name}")
    if re.search(r"wl_keyboard#\d+\.leave\(", qt):
        raise ValueError("El teclado perdió el foco")
    if "Received text event for invalid interface" in qt:
        raise ValueError("Evento de texto con interfaz inválida")


def protocol(reader, qt, events):
    wayland(reader, qt)
    for pattern in (
        r"reader.txt, grupo 3.*reports caret offset of 8\b",
        r"Selected text of.*reader.txt, grupo 0.*'one' \(0 *- *3\)",
        r"Locus of focus.*Keyboard Shortcuts",
    ):
        match = re.search(pattern, events)
        if not match:
            raise ValueError(f"Falta el evento de Orca {pattern}")
        events = events[match.end():]
    direct = True
    for name in re.findall(r"Locus of focus is (.+)", events):
        if "reader.txt, grupo 0" in name:
            return direct
        if "Keyboard Shortcuts" not in name:
            direct = False
    raise ValueError("No se observó el retorno del foco")


def tab_events(events):
    # En esta secuencia solo se divide y se regresa al editor. No se pulsan pestañas.
    return dict(
        selection=events.count("Dequeued object:selection-changed for [page tab list"),
        focus=events.count("Locus of focus is [page tab:"),
        speech=len(re.findall(r"SPEECH OUTPUT: '[^']* page tab\.?'", events)),
    )


def tab_return(events):
    # El editor retirado puede seguir en la caché como texto sin nombre.
    start = re.search(r"Locus of focus is .*Untitled-1, grupo 0", events)
    if not start:
        raise ValueError("Falta el editor nuevo")
    tail = events[start.end():]
    other = 0
    for name in re.findall(r"Locus of focus is (.+)", tail):
        if "reader.txt, grupo 0" in name:
            break
        if "Untitled-1, grupo 0" not in name and not name.startswith("[text ("):
            other += 1
    else:
        raise ValueError("No se observó la vuelta a reader.txt")
    if not re.search(r"Selected text of.*reader.txt, grupo 0.*'one' \(0 *- *3\)", tail):
        raise ValueError("Orca no recuperó la selección de one")
    return dict(other_focus=other, position_speech=len(re.findall(
        r"SPEECH OUTPUT: .*Ir a la línea o columna button", tail
    )))


def group_return(events, survivor):
    name = survivor["name"]
    line = "one two" if survivor["selected"] else "hola café"
    if not any(name in target for target in re.findall(r"Locus of focus is (.+)", events)):
        raise ValueError("Orca no enfocó el grupo que queda abierto")
    for text in (name + " text", line):
        if f"SPEECH OUTPUT: '{text}'" not in events:
            raise ValueError(f"Falta el anuncio de {text}")
    return dict(
        button_focus=events.count("Locus of focus is [button:"),
        desktop_warnings=events.count("is not in the accessible desktop"),
    )


def announcements(log, pcm):
    records = []
    for text, block, audio in utterances(log, pcm):
        text = text.removesuffix("\n")
        if text not in MESSAGES:
            continue
        if "playback thread detected stop." in block:
            records.append(dict(message=text, interrupted=True))
        else:
            records.append(complete(text, block, audio))
    return records


def report(root, binary, delay):
    def read(path):
        return (root / path).read_text("utf8")

    qt = read("qt.log")
    events = read("orca.log")
    direct = protocol(read("reader.log"), qt, events)
    voice = announcements(read("log/speech-dispatcher.log"), (root / "voice.raw").read_bytes())
    return dict(
        binary=sha256(binary.read_bytes()).hexdigest(),
        delay_ms=delay,
        direct_focus=direct,
        tabs=tab_events(events),
        sha256={name: sha256((root / f"{name}.json").read_bytes()).hexdigest() for name in OUTPUTS},
        window_destroy=qt.count('Subscription string not handled: "Window:Destroy:"'),
        voice=voice,
    )


if __name__ == "__main__":
    root, binary = Path(sys.argv[1]), Path(sys.argv[2])
    if sys.argv[3] in ("close", "tabs"):
        wayland((root / "reader.log").read_text("utf8"), (root / "qt.log").read_text("utf8"))
        events = (root / "orca.log").read_text("utf8")
        if sys.argv[3] == "close":
            survivor, = json.loads((root / "last.json").read_bytes())
            start = int((root / "offset").read_text("ascii"))
            change = group_return("\n".join(events.splitlines()[start:]), survivor)
            print(json.dumps(dict(binary=sha256(binary.read_bytes()).hexdigest(),
                                  survivor=survivor, **change), indent=2, ensure_ascii=False))
            if change["button_focus"]:
                raise SystemExit("Orca pasó por un botón al cerrar el grupo")
            raise SystemExit(0)
        change = tab_return(events)
        print(json.dumps(dict(binary=sha256(binary.read_bytes()).hexdigest(),
                              action=sha256((root / "tabs.json").read_bytes()).hexdigest(),
                              **change), indent=2))
        if any(change.values()):
            raise SystemExit("Orca pasó por otro control al activar una pestaña")
        raise SystemExit(0)
    data = report(root, binary, int(sys.argv[3]))
    print(json.dumps(data, indent=2, ensure_ascii=False))
    if data["tabs"]["focus"] or data["tabs"]["speech"]:
        raise SystemExit("Orca desvió el foco o anunció una pestaña al dividir")
    if not data["direct_focus"]:
        raise SystemExit("Orca pasó por otro control al cerrar los atajos")
    if [item["message"] for item in data["voice"]] != MESSAGES:
        raise SystemExit("Secuencia de anuncios de los grupos incompleta o incorrecta")
    if any(item.get("interrupted") for item in data["voice"]):
        raise SystemExit("Orca interrumpió un anuncio de la secuencia")
