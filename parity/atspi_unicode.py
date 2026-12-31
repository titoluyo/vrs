"""Lee la selección Unicode al cambiar de pestaña en la sesión privada de orca.sh."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import sleep

from atspi_keyboard import descendants
from orca_log import plain
from reader_files import SAMPLES, verify_samples, write_samples


def title(file):
    return f"Editor de texto {file}, grupo 0"


FIRST, SECOND = (title(file) + " text." for file, _, _ in SAMPLES)
ANNOUNCEMENTS = [FIRST, "🌍", SECOND, "東京", FIRST]


def reader_events(log):
    # Registrar el nombre preparado para voz y las consultas completas de
    # selección. Orca puede repetir la misma consulta al mover el cursor.
    events = []
    for line in plain(log).splitlines():
        title = re.search(r"SPEECH OUTPUT: '(Editor de texto .*?, grupo [0-9]+) text\.?'", line)
        selected = re.search(r"Selected text of \[text: '(.*?)'\] ?'(.*?)' \((\d+) ?- ?(\d+)\)", line)
        if title:
            events.append([title[1]])
        elif selected and selected[2] in {s[2] for s in SAMPLES}:
            row = [selected[1], selected[2], int(selected[3]), int(selected[4])]
            if not events or row != events[-1]:
                events.append(row)
    return events


def units(text):
    return len(text.encode("utf-16-le")) // 2


def check(record):
    states, events = [], []
    for index in (0, 1, 0):
        file, text, selected = SAMPLES[index]
        name = title(file)
        start = units(text[:text.index(selected)])
        end = start + units(selected)
        states.append(dict(name=name, text=text, editable=True, count=units(text),
                           selection=[start, end], caret=end, selected=selected))
        events.extend([[name], [name, selected, start, end]])
    return record == dict(states=states, orca=events)


def check_characters(index, rows):
    # Grafemas conocidos de los dos archivos, incluidos CRLF y el acento combinado.
    groups = [(*"uno ", "e\u0301", " ", "🌍", "\r\n", *"dos"),
              ("a", "🌍", "\r\n", "東", "京", "\r\n")][index]
    if "".join(groups) != SAMPLES[index][1]:
        raise ValueError("La muestra ya no corresponde al control de caracteres")
    empty = [-1, -1, ""]
    ranges = [empty]
    offset = 0
    for group in groups:
        end = offset + units(group)
        ranges.append([offset, end, group])
        offset = end
    ranges.append(empty)
    if len(rows) != offset:
        raise ValueError("Faltan posiciones en el control de caracteres")
    for i, (start, end, _) in enumerate(ranges[1:-1]):
        for at in range(start, end):
            if rows[at] != ranges[i:i + 3]:
                raise ValueError(f"Rango AT-SPI inesperado en la posición UTF-16 {at}")


def characters(atspi, text, index):
    rows = []
    for offset in range(units(SAMPLES[index][1])):
        results = (atspi.Text.get_text_before_offset(text, offset, atspi.TextBoundaryType.CHAR),
                   atspi.Text.get_string_at_offset(text, offset, atspi.TextGranularity.CHAR),
                   atspi.Text.get_text_after_offset(text, offset, atspi.TextBoundaryType.CHAR))
        rows.append([[r.start_offset, r.end_offset, r.content] for r in results])
    check_characters(index, rows)
    return rows


def check_phrases(index, rows):
    # No depender de la segmentación por palabras del japonés del SDK.
    first = "a" if index else "uno"
    line, following = SAMPLES[index][1].split("\r\n", 1)
    middle = units(line) + 2
    count = middle + units(following)
    empty = [-1, -1, ""]
    expected = dict(first=[0, len(first), first], sentence=[0, middle, line + "\r\n"],
                    next=[middle, count, following], end=empty, alias=empty)
    if index == 0:
        expected.update(accent=[4, 6, "e\u0301"], separator=[6, 11, " 🌍\r\n"],
                        last=[11, 14, "dos"], word_end=empty, word_alias=empty)
    if rows != expected:
        raise ValueError("El lector recibió una palabra u oración incorrecta")


def phrases(atspi, text, index):
    granularity = atspi.TextGranularity
    count = units(SAMPLES[index][1])

    def read(offset, kind):
        result = atspi.Text.get_string_at_offset(text, offset, kind)
        return [result.start_offset, result.end_offset, result.content]

    rows = dict(first=read(0, granularity.WORD), sentence=read(2, granularity.SENTENCE),
                next=read(count - 1, granularity.SENTENCE), end=read(count, granularity.SENTENCE),
                alias=read(-1, granularity.SENTENCE))
    if index == 0:
        rows.update(accent=read(5, granularity.WORD), separator=read(8, granularity.WORD),
                    last=read(11, granularity.WORD), word_end=read(count, granularity.WORD),
                    word_alias=read(-1, granularity.WORD))
    check_phrases(index, rows)
    return rows


def check_cursor(index, rows):
    # Las dos selecciones acaban justo antes del CRLF.
    expected = (
        [[7, 9, "🌍"], [9, 11, "\r\n"], [11, 12, "d"], [0, 11, "uno e\u0301 🌍\r\n"]],
        [[6, 7, "京"], [7, 9, "\r\n"], [-1, -1, ""], [5, 9, "東京\r\n"]],
    )
    if rows != expected[index]:
        raise ValueError("El lector no recuperó el texto del cursor activo")


def cursor(atspi, text, index):
    results = (atspi.Text.get_text_before_offset(text, -2, atspi.TextBoundaryType.CHAR),
               atspi.Text.get_string_at_offset(text, -2, atspi.TextGranularity.CHAR),
               atspi.Text.get_text_after_offset(text, -2, atspi.TextBoundaryType.CHAR),
               atspi.Text.get_string_at_offset(text, -2, atspi.TextGranularity.PARAGRAPH))
    rows = [[r.start_offset, r.end_offset, r.content] for r in results]
    check_cursor(index, rows)
    return rows


def snapshot(atspi, index):
    editor, = (node for node in descendants(atspi.get_desktop(0))
               if node.get_role() == atspi.Role.TEXT
               and node.get_state_set().contains(atspi.StateType.FOCUSED)
               and node.get_name().startswith("Editor de texto "))
    text = editor.get_text_iface()
    active = cursor(atspi, text, index)
    selection = atspi.Text.get_selection(text, 0) if atspi.Text.get_n_selections(text) else None
    start, end = (selection.start_offset, selection.end_offset) if selection else (0, 0)
    state = dict(name=editor.get_name(), text=atspi.Text.get_text(text, 0, -1),
                 editable=editor.get_state_set().contains(atspi.StateType.EDITABLE),
                 count=atspi.Text.get_character_count(text), selection=[start, end],
                 caret=atspi.Text.get_caret_offset(text),
                 selected=atspi.Text.get_text(text, start, end))
    return characters(atspi, text, index), phrases(atspi, text, index), active, state


def valid_removal(record):
    # Qt 6.8.2 usa -1 (posición desconocida) en todas las bajas de AT-SPI.
    return (record["before"] == [title(SAMPLES[1][0]), title(SAMPLES[0][0])]
            and record["after"] == [title(SAMPLES[0][0])]
            and record["survivor"] and len(record["events"]) == 1
            and record["events"][0]["same_bar"] and record["events"][0]["same_tab"]
            and record["events"][0]["index"] in (-1, 0))


def close_first_tab(atspi, send, delay):
    from gi.repository import GLib

    def tabs():
        return [node for node in descendants(atspi.get_desktop(0)) if node.get_role() == atspi.Role.PAGE_TAB]

    first, second = tabs()
    parent = first.get_parent()
    if parent.get_role() != atspi.Role.PAGE_TAB_LIST or parent != second.get_parent():
        raise ValueError("Las pestañas no pertenecen a la misma barra")
    before = [first.get_name(), second.get_name()]
    events = []

    def received(event, _data):
        events.append(dict(same_bar=event.source == parent, same_tab=event.any_data == first,
                           index=event.detail1))

    listener = atspi.EventListener.new(received, None)
    change = "object:children-changed:remove"
    listener.register(change)
    try:
        send(["ctrl+w"])
        loop = GLib.MainLoop()
        GLib.timeout_add(int(delay * 1000), loop.quit)
        loop.run()
    finally:
        listener.deregister(change)
    remaining = tabs()
    record = dict(before=before, after=[item.get_name() for item in remaining],
                  survivor=remaining == [second], events=events)
    with (Path.home() / "removal.json").open("x", encoding="utf8") as stream:
        print(json.dumps(record, indent=2, ensure_ascii=False), file=stream)
    if not valid_removal(record):
        raise ValueError("AT-SPI no identificó la barra, la pestaña retirada o su vecina")


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    Atspi.init()
    def send(keys):
        subprocess.run(["xdotool", "key", "--delay", "90", *keys], check=True, timeout=5)

    result, readings, phrases_read, cursors = [], [], [], []
    speech = os.environ.get("VRS_VOICE") == "1"
    for index, keys in [
        (0, ["ctrl+Home"] + ["Right"] * 4 + ["shift+Right"] * 3),
        (1, ["ctrl+Page_Up", "ctrl+Home", "Down", "Home", "shift+Right", "shift+Right"]),
        (0, ["ctrl+w"]),
    ]:
        # El primer Ctrl puede cortar el anuncio inicial antes de que Orca lea el editor.
        sleep(1.5 if speech and not result else 0.5)
        if speech and keys[0] == "ctrl+Home":
            # Con las tres pulsaciones seguidas Orca puede agrupar «é 🌍».
            # Dejar que anuncie el espacio antes de seleccionar el globo.
            send(keys[:-1])
            sleep(1)
            keys = keys[-1:]
        elif speech and keys[0] == "ctrl+Page_Up":
            # Dejar terminar el anuncio del segundo editor antes de mover el cursor.
            send(keys[:1])
            sleep(1.5)
            send(keys[1:4])
            sleep(1)
            # Seleccionar ambos ideogramas en un solo gesto de teclado.
            keys = ["shift+End"]
        delay = 1.5 if speech else 0.8
        if keys == ["ctrl+w"]:
            close_first_tab(Atspi, send, delay)
        else:
            send(keys)
            sleep(delay)
        ranges, items, active, state = snapshot(Atspi, index)
        cursors.append(active)
        readings.append(ranges)
        phrases_read.append(items)
        result.append(state)
    with (Path.home() / "cursor.json").open("x", encoding="utf8") as stream:
        print(json.dumps(cursors, ensure_ascii=False), file=stream)
    with (Path.home() / "phrases.json").open("x", encoding="utf8") as stream:
        print(json.dumps(phrases_read, indent=2, ensure_ascii=False), file=stream)
    with (Path.home() / "characters.json").open("x", encoding="utf8") as stream:
        print(json.dumps(readings, ensure_ascii=False), file=stream)
    return result


if __name__ == "__main__":
    if os.environ.get("VRS_FILES") != "unicode":
        raise SystemExit("Ejecutar mediante VRS_FILES=unicode en parity/orca.sh")
    if sys.argv[1:] == ["--fixture"]:
        write_samples(Path.home())
    else:
        states = sample()
        log = (Path.home() / "orca.log").read_text("utf8")
        record = dict(states=states, orca=reader_events(log))
        print(json.dumps(record, indent=2, ensure_ascii=False))
        if not check(record):
            raise SystemExit("Revisar los rangos, los nombres anunciados y el retorno a la selección")
        verify_samples(Path.home())
