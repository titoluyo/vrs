"""Repetir solo la condición con primera edición más lenta en Sway."""

import argparse
import json
from pathlib import Path

from Xlib import display

from fixture import digest
from transition import measure
from varied import order, session, varied


def repeat(control, candidate):
    yield dict(control=digest(control), qt=digest(candidate))
    data = varied()
    server = display.Display()
    try:
        for offset in (0, 4):
            for n, label in order():
                binary = control if label == "before" else candidate
                with session(binary, True) as (path, cmd, env, screen):
                    result = measure(server, cmd, env, path, data, "aurora", True, screen)
                yield dict(round=offset + n, build=label, **result)
    finally:
        server.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    for sample in repeat(args.control, args.candidate):
        print(json.dumps(sample), flush=True)
