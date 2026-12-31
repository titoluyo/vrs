"""Verificación sin escritorio de las sondas de Orca y AT-SPI en Linux."""

import hashlib
import json
from pathlib import Path
import unittest

import atspi_edits
import atspi_geometry
import atspi_panels
import atspi_probe
import atspi_scroll
import atspi_tabs
import orca_wayland

ROOT = Path(__file__).parent / "phase76g" / "orca"


def read(name):
    return json.loads((ROOT / name).read_text("utf8"))


class TestOrca(unittest.TestCase):
    def test_read_outside_visible_area(self):
        base = "../scale/reveal/"
        before = read(base + "control.json")
        after = read(base + "candidate.json")
        self.assertFalse(atspi_scroll.check(before))
        self.assertTrue(before[0]["accepted"])
        self.assertFalse(before[0]["first"])
        self.assertTrue(atspi_scroll.check(after))
        for change in (
            dict(selection=[1, 3]),
            dict(cursor=0),
            dict(focused=False),
            dict(last=False),
        ):
            self.assertFalse(atspi_scroll.check([{**after[0], **change}, *after[1:]]))
        record = read(base + "reader.json")
        self.assertEqual(
            record["control"], read("../runtime/packages.json")["vrs-qt"]["binary"]
        )
        self.assertNotEqual(record["candidate"], record["control"])
        digest = hashlib.sha256(
            (ROOT / base / "candidate.json").read_text("utf8").encode("utf8")
        ).hexdigest()
        for n in (1, 2, 3):
            for mode in ("x11", "wayland"):
                run = record["runs"][f"{n}-{mode}"]
                self.assertEqual(run["sha256"], digest)
                self.assertIn("'one' (0-3)", run["selection"])
                if mode == "wayland":
                    self.assertIn("wl_keyboard", run["protocol"][-1])

    def test_two_views(self):
        self.assertTrue(atspi_probe.check(read("views.json")))
        self.assertEqual(read("views.json"), read("restored.json"))
        self.assertEqual(read("keyboard.json"), read("../scale/orca/keyboard.json"))
        before = read("views-geometry.json")
        after = read("restored-geometry.json")
        self.assertTrue(atspi_geometry.check(before))
        self.assertTrue(atspi_geometry.check(after))
        for group in before:
            self.assertGreater(after[group][0]["box"][0], before[group][0]["box"][0])

    def test_selection_belongs_to_original_group(self):
        left, right = read("views.json")
        self.assertTrue(atspi_probe.check([right, left]))
        left["name"], right["name"] = right["name"], left["name"]
        self.assertFalse(atspi_probe.check([left, right]))

    def test_wayland_requires_both_clients_and_direct_focus(self):
        output = 'zxdg_output_v1#22.name("HEADLESS-1")'
        qt = output + "\nwl_keyboard#23.enter(1)\nwl_keyboard#23.key(2)"
        events = """reader.txt, grupo 3 reports caret offset of 8.
Selected text of reader.txt, grupo 0 'one' (0 - 3)
Locus of focus is Keyboard Shortcuts
Locus of focus is reader.txt, grupo 0"""
        check = orca_wayland.protocol
        self.assertTrue(check(output, qt, events))
        indirect = events.replace("Shortcuts", "Shortcuts\nLocus of focus is position button")
        self.assertFalse(check(output, qt, indirect))
        for reader, trace, log in (
            ("", qt, events),
            (output, qt.replace(output, ""), events),
            (output, qt + "\nwl_keyboard#23.leave(3)", events),
            (output, qt.replace(".key", ".repeat_info"), events),
            (output, qt, events.replace("offset of 8", "offset of 80")),
            (output, qt, events.replace("Selected text", "No selection")),
            (output, qt, events.replace("focus is reader.txt", "focus is other.txt")),
        ):
            with self.assertRaises(ValueError):
                check(reader, trace, log)

    def test_wayland_measurements_compare_the_same_two_views(self):
        data = read("sway/runs.json")
        self.assertNotEqual(data["binaries"]["control"], data["binaries"]["candidate"])
        self.assertEqual(data["messages"], orca_wayland.MESSAGES)
        for name in orca_wayland.OUTPUTS:
            path = ("sway/" if "-geometry" in name else "") + name + ".json"
            if "-geometry" in name:
                self.assertTrue(atspi_geometry.check(read(path)))
            digest = hashlib.sha256((ROOT / path).read_text("utf8").encode()).hexdigest()
            self.assertEqual(data["sha256"][name], digest)
        for binary in data["binaries"]:
            runs = [r for r in data["runs"] if r["binary"] == binary]
            for delay in (300, 2300):
                self.assertGreaterEqual(sum(r["delay_ms"] == delay for r in runs), 3)
            for run in runs:
                self.assertEqual(run["direct_focus"], binary == "candidate")
                self.assertEqual(run["position_events"] == 0, run["direct_focus"])
                self.assertEqual(len(run["voice"]), len(data["messages"]))
                for sample in run["voice"]:
                    if sample is not None:
                        self.assertGreaterEqual(sample[0], 200)
                        self.assertTrue(0 < sample[1] <= 32768)

    def test_tab_action_restores_the_two_cursors(self):
        action = read("tabs/action.json")
        self.assertTrue(atspi_tabs.check(action))
        for change in (
            dict(focused_tabs=[1, 0]),
            dict(close_buttons=[3, 2]),
            dict(action=""),
            dict(after=action["before"]),
        ):
            self.assertFalse(atspi_tabs.check({**action, **change}))
        action["editors"][0]["caret"] = 0
        self.assertFalse(atspi_tabs.check(action))

    def test_tab_selection_and_focus_are_independent(self):
        events = """Dequeued object:selection-changed for [page tab list (0x1)]
Locus of focus is [page tab: 'reader.txt']
SPEECH OUTPUT: 'reader.txt page tab'
Locus of focus is [page tab: 'reader.txt']"""
        self.assertEqual(orca_wayland.tab_events(events), dict(selection=1, focus=2, speech=1))
        data = read("tabs/runs.json")
        previous = read("sway/runs.json")
        self.assertEqual(data["sha256"], previous["sha256"])
        self.assertEqual(data["binaries"]["control"], previous["binaries"]["candidate"])
        self.assertNotEqual(data["binaries"]["control"], data["binaries"]["candidate"])
        action = (ROOT / "tabs/action.json").read_text("utf8")
        self.assertEqual(data["actions"], [hashlib.sha256(action.encode()).hexdigest()] * 3)
        for binary in ("control", "candidate"):
            for delay in (300, 2300):
                series = [r for r in data["runs"] if r["binary"] == binary and r["delay_ms"] == delay]
                self.assertEqual([r["attempt"] for r in series], [1, 2, 3])
                for run in series:
                    for event in ("selection", "focus", "speech"):
                        self.assertEqual(run[event] > 0, binary == "control")
                    self.assertTrue(all(1 <= n <= len(orca_wayland.MESSAGES) for n in run["interrupted"]))

    def test_tab_return_requires_focus_and_selection(self):
        start = "Locus of focus is [text: 'Editor de texto Untitled-1, grupo 0']\n"
        status = ("Locus of focus is [button: 'Ln 1, Col 4']\n"
                  "SPEECH OUTPUT: 'Ln 1, Col 4 · Ir a la línea o columna button'\n")
        end = "Locus of focus is [text: 'Editor de texto reader.txt, grupo 0']\n"
        selection = "Selected text of reader.txt, grupo 0 'one' (0 - 3)\n"
        check = orca_wayland.tab_return
        self.assertEqual(check(start + status + end + selection),
                         dict(other_focus=1, position_speech=1))
        self.assertEqual(check(start + "Locus of focus is [text (0x0)]\n" + end + selection),
                         dict(other_focus=0, position_speech=0))
        for incomplete in (end + selection, start + selection, selection + start + end):
            with self.assertRaises(ValueError):
                check(incomplete)

    def test_tab_return_compares_the_same_action(self):
        earlier = read("tabs/runs.json")
        data = read("tabs/return.json")
        self.assertEqual(data["control"][0]["binary"], earlier["binaries"]["candidate"])
        self.assertNotEqual(data["control"][0]["binary"], data["candidate"][0]["binary"])
        for label, count in (("control", 2), ("candidate", 0)):
            rows = data[label]
            self.assertEqual([row["action"] for row in rows], earlier["actions"])
            for row in rows:
                self.assertEqual(row["binary"], rows[0]["binary"])
                self.assertEqual(row["other_focus"], count)
                self.assertEqual(row["position_speech"], int(count > 0))

    def test_closing_a_group_keeps_only_its_neighbor(self):
        record = read("close/runs.json")
        previous = read("tabs/return.json")
        self.assertEqual(record["control"], previous["candidate"][0]["binary"])
        self.assertNotEqual(record["control"], record["candidate"])
        for closed in (1, 2):
            rows = read(f"close/keep-{3 - closed}.json")
            self.assertTrue(atspi_probe.check(rows, closed))
            self.assertFalse(atspi_probe.check(rows, 3 - closed))
            self.assertFalse(atspi_probe.check(read("views.json"), closed))
            self.assertFalse(atspi_probe.check([{**rows[0], "focused": False}], closed))
            self.assertFalse(atspi_probe.check([{**rows[0], "caret": 0}], closed))
            runs = [r for r in record["runs"] if r["closed"] == closed]
            self.assertEqual([r["attempt"] for r in runs], [0, 1, 2, 3])
            for run in runs:
                self.assertEqual(run["button_focus"], 0)
                self.assertGreaterEqual(run["desktop_warnings"], 0)

    def test_close_requires_the_surviving_line_and_editor(self):
        survivor, = read("close/keep-2.json")
        name = survivor["name"]
        focus = f"Locus of focus is [text: '{name}']\n"
        label = f"SPEECH OUTPUT: '{name} text'\n"
        line = "SPEECH OUTPUT: 'hola café'\n"
        button = "Locus of focus is [button: 'Ln 1']\n"
        check = orca_wayland.group_return
        self.assertEqual(check(button + focus + label + line, survivor)["button_focus"], 1)
        for trace in (focus + label, label + line, focus + line, focus + label + "one two"):
            with self.assertRaises(ValueError):
                check(trace, survivor)

    def test_toggle_changes_both_the_button_and_editor_space(self):
        steps = read("../panel-buttons/panels.json")
        self.assertTrue(atspi_panels.check(steps))
        self.assertFalse(atspi_panels.check(steps[:-1]))
        for change in (
            dict(checked=steps[2]["checked"]),
            dict(size=steps[2]["size"]),
            dict(size=[steps[2]["size"][0], 300]),
            dict(size=[0, steps[2]["size"][1]]),
        ):
            state = {**steps[3], **change}
            self.assertFalse(atspi_panels.check([*steps[:3], state, *steps[4:]]))

    def test_mismatched_corner(self):
        cells = read("views-geometry.json")
        cells["0"][0]["hits"][-1] = 1
        self.assertFalse(atspi_geometry.check(cells))

    def test_orca_events(self):
        record = read("runs.json")
        self.assertEqual(record["binary"], read("../scale/meta.json")["binary"])
        expected = {
            p.name: hashlib.sha256(p.read_text("utf8").encode("utf8")).hexdigest()
            for p in ROOT.glob("*.json")
            if p.name != "runs.json"
        }
        for platform in ("x11", "wayland"):
            for n in range(1, 4):
                with self.subTest(platform=platform, attempt=n):
                    row = record["runs"][f"{platform}-{n}"]
                    self.assertEqual(row["sha256"], expected)
                    move, table, selection, focus = row["observed"]
                    self.assertIn("grupo 3", move)
                    self.assertIn("caret offset of 8", move)
                    self.assertIn("Keyboard Shortcuts", table)
                    self.assertIn("'one' (0-3)", selection)
                    self.assertIn("grupo 0", focus)
                    for warning in row["warnings"]:
                        self.assertIn("Window:Destroy:", warning)
                    if platform == "wayland":
                        title, enter, key = row["protocol"]
                        self.assertIn('set_title("reader.txt', title)
                        self.assertRegex(enter, r"wl_keyboard#\d+\.enter\(")
                        self.assertRegex(key, r"wl_keyboard#\d+\.key\(")


