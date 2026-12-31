"""Comprobar la procedencia y el contexto del ensayo sin instalar paquetes."""

import json
import os
import shlex
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import arch_session as session
from native_recovery import session_context


class ContextTests(unittest.TestCase):
    def test_hyprland_allows_xcb_without_assuming_x11_session(self):
        env = dict(WAYLAND_DISPLAY="private-socket", XDG_RUNTIME_DIR="/secret",
                   DISPLAY="host:0", XDG_SESSION_TYPE="wayland", SSH_CONNECTION="private")
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(session.desktop_backend(None), "wayland")
            self.assertEqual(session.desktop_backend("xcb"), "xcb")
            self.assertEqual(session_context("Linux"), dict(
                session_type="wayland", x_display=True, wayland_display=True, ssh=True))

    def test_display_preflight(self):
        with patch.dict(os.environ, {"DISPLAY": ":0"}, clear=True):
            self.assertEqual(session.desktop_backend(None), "xcb")
            with self.assertRaisesRegex(ValueError, "WAYLAND_DISPLAY"):
                session.desktop_backend("wayland")
        with patch.dict(os.environ, {"WAYLAND_DISPLAY": "test"}, clear=True):
            with self.assertRaisesRegex(ValueError, "XDG_RUNTIME_DIR"):
                session.desktop_backend(None)
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "DISPLAY"):
                session.desktop_backend(None)

    def test_private_session_values_are_not_copied(self):
        env = dict(XDG_SESSION_TYPE="private", SESSIONNAME="RDP-Tcp#42")
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(session_context("Linux"), dict(
                session_type="unknown", x_display=False, wayland_display=False, ssh=False))
            self.assertEqual(session_context("Windows"), dict(ssh=False, rdp=True))
            self.assertEqual(session_context("Darwin"), dict(ssh=False))


class TrialTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.revision = "a" * 40
        self.source = self.root / "vrs-version.tar"
        self.source.write_bytes(b"source")
        self.recipe = self.root / "PKGBUILD"
        self.recipe.write_text(f"sha256sums=('{session.digest(self.source)}')\n", encoding="utf8")
        self.package = self.root / "vrs.pkg.tar.zst"
        self.package.write_bytes(b"package")
        self.sidecar = self.root / (self.package.name + ".sha256")
        self.sidecar.write_text(f"{session.digest(self.package)}  {self.package.name}\n",
                                encoding="utf8", newline="\n")
        commit = patch("subprocess.check_output", return_value=self.revision.encode())
        self.commit = commit.start()
        self.addCleanup(commit.stop)

    def test_two_sources_or_changed_commit_are_rejected(self):
        other = self.root / "vrs-old.tar"
        other.touch()
        with self.assertRaisesRegex(ValueError, "único"):
            session.source_for(self.package, self.revision)
        self.assertEqual(self.commit.call_count, 0)
        self.commit.return_value = b"b" * 40
        other.rename(self.root / "outside")
        with self.assertRaisesRegex(ValueError, "revisión"):
            session.source_for(self.package, self.revision)

    def test_changed_archive_fails_before_build(self):
        self.source.write_bytes(b"changed")
        with patch.object(session, "build_desktop") as build:
            with self.assertRaisesRegex(ValueError, "makepkg"):
                session.prepare(self.package, self.revision)
            build.assert_not_called()

    def test_change_during_build_does_not_launch_editors(self):
        def changed(archive, work):
            archive.write_bytes(b"different")
        with (patch.object(session, "build_desktop", side_effect=changed),
              patch.object(session, "guided") as launch):
            with self.assertRaisesRegex(ValueError, "cambiaron"):
                session.prepare(self.package, self.revision)
            launch.assert_not_called()
        self.assertFalse((self.root / "session.json").exists())

    def build(self, archive, work):
        self.assertEqual(archive, self.source)
        desktop = work / "vrs-desktop"
        desktop.write_bytes(b"egui")
        return desktop

    def test_cancelled_run_keeps_the_pair_and_writes_no_report(self):
        with patch.object(session, "build_desktop", side_effect=self.build):
            session.prepare(self.package, self.revision)
        with (patch.object(session, "guided", side_effect=KeyboardInterrupt),
              self.assertRaises(KeyboardInterrupt)):
            session.trial(self.package, "xcb")
        self.assertTrue((self.root / "session.json").is_file())
        self.assertEqual((self.root / "vrs-desktop").read_bytes(), b"egui")
        self.assertEqual(list(self.root.rglob("report.json")), [])

    def test_modified_package_with_updated_sidecar_is_not_a_retry(self):
        with patch.object(session, "build_desktop", side_effect=self.build):
            session.prepare(self.package, self.revision)
        self.package.write_bytes(b"another package")
        self.sidecar.write_text(f"{session.digest(self.package)}  {self.package.name}\n", encoding="utf8")
        with (patch.object(session, "guided") as launch,
              self.assertRaisesRegex(ValueError, "no coinciden")):
            session.trial(self.package, "wayland")
        launch.assert_not_called()

    def test_trial_records_sources_and_uses_isolated_artifacts(self):
        def guided(package, output, system, qpa, cases, *, desktop, conflict=False):
            self.assertEqual((system, qpa, list(cases)), ("Linux", "wayland", ["words", "recovery"]))
            self.assertEqual(desktop.read_bytes(), b"egui")
            output.mkdir()
            return dict(archive=session.digest(package), binaries={"vrs-desktop": session.digest(desktop)})

        with (patch.object(session, "build_desktop", side_effect=self.build) as builder,
              patch.object(session, "guided", side_effect=guided)):
            session.prepare(self.package, self.revision)
            one = session.trial(self.package, "wayland")
            two = session.trial(self.package, "wayland")
            self.assertNotEqual(one, two)
            self.assertEqual(one.read_bytes(), two.read_bytes())
            (self.root / "vrs-desktop").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "no coinciden"):
                session.trial(self.package, "wayland")
        self.assertEqual(builder.call_count, 1)
        self.assertFalse(builder.call_args.args[1].exists())
        report = json.loads(one.read_bytes())
        self.assertEqual(report["revision"], self.revision)
        self.assertEqual(report["source_sha256"], session.digest(self.source))
        self.assertEqual(report["archive"], session.digest(self.package))

    def prepare_pair(self, *, binary=b"previous"):
        prior = self.root / "versión 前"
        prior.mkdir()
        package = prior / "vrs.pkg.tar.zst"
        package.write_bytes(b"previous package")
        (prior / self.sidecar.name).write_text(
            f"{session.digest(package)}  {package.name}\n", encoding="utf8")
        source = prior / self.source.name
        source.write_bytes(b"older sources")
        (prior / "PKGBUILD").write_text(f"sha256sums=('{session.digest(source)}')\n", encoding="utf8")
        self.commit.side_effect = lambda cmd, stdin: (
            self.revision if Path(stdin.name) == self.source else "b" * 40).encode()

        def build(tar, work):
            desktop = work / "vrs-desktop"
            desktop.write_bytes(binary if tar == source else b"egui")
            return desktop

        with patch.object(session, "build_desktop", side_effect=build):
            session.prepare(self.package, self.revision)
            session.prepare(package, "b" * 40)
        return package

    def test_fallback_preserves_both_pairs_and_repeat_command(self):
        prior = self.prepare_pair()
        argv = ["scripts/arch_session.py", "--linux", "wayland", "--repeat", str(self.package),
                "--fallback", str(prior), "--full-input", "--clipboard", "--ime", "--conflict"]

        def guided(package, output, system, qpa, cases, *, desktop, conflict=False):
            self.assertEqual(package, self.package)
            self.assertTrue(conflict)
            self.assertEqual(desktop, prior.parent / "vrs-desktop")
            self.assertEqual((system, qpa), ("Linux", "wayland"))
            self.assertEqual(list(cases), ["words", "tabs", "mouse", "clipboard", "ime", "recovery"])
            output.mkdir()
            return dict(archive=session.digest(package), binaries={"vrs-desktop": session.digest(desktop)})

        with (patch("sys.argv", argv), patch("builtins.print") as display,
              patch.object(session.platform, "system", return_value="Linux"),
              patch.object(session.platform, "machine", return_value="x86_64"),
              patch.object(session.os, "geteuid", create=True, return_value=1000),
              patch.object(session, "desktop_backend", return_value="wayland"),
              patch.object(session, "guided", side_effect=guided)):
            session.main()
        self.assertEqual(shlex.split(display.call_args_list[-2].args[0]), ["python3", *argv])
        report = json.loads(display.call_args.args[0].read_bytes())
        self.assertEqual(report["revision"], self.revision)
        self.assertEqual(report["index"], session.digest(self.root / "session.json"))
        self.assertEqual(report["archive"], session.digest(self.package))
        self.assertEqual(report["rollback"], dict(
            previous_index_sha256=session.digest(prior.parent / "session.json"),
            previous_archive=session.digest(prior),
            previous_source_sha256=session.digest(prior.parent / self.source.name),
            revisions={"vrs-qt": self.revision, "vrs-desktop": "b" * 40},
        ))
        self.assertEqual((self.root / "vrs-desktop").read_bytes(), b"egui")
        self.assertEqual((prior.parent / "vrs-desktop").read_bytes(), b"previous")
        self.assertEqual(list(prior.parent.glob("ensayo-*")), [])

    def test_same_revision_or_same_egui_rejected_before_launch(self):
        prior = self.prepare_pair(binary=b"egui")
        with patch.object(session, "guided") as launch:
            for fallback in (self.package, prior):
                with self.subTest(fallback=fallback), self.assertRaisesRegex(ValueError, "otra revisión"):
                    session.trial(self.package, "xcb", fallback)
            launch.assert_not_called()
        self.assertEqual(list(self.root.glob("ensayo-*")), [])

    def test_fallback_mutation_during_trial_prevents_reporting(self):
        prior = self.prepare_pair()

        def changed(package, output, system, qpa, cases, *, desktop, conflict=False):
            output.mkdir()
            index = prior.parent / "session.json"
            index.write_bytes(index.read_bytes() + b"\n")
            return dict(archive=session.digest(package), binaries={"vrs-desktop": session.digest(desktop)})

        with (patch.object(session, "guided", side_effect=changed),
              self.assertRaisesRegex(ValueError, "anterior cambió")):
            session.trial(self.package, "xcb", prior)
        self.assertEqual(list(self.root.rglob("report.json")), [])

    def test_wrong_desktop_in_guided_result_rejected(self):
        prior = self.prepare_pair()
        result = dict(archive=session.digest(self.package),
                      binaries={"vrs-desktop": session.digest(self.root / "vrs-desktop")})
        with (patch.object(session, "guided", return_value=result),
              self.assertRaisesRegex(ValueError, "binarios distintos")):
            session.trial(self.package, "wayland", prior)
        self.assertEqual(list(self.root.rglob("report.json")), [])
