"""Relaciona los avisos de rutas AT-SPI con altas de la caché de Qt 6.8.2."""

from collections import Counter
import json
from pathlib import Path
import re
import sys


def summarize(lines):
    # Mantener el último tipo incluso después de la baja. El identificador se
    # puede reutilizar. No publicar nombres de documentos ni direcciones.
    roles = {}
    missing = Counter()
    for line in lines:
        entry = re.search(r"qt\.accessibility\.cache: insert - id: (\d+) .* role=(\w+)", line)
        if entry:
            key, role = entry.groups()
            if role == "Client" and 'name = "qt_scrollarea_viewport"' in line:
                role = "Viewport"
            roles[key] = role
        if "Could not find accessible on path:" in line:
            path = re.search(r"/org/a11y/atspi/accessible/(\d+)", line)
            missing[roles.get(path.group(1), "Unknown") if path else "Unknown"] += 1
    if not roles:
        raise ValueError("Se necesita QT_LOGGING_RULES=qt.accessibility.cache.debug=true")
    return dict(sorted(missing.items()))


if __name__ == "__main__":
    with Path(sys.argv[1]).open(encoding="utf8") as log:
        print(json.dumps(summarize(log), indent=2))
