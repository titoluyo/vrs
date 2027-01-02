"""Publicar la serie completa dentro del límite de cada anotación de Actions."""

import json

PREFIX = "VRS memory "
LIMIT = 4096
CHUNK = 6


def notices(data):
    if "documents" in data:
        rows = data["rows"]
        if len(rows) != 24:
            raise ValueError("Faltan procesos del ensayo de crecimiento")
        chunks = [dict(data, offset=i, rows=rows[i:i + CHUNK]) for i in range(0, len(rows), CHUNK)]
    else:
        chunks = [data]
    messages = [PREFIX + json.dumps(chunk, separators=(",", ":")) for chunk in chunks]
    if any(len(message.encode()) > LIMIT for message in messages):
        raise ValueError("La serie excede el tamaño de una anotación")
    return messages


def series(messages):
    chunks = [json.loads(m.removeprefix(PREFIX)) for m in messages if m.startswith(PREFIX)]
    if len(chunks) == 1 and "offset" not in chunks[0]:
        return chunks[0]
    if len(chunks) != 4:
        raise ValueError("Faltan partes de la serie de memoria")
    chunks.sort(key=lambda item: item["offset"])
    data = {k: v for k, v in chunks[0].items() if k not in ("rows", "offset")}
    rows = []
    for chunk in chunks:
        if chunk.pop("offset") != len(rows):
            raise ValueError("Parte repetida o desordenada")
        part = chunk.pop("rows")
        if len(part) != CHUNK or chunk != data:
            raise ValueError("Se mezclaron procesos o paquetes")
        rows.extend(part)
    return dict(data, rows=rows)
