"""Los seis casos en clientes Wayland de Sway anidado sobre un Xvfb privado."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from sway_session import CONFIG, nested
from transition import configure, wait
from x11 import close_window, process, run, run_cases, scenario, xd


def exercise(args, runtime, setup=None, measure=None, *, reuse=None, close=False):
    out = args.output.resolve()
    code = args.app == "code"
    qt = args.app == "qt"
    path, cmd, env = configure(
        out, args.app, args.binary.resolve(), "base", args.container, reuse=reuse
    )
    if setup:
        setup(path.parent)
    compose = measure is None and args.case == "P06"
    with nested(out, runtime, env, compose=compose) as screen:
        if code:
            cmd.append("--ozone-platform=wayland")
        with process(cmd + [path.parent], env, out / "app.log") as app:
            wait(
                app,
                lambda: "project" in screen.title() if code or qt else screen.title(),
                "proyecto",
                0.2,
            )
            sleep(6 if code else 1.5)
            if not screen.focused():
                raise ValueError("Sin foco inicial")
            if measure:
                result = measure(code, screen, app.pid, out)
                if close:
                    close_window(app)
                return result
            scenario(args.case, code, screen, path.parent, out, qt=qt)
            if args.case == "P06":
                # Comprobación posterior a la última captura del escenario.
                original = path.read_bytes()
                xd("key", "--delay", 85, "ctrl+s")
                wait(
                    app,
                    lambda: path.exists() and path.read_bytes() != original,
                    "guardar composición",
                    0.05,
                )
                sleep(0.3)
                saved = path.read_bytes()
                result = dict(
                    first_line=saved.splitlines()[0].decode(),
                    composed=saved == "é".encode() + original.removeprefix(b"001"),
                )
                (out / "after-compose.json").write_text(
                    json.dumps(result, ensure_ascii=False, indent=2), "utf8"
                )


def capture(args, setup=None, measure=None, *, reuse=None, close=False):
    with TemporaryDirectory() as temp:
        exercise(args, Path(temp), setup, measure, reuse=reuse, close=close)


if __name__ == "__main__":
    run_cases(__file__, capture, compositor=run("sway", "-v"), config=CONFIG)