class TestEditEvents(unittest.TestCase):
    def test_two_views_undo_redo(self):
        control = read("../edits/control.json")
        candidate = read("../edits/candidate.json")
        self.assertTrue(atspi_edits.check(control, detail=False))
        self.assertFalse(atspi_edits.check(control))
        self.assertTrue(atspi_edits.check(candidate))
        self.assertEqual([s["rows"] for s in control], [s["rows"] for s in candidate])
        for i, value in ((0, "3"), (1, "object:text-changed:insert"), (2, 1), (3, 42), (4, "bad")):
            different = read("../edits/candidate.json")
            different[1]["events"][0][i] = value
            self.assertFalse(atspi_edits.check(different))
        candidate[-1]["events"].append(candidate[-1]["events"][0])
        self.assertFalse(atspi_edits.check(candidate))

    def test_orca_processes_details_for_each_view(self):
        record = read("../edits/runs.json")
        self.assertEqual(record["control"], read("../units/orca.json")["binary"])
        self.assertNotEqual(record["control"], record["binary"])
        for platform in ("x11", "wayland"):
            for n in range(4):
                row = record["runs"][f"edits-{platform}-{n}"]
                path = ROOT.parent / "edits" / ("candidate.json" if n else "control.json")
                raw = path.read_text("utf8")
                self.assertEqual(row["sha256"], hashlib.sha256(raw.encode()).hexdigest())
                events = [event for state in json.loads(raw) for event in state["events"]]
                self.assertEqual(len(row["orca"]), len(events))
                for group in ("0", "3"):
                    lines = [line for line in row["orca"] if f"grupo {group}'" in line]
                    expected = [event[1:] for event in events if event[0] == group]
                    for line, (event, start, size, text) in zip(lines, expected, strict=True):
                        self.assertIn(event, line)
                        self.assertIn(f"({start}, {size}, {text})", line)
                if platform == "wayland":
                    self.assertIn("wl_keyboard", row["protocol"][-1])
