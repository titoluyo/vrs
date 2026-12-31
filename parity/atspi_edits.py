"""Verifica las notificaciones de edición en la sesión privada de orca.sh."""

import json
import subprocess

KEYS = ("x", "ctrl+z", "ctrl+y", "BackSpace", "ctrl+z")


def check(states, *, detail=True):
    """Contrastar cada cambio con ambas vistas, incluida la que no tiene foco."""
    if len(states) != len(KEYS) + 1:
        return False
    previous = "one"
    for state, word in zip(states, ("one", "x", "one", "x", "", "x"), strict=True):
        expected = []
        if detail and previous != word:
            for action, text in (("delete", previous), ("insert", word)):
                if text:
                    expected.append([f"object:text-changed:{action}", 0, len(text), text])
        if len(state["rows"]) != 2 or len(state["events"]) != 2 * len(expected):
            return False
        groups = set()
        for view in state["rows"]:
            group = view["name"].rsplit(" ", 1)[-1]
            groups.add(group)
            active = group == "0"
            if not (view["editable"] and view["focused"] == active
                    and view["caret"] == len(word) + (0 if active else 5)
                    and view["selected"] == ("one" if active and word == "one" else "")
                    and view["text"] == word + " two\nhola café\ntres\n"):
                return False
            observed = [event[1:] for event in state["events"] if event[0] == group]
            if observed != expected:
                return False
        if groups != {"0", "3"}:
            return False
        previous = word
    return True


def sample():
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, GLib
    from atspi_probe import views

    changes = []
    states = []
    loop = GLib.MainLoop()

    def received(event, data):
        name = event.source.get_name()
        if name and name.startswith("Editor de texto reader.txt, grupo "):
            changes.append([name.rsplit(" ", 1)[-1], event.type,
                            event.detail1, event.detail2, event.any_data])

    def step():
        states.append(dict(rows=list(views(Atspi.get_desktop(0), Atspi)), events=changes.copy()))
        changes.clear()
        if len(states) > len(KEYS):
            loop.quit()
            return False
        key = KEYS[len(states) - 1]
        subprocess.run(["xdotool", "key", "--delay", "80", key], check=True, timeout=3)
        return True

    Atspi.init()
    listener = Atspi.EventListener.new(received, None)
    listener.register("object:text-changed")
    GLib.timeout_add(600, step)
    try:
        loop.run()
    finally:
        listener.deregister("object:text-changed")
    return states


if __name__ == "__main__":
    import sys
    data = sample()
    print(json.dumps(data, indent=2, ensure_ascii=False))
    if not check(data, detail="--control" not in sys.argv):
        raise SystemExit("Los eventos y el texto observado en las dos vistas difieren")
