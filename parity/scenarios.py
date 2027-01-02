"""Secuencia común P01–P06. El adaptador resuelve entrada, geometría y observación."""

CASES = [f"P{i:02}" for i in range(1, 7)]


def play(case, app, ui):
    if case not in CASES or app not in ("code", "qt", "vrs"):
        raise ValueError("Caso o aplicación sin secuencia de paridad")
    if case in ("P02", "P03"):
        tabs(case, ui)
        return
    if case == "P01":
        ui.snap("start")
    ui.click("a")
    ui.pause(2 if case == "P06" else 0.4)
    ui.click("editor")
    ui.key("ctrl+Home")
    ui.snap("A")
    if case == "P01":
        window(ui)
    elif case == "P04":
        quick_open(ui, app)
    elif case == "P05":
        groups(ui)
    else:
        clipboard(ui, app)


def window(ui):
    for step, shortcut in [
        ("hidden", "ctrl+b"), ("visible", "ctrl+b"),
        ("panel", "ctrl+j"), ("restore", "ctrl+j"),
    ]:
        ui.key(shortcut)
        ui.snap(step)
    for width, height in [(820, 600), (1440, 960), (1280, 800)]:
        ui.resize(width, height)
        ui.snap(str(width))


def tabs(case, ui):
    count = 1 if case == "P02" else 2
    for target, step in (("a", "A"), ("b", "B"), ("folder", "folder"), ("c", "C")):
        ui.click(target, 1 if target == "folder" else count)
        ui.snap(step)
    if case == "P02":
        ui.click("preview", 2)
        ui.snap("pinned")
        ui.click("a-expanded")
        ui.pause(1)
        ui.click("editor")
        ui.key("ctrl+Home")
        ui.key("z")
        ui.snap("edited")
    else:
        ui.click("a-expanded")
        ui.click("editor")
        ui.key("ctrl+Home")
        ui.click("b-expanded")
        ui.snap("before")
        ui.switch("hold")
        ui.snap("held")
        ui.switch("release")
        ui.snap("released")
        ui.switch("cancel")
        ui.snap("cancel")


def quick_open(ui, app):
    for name, action in [("cancel", "Escape"), ("open", "Return")]:
        ui.key("ctrl+p")
        ui.key("c", "period", "t", "x", "t")
        ui.snap("query-" + name)
        ui.key(action)
        ui.snap(name)
    ui.key("F1")
    ui.snap("palette")
    ui.type_text("explorador" if app == "vrs" else "Toggle Primary Side Bar Visibility")
    ui.snap("filtered")
    ui.key("Return")
    ui.snap("action")


def groups(ui):
    for step, keys in [
        ("split", ("ctrl+backslash",)),
        ("jump", ("ctrl+g", "1", "5", "0", "Return")),
        ("edited", ("ctrl+1", "ctrl+Home", "z")),
        ("undo", ("ctrl+2", "ctrl+z")),
        ("closed", ("ctrl+1", "ctrl+Home", "y", "ctrl+w")),
        ("save", ("ctrl+s",)),
    ]:
        ui.key(*keys)
        ui.snap(step)


def clipboard(ui, app):
    ui.seed()
    for step, keys in [
        ("selection", ("ctrl+shift+Right",)),
        ("extensions", ("ctrl+shift+x",)),
        ("return", ("ctrl+1",)),
        ("cut", ("ctrl+x",)),
        ("undo", ("ctrl+z",)),
        ("chord", ("ctrl+k", "ctrl+s")),
    ]:
        ui.key(*keys)
        ui.snap(step)
    ui.key("Escape" if app == "vrs" else "ctrl+w")
    ui.compose()
    ui.snap("compose")
