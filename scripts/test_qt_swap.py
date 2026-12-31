"""Controles de sustitución de Qt, sin depender de un SDK."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from check_qt_swap import compare, identity, linux_pair, linux_swap, main, native, wine_sample
from native_recovery import recovery_case
from test_smoke_install import diagnostic


def package(root, system, mark):
    if system == "Windows":
        files = ["bin/vrs-qt.exe", "bin/platforms/qwindows.dll"]
        files += [f"bin/Qt6{name}.dll" for name in ("Core", "Gui", "Widgets")]
    else:
        files = ["Info.plist", "MacOS/vrs-qt", "PlugIns/platforms/libqcocoa.dylib"]
        files += [
            f"Frameworks/Qt{name}.framework/Qt{name}" for name in ("Core", "Gui", "Widgets")
        ]
        files = ["vrs-qt.app/Contents/" + path for path in files]
    for relative in files:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(mark if "Core" in relative else relative, "utf8")


class SwapTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.original = root / "control"
        self.modified = root / "variante"
        for system in ("Darwin", "Windows"):
            package(self.original, system, "Qt")
            package(self.modified, system, "Qt-vrs-lab")

    def test_module_names_and_order_for_both_installations(self):
        for system in ("Darwin", "Windows"):
            binary, modules = identity(self.original, system)
            self.assertEqual(modules["Core"], hashlib.sha256(b"Qt").hexdigest())
            self.assertEqual(len({binary, *modules.values()}), 5)
            self.assertEqual(set(modules), {"Core", "Gui", "Widgets", "platform"})

    @patch("check_qt_swap.platform.system", return_value="Darwin")
    @patch("smoke_install.subprocess.run")
    def test_native_sequence_uses_three_fresh_copies(self, launch, system):
        def record(command, *, cwd, **kwargs):
            contents = command[0].parents[1]
            core = contents / "Frameworks/QtCore.framework/QtCore"
            suffix = core.read_text("utf8").removeprefix("Qt")
            data = diagnostic(qpa="cocoa", translated=False, qt="6.8.2" + suffix)
            (cwd / "installation.json").write_text(json.dumps(data))

        launch.side_effect = record
        result = native(self.original, self.modified)
        self.assertEqual(result["control"], result["restored"])
        self.assertEqual(result["modified"]["runtime"]["qt"], "6.8.2-vrs-lab")
        self.assertEqual(len({call.kwargs["cwd"] for call in launch.call_args_list}), 3)

    @patch("check_qt_swap.platform.system", return_value="Darwin")
    @patch("smoke_install.subprocess.run")
    def test_rejects_change_inside_temporary_app(self, launch, system):
        def mutate(command, *, cwd, **kwargs):
            contents = command[0].parents[1]
            plugin = contents / "PlugIns/platforms/libqcocoa.dylib"
            plugin.write_bytes(b"changed")
            data = diagnostic(qpa="cocoa", translated=False)
            (cwd / "installation.json").write_text(json.dumps(data))

        previous = identity(self.original, "Darwin")
        launch.side_effect = mutate
        with self.assertRaisesRegex(ValueError, "instalación cambió"):
            native(self.original, self.modified)
        self.assertEqual(identity(self.original, "Darwin"), previous)
        launch.assert_called_once()

    @patch("check_qt_swap.platform.system", return_value="Windows")
    @patch("check_qt_swap.run")
    def test_rejects_identical_or_unrelated_changes_before_execution(self, run, system):
        with self.assertRaises(ValueError):
            native(self.original, self.original)
        for name in ("vrs-qt.exe", "Qt6Gui.dll", "Qt6Widgets.dll", "platforms/qwindows.dll"):
            path = self.modified / "bin" / name
            previous = path.read_bytes()
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                native(self.original, self.modified)
            path.write_bytes(previous)
        run.assert_not_called()

    def test_requires_marker_same_build_and_full_restoration(self):
        def sample(path):
            binary, modules = identity(path, "Windows")
            return dict(binary=binary, modules=modules, runtime=diagnostic(qpa="windows"))

        control = sample(self.original)
        other = sample(self.modified)
        with self.assertRaises(ValueError):
            compare(control, other, control)
        other["runtime"]["qt"] += "-vrs-lab"
        compare(control, other, control)
        with self.assertRaises(ValueError):
            compare(control, other, other)
        other["runtime"]["qt_build"] = "6.7.1"
        with self.assertRaises(ValueError):
            compare(control, other, control)

    def test_all_wine_sessions_match_saved_bytes_and_close_normally(self):
        initial, steps = recovery_case()
        previous = hashlib.sha256(initial.encode()).hexdigest()
        session = []
        for name, _, text in steps:
            after = hashlib.sha256(text.encode()).hexdigest()
            session.append(dict(product=name, before=previous, after=after, exit_code=0))
            previous = after
        binary, modules = identity(self.original, "Windows")
        report = dict(
            wine="wine-10.0", platform="windows:fontengine=freetype",
            runtime=diagnostic(qpa="windows", abi="mingw"),
            binaries={"vrs-qt": binary, "vrs-desktop": "egui"}, modules=modules,
            installations=3, recovery=[copy.deepcopy(session) for _ in range(3)],
        )
        self.assertEqual(wine_sample(report)["recoveries"], 3)
        for key, value in (("before", "bad"), ("after", "bad"), ("exit_code", 1),
                           ("product", "vrs-qt")):
            changed = copy.deepcopy(report)
            changed["recovery"][2][1][key] = value
            with self.assertRaises(ValueError):
                wine_sample(changed)
        report["recovery"].pop()
        with self.assertRaises(ValueError):
            wine_sample(report)


def linux_trace(profile, version):
    root = Path(__file__).resolve().parents[1] / "parity/phase76g/runtime"
    return json.loads((root / f"{profile}-{version}.json").read_text("utf8"))


class LinuxSwapTests(unittest.TestCase):
    def test_both_backends_accept_versioned_and_unversioned_names(self):
        for profile, qpa in (("x11", "xcb"), ("way", "wayland")):
            control = linux_trace(profile, "system")
            result = linux_swap(control, linux_trace(profile, "other"), copy.deepcopy(control))
            self.assertEqual(result["control"]["qpa"], qpa)
            self.assertEqual(result["changed"], ["Core", "Gui", "Widgets"])
            self.assertTrue(result["restored"])

    def pairs(self, profile):
        # Usar los guardados reales de Debian con los inventarios de las dos versiones.
        root = Path(__file__).resolve().parents[1] / "parity/phase76g/guided"
        qpa = "xcb" if profile == "x11" else "wayland"
        reference = json.loads((root / "clipboard-current.json").read_bytes())[qpa]["clipboard"]
        traces = [linux_trace(profile, version) for version in ("system", "other", "system")]
        clips = copy.deepcopy(traces)
        for report in clips:
            for row, saved in zip(report, reference, strict=True):
                for key in ("before", "after", "bytes"):
                    row[key] = saved[key]
        return traces, clips

    def test_clipboard_requires_the_same_executables_and_libraries(self):
        for profile in ("x11", "way"):
            traces, clips = self.pairs(profile)
            self.assertTrue(linux_pair(traces, clips)["clipboard"])
            for report in clips:
                report[1]["binary"] = "a" * 64
            with self.assertRaisesRegex(ValueError, "otra instalación"):
                linux_pair(traces, clips)
            traces, clips = self.pairs(profile)
            for index in (0, 2):
                libs = clips[1][index]["library_sha256"]
                libs[next(k for k in libs if k.startswith("libQt6Gui."))] = "b" * 64
            with self.assertRaisesRegex(ValueError, "otra instalación"):
                linux_pair(traces, clips)

    def test_identical_bad_pastes_and_substituted_traces_fail(self):
        traces, clips = self.pairs("x11")
        for report in clips:
            report[0]["after"] = report[1]["before"] = "0" * 64
        for bad in (clips, traces):
            with self.assertRaisesRegex(ValueError, "archivo"):
                linux_pair(traces, bad)

    def test_cli_pairs_adjacent_files_and_rejects_reused_clipboard(self):
        with tempfile.TemporaryDirectory() as temp:
            argv = ["check_qt_swap.py", "linux", "--clipboard"]
            for i, (ordinary, clip) in enumerate(zip(*self.pairs("x11"), strict=True)):
                folder = Path(temp) / str(i)
                folder.mkdir()
                path = folder / "recovery.json"
                path.write_text(json.dumps(ordinary), "utf8")
                (folder / "clipboard.json").write_text(json.dumps(clip), "utf8")
                argv.append(str(path))
            with patch("sys.argv", argv), patch("builtins.print") as output:
                main()
                self.assertTrue(json.loads(output.call_args.args[0])["clipboard"])
            duplicate = Path(temp) / "2/clipboard.json"
            duplicate.unlink()
            with patch("sys.argv", argv), patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)
            duplicate.hardlink_to(Path(temp) / "0/clipboard.json")
            with patch("sys.argv", argv), patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)

    def test_cli_rejects_one_file_passed_as_control_and_restoration(self):
        with tempfile.TemporaryDirectory() as root:
            control = Path(root) / "control.json"
            control.write_text("[]")
            trial = Path(root) / "other.json"
            trial.write_text("[]")
            alias = Path(root) / "alias.json"
            alias.hardlink_to(control)
            argv = ["check_qt_swap.py", "linux", str(control), str(trial), str(alias)]
            with patch("sys.argv", argv), patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                main()
            self.assertEqual(error.exception.code, 2)

    def test_reject_replaced_executables_and_incomplete_recovery(self):
        control = linux_trace("x11", "system")
        for index, key, value in (
            (0, "after", "0" * 64), (1, "bytes", 0), (1, "binary", "0" * 64),
            (2, "exit_code", False), (2, "binary", "a" * 64), (2, "product", "vrs-desktop"),
            (0, "libraries", []), (0, "library_sha256", {}),
        ):
            with self.subTest(index=index, key=key):
                trial = linux_trace("x11", "other")
                trial[index][key] = value
                with self.assertRaises(ValueError):
                    linux_swap(control, trial, control)

    def test_reject_mixed_platforms_and_fake_swaps(self):
        control = linux_trace("way", "system")
        other = linux_trace("way", "other")
        with self.assertRaisesRegex(ValueError, "restauración"):
            linux_swap(control, other, other)
        with self.assertRaisesRegex(ValueError, "ningún módulo"):
            linux_swap(control, control, control)
        with self.assertRaises(ValueError):
            linux_swap(control, linux_trace("x11", "other"), control)
        with self.assertRaises(ValueError):
            linux_swap(control, other[:-1], control)
        for i in (0, 2):
            other[i]["binary"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "ejecutable"):
            linux_swap(control, other, control)
