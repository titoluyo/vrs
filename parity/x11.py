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
from scenarios import CASES, play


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


class LinuxScenario:
    def __init__(self, case, app, screen, root, out):
        self.case, self.app, self.screen = case, app, screen
        self.root, self.out = root, out
        self.events = []
        self.trace = []

    def act(self, *args):
        self.events.append(list(args))
        if args[0] == "windowsize":
            self.screen.resize(*args[2:])
        else:
            xd(*args)
        sleep(0.16)

    def key(self, *keys):
        self.act("key", "--delay", 85, *keys)

    def click(self, target, count=1):
        x, y = {
            "a": (94, 129), "b": (94, 151), "folder": (92, 107), "c": (120, 129),
            "a-expanded": (94, 151), "b-expanded": (94, 173), "editor": (510, 145),
            "preview": (382 if self.app == "vrs" else 403, 53),
        }[target]
        self.act("mousemove", x, y, "click", "--repeat", count, "--delay", 85, 1)

    def resize(self, width, height):
        self.act("windowsize", self.screen.window, width, height)

    def switch(self, mode):
        self.act(*{
            "hold": ("keydown", "ctrl", "key", "Tab"),
            "release": ("keyup", "ctrl"),
            "cancel": ("keydown", "ctrl", "key", "Tab", "key", "Escape", "keyup", "ctrl"),
        }[mode])

    def type_text(self, text):
        self.act("type", "--delay", 45, text)

    def compose(self):
        self.key("Multi_key", "apostrophe", "e")

    def seed(self):
        self.screen.seed()

    def pause(self, seconds):
        sleep(seconds)

    def snap(self, step):
        if self.app == "code" and step in ("A", "B", "C"):
            deadline = monotonic() + 5
            while not self.screen.title().startswith(step.lower() + ".txt"):
                if monotonic() > deadline:
                    raise RuntimeError(f"{self.case}: no se abrió {step}. Revisar el foco")
                sleep(0.1)
        sleep(0.65)
        self.screen.capture(self.out / (step + ".png"))
        clip = self.screen.clipboard() if self.case == "P06" and step != "A" else None
        self.trace.append(
            dict(
                step=step,
                inputs=self.events.copy(),
                title=self.screen.title(),
                focus=self.screen.focused(),
                files=files(self.root),
                clipboard=clip,
            )
        )
        self.events.clear()
        (self.out / "trace.json").write_text(
            json.dumps(self.trace, ensure_ascii=False, indent=2), "utf8"
        )


def scenario(case, code, screen, root, out, *, qt=False):
    app = "code" if code else "qt" if qt else "vrs"
    play(case, app, LinuxScenario(case, app, screen, root, out))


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
