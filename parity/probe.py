"""Captura y compara una secuencia corta de gestos en Xvfb privado."""

import argparse
import json
import os
from pathlib import Path
from time import monotonic, sleep

from PIL import Image

from fixture import digest, files, verify
from x11 import X11, capture, xd


def replay(screen, out, steps, *, first_title=None, settle=0.65):
    trace = []
    for step, args in steps.items():
        if args:
            xd(*args)
        sleep(settle)
        if not trace and first_title:
            deadline = monotonic() + 5
            while not screen.title().startswith(first_title):
                if monotonic() >= deadline:
                    raise TimeoutError(f"Título inicial inesperado · {screen.title()}")
                sleep(0.05)
        screen.capture(out / (step + ".png"))
        trace.append(
            dict(step=step, args=args, title=screen.title(), focus=screen.focused())
        )
    (out / "result.json").write_text(
        json.dumps(trace, ensure_ascii=False, indent=2), "utf8"
    )


def report(out, binary, steps, observe):
    if files(out / "project") != json.loads((out / "initial.json").read_text("utf8")):
        raise ValueError("La prueba alteró el proyecto")
    trace = json.loads((out / "result.json").read_text("utf8"))
    states = {}
    for sample, (step, args) in zip(trace, steps.items(), strict=True):
        if (
            sample["step"] != step
            or tuple(sample["args"]) != args
            or not sample["focus"]
        ):
            raise ValueError(f"Acciones o foco incorrectos en {step}")
        with Image.open(out / (step + ".png")) as image:
            states[step] = observe(image, sample["title"])
    return dict(binary=binary, project=files(out / "project"), states=states)


def run_probe(description, reference, exercise, analyze):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("app", choices=("code", "qt"))
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--container", action="store_true", help="Solo en un contenedor aislado"
    )
    args = parser.parse_args()
    if os.getenv("VRS_PRIVATE_XVFB") != "1" or not os.getenv("XAUTHORITY"):
        parser.error("Se requiere un servidor Xvfb privado")
    if args.app == "code" and verify(
        args.binary.resolve().parent / "resources/app"
    ) != json.loads(Path(__file__).with_name("builtin-linux.json").read_text("utf8")):
        parser.error("La referencia de Linux difiere")

    capture(args, measure=exercise)
    result = analyze(args.output, digest(args.binary))
    (args.output / "states.json").write_text(
        json.dumps(result, indent=2) + "\n", "utf8"
    )
    baseline = Path(__file__).parent / "phase76g" / reference / "ref1.json"
    control = json.loads(baseline.read_text("utf8"))
    if result["project"] != control["project"] or result["states"] != control["states"]:
        raise ValueError(f"El proyecto o los estados difieren de {baseline}")


def run(description, steps, observe, reference, prepare=None):
    def exercise(code, window, pid, out):
        if prepare:
            prepare()
        replay(X11(window), out, steps)

    def analyze(out, binary):
        return report(out, binary, steps, observe)

    run_probe(description, reference, exercise, analyze)
