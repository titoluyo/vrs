"""Pruebas de caja negra con un servidor Xvfb privado por caso."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
from time import monotonic, sleep
from PIL import ImageGrab
from fixture import prepare, files, verify, digest

CASES = [f"P{i:02}" for i in range(1, 7)]


def run(*args):
    return sp.check_output(list(map(str, args)), text=True, timeout=12).strip()


def wait(proc, condition, label, delay=0.002):
    end = monotonic() + 30
    while monotonic() < end:
        if proc.poll() is not None:
            raise RuntimeError(f"Salida inesperada {proc.returncode} en {label}")
        if result := condition():
            return result
        sleep(delay)
    raise TimeoutError(label)


def xd(*args):
    return run("xdotool", *args)


@contextmanager
def process(cmd, env, log):
    with log.open("xb") as stream:
        child = sp.Popen(
            cmd, env=env, stdout=stream, stderr=stream, start_new_session=True
        )
        try:
            yield child
        finally:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(timeout=5)
                except sp.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait(timeout=5)


class X11:
    def __init__(self, window):
        self.window = window

    def title(self):
        return xd("getwindowname", self.window)

    def focused(self):
        return xd("getwindowfocus") == self.window

    def resize(self, width, height):
        xd("windowsize", self.window, width, height)

    def capture(self, output):
        geometry = xd("getwindowgeometry", "--shell", self.window)
        dims = dict(line.split("=", 1) for line in geometry.splitlines())
        ImageGrab.grab(
            bbox=(0, 0, int(dims["WIDTH"]), int(dims["HEIGHT"])),
            xdisplay=os.environ["DISPLAY"],
        ).save(output)

    def seed(self, value=b"BASE"):
        sp.run(["xclip", "-selection", "clipboard"], input=value, check=True)

    def clipboard(self):
        return sp.check_output(
            ["xclip", "-selection", "clipboard", "-o"], timeout=5
        ).decode()


def scenario(case, code, screen, root, out, *, qt=False):
    events = []
    trace = []

    def act(*args):
        events.append(list(args))
        if args[0] == "windowsize":
            screen.resize(*args[2:])
        else:
            xd(*args)
        sleep(0.16)

    def key(*keys):
        act("key", "--delay", 85, *keys)

    def click(x, y, count=1):
        act("mousemove", x, y, "click", "--repeat", count, "--delay", 85, 1)

    def snap(step):
        if code and step in ("A", "B", "C"):
            deadline = monotonic() + 5
            while not screen.title().startswith(step.lower() + ".txt"):
                if monotonic() > deadline:
                    raise RuntimeError(f"{case}: no se abrió {step}. Revisar el foco")
                sleep(0.1)
        sleep(0.65)
        screen.capture(out / (step + ".png"))
        clip = screen.clipboard() if case == "P06" and step != "A" else None
        trace.append(
            dict(
                step=step,
                inputs=events.copy(),
                title=screen.title(),
                focus=screen.focused(),
                files=files(root),
                clipboard=clip,
            )
        )
        events.clear()
        (out / "trace.json").write_text(
            json.dumps(trace, ensure_ascii=False, indent=2), "utf8"
        )

    x = 94
    a, b = 129, 151
    if case == "P01":
        snap("start")
    if case in ("P02", "P03"):
        n = 1 if case == "P02" else 2
        click(x, a, n)
        snap("A")
        click(x, b, n)
        snap("B")
        click(92, 107)
        snap("folder")
        click(120, a, n)
        snap("C")
        if n == 1:
            click(403 if code or qt else 382, 53, 2)
            snap("pinned")
            click(x, b)
            sleep(1)
            click(510, 145)
            key("ctrl+Home")
            key("z")
            snap("edited")
        else:
            click(x, b)
            click(510, 145)
            key("ctrl+Home")
            click(x, b + b - a)
            snap("before")
            act("keydown", "ctrl", "key", "Tab")
            snap("held")
            act("keyup", "ctrl")
            snap("released")
            act("keydown", "ctrl", "key", "Tab", "key", "Escape", "keyup", "ctrl")
            snap("cancel")
        return
    click(x, a)
    sleep(2 if case == "P06" else 0.4)
    click(510, 145)
    key("ctrl+Home")
    snap("A")
    if case == "P01":
        for step, shortcut in [
            ("hidden", "ctrl+b"),
            ("visible", "ctrl+b"),
            ("panel", "ctrl+j"),
            ("restore", "ctrl+j"),
        ]:
            key(shortcut)
            snap(step)
        for width, height in [(820, 600), (1440, 960), (1280, 800)]:
            act("windowsize", screen.window, width, height)
            snap(str(width))
    elif case == "P04":
        for name, action in [("cancel", "Escape"), ("open", "Return")]:
            key("ctrl+p")
            key("c", "period", "t", "x", "t")
            snap("query-" + name)
            key(action)
            snap(name)
        key("F1")
        snap("palette")
        act(
            "type",
            "--delay",
            45,
            "Toggle Primary Side Bar Visibility" if code or qt else "explorador",
        )
        snap("filtered")
        key("Return")
        snap("action")
    elif case == "P05":
        key("ctrl+backslash")
        snap("split")
        key("ctrl+g", "1", "5", "0", "Return")
        snap("jump")
        key("ctrl+1", "ctrl+Home", "z")
        snap("edited")
        key("ctrl+2", "ctrl+z")
        snap("undo")
        key("ctrl+1", "ctrl+Home", "y", "ctrl+w")
        snap("closed")
        key("ctrl+s")
        snap("save")
    elif case == "P06":
        screen.seed()
        key("ctrl+shift+Right")
        snap("selection")
        key("ctrl+shift+x")
        snap("extensions")
        key("ctrl+1")
        snap("return")
        key("ctrl+x")
        snap("cut")
        key("ctrl+z")
        snap("undo")
        key("ctrl+k", "ctrl+s")
        snap("chord")
        if code or qt:
            key("ctrl+w")
        else:
            key("Escape")
        key("Multi_key", "apostrophe", "e")
        snap("compose")


def qt_window(title):
    deadline = monotonic() + 20
    while monotonic() < deadline:
        try:
            for item in xd(
                "search", "--onlyvisible", "--class", "^vrs-qt$"
            ).splitlines():
                if xd("getwindowname", item) == title:
                    return item
        except sp.CalledProcessError:
            pass
        sleep(0.1)
    raise TimeoutError(title)


def capture(args, setup=None, measure=None, *, arguments=(), reuse=None, close=False):
    out = args.output.resolve()
    root = prepare(out)
    if setup:
        setup(root)
    code = args.app == "code"
    qt = args.app == "qt"
    profile = reuse if reuse is not None else out
    home = profile / "home"
    if reuse is None:
        home.mkdir()
    env = dict(
        os.environ,
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_CACHE_HOME=str(home / ".cache"),
        LANG="C.UTF-8",
        LIBGL_ALWAYS_SOFTWARE="true",
        LP_NUM_THREADS="2",
    )
    if qt:
        env.update(QT_QPA_PLATFORM="xcb")
    cmd = [args.binary.resolve(), *arguments]
    if code:
        cmd += [
            "--disable-gpu",
            "--disable-workspace-trust",
            "--locale=en",
            "--skip-welcome",
            "--skip-release-notes",
            "--user-data-dir=" + str(profile / "profile"),
            "--extensions-dir=" + str(profile / "addons"),
        ]
        if args.container:
            cmd.append("--no-sandbox")
    run("setxkbmap", "us", "-option", "compose:ralt")
    with process(cmd + [root], env, out / "app.log") as proc:
        end = monotonic() + 30
        while monotonic() < end and proc.poll() is None:
            if qt:
                w = qt_window("project — VRS")
                break
            try:
                w = xd(
                    "search",
                    "--onlyvisible",
                    "--name",
                    "Visual Studio Code" if code else "vrs",
                ).splitlines()[-1]
                break
            except sp.CalledProcessError:
                sleep(0.2)
        else:
            raise RuntimeError(out / "app.log")
        xd("windowsize", w, 1280, 800, "windowmove", w, 0, 0, "windowfocus", w)
        xd("mousemove", 1250, 775)
        if code:
            while "project" not in xd("getwindowname", w):
                if monotonic() > end:
                    raise RuntimeError("Proyecto no cargado")
                sleep(0.2)
        sleep(6 if code else 1.5)
        if measure:
            measure(code, w, proc.pid, out)
        else:
            scenario(args.case, code, X11(w), root, out, qt=qt)
        if close:
            close_window(proc)


def close_window(proc):
    xd("key", "ctrl+shift+w")
    if proc.wait(timeout=20):
        raise RuntimeError("Salida anómala al cerrar la ventana")


def run_cases(entry, capture_case, **profile):
    parser = argparse.ArgumentParser()
    parser.add_argument("app", choices=["code", "vrs", "qt"])
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--container", action="store_true", help="Solo dentro de un contenedor aislado"
    )
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--cases", choices=CASES, nargs="+", default=CASES)
    args = parser.parse_args()
    if args.case:
        if not os.environ.get("VRS_PRIVATE_XVFB") or not os.environ.get("XAUTHORITY"):
            parser.error("Se requiere la pantalla privada del lanzador")
        capture_case(args)
    else:
        args.output.mkdir(parents=True, exist_ok=False)
        meta = dict(
            **profile,
            binary=digest(args.binary),
            revision=run("git", "rev-parse", "HEAD"),
            platform=run("uname", "-smr"),
            font=run("fc-match", "DejaVu Sans Mono"),
        )
        if args.app == "code":
            meta["builtin"] = verify(args.binary.parent / "resources/app")
            if os.uname().machine == "x86_64" and meta["builtin"] != json.loads(
                Path(__file__).with_name("builtin-linux.json").read_text("utf8")
            ):
                parser.error("Las extensiones integradas difieren de la referencia")
        (args.output / "meta.json").write_text(json.dumps(meta, indent=2))
        for case in args.cases:
            print(case, flush=True)
            sp.run(
                [
                    "xvfb-run",
                    "-a",
                    "-s",
                    "-screen 0 1440x960x24 -dpi 96",
                    sys.executable,
                    entry,
                    args.app,
                    args.binary,
                    args.output / case,
                    "--case",
                    case,
                ]
                + (["--container"] if args.container else []),
                env=dict(os.environ, VRS_PRIVATE_XVFB="1"),
                check=True,
            )


if __name__ == "__main__":
    run_cases(__file__, capture)
