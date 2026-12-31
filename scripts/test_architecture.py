"""Casos mínimos con el formato de cargo metadata, versión 1."""

import unittest
from unittest.mock import patch

from check_architecture import TARGETS, main, violations


def graph(members, edges, *, outside=()):
    ids = set(members) | {p for edge in edges for p in edge}
    nodes = {p: {"id": p, "deps": []} for p in ids}
    for source, target in edges:
        nodes[source]["deps"].append({"name": "alias", "pkg": target})
    return {
        "workspace_members": members,
        "packages": [
            {
                "id": p,
                "name": p.split("@")[0],
                "source": None if p in members or p in outside else "registry+test",
            }
            for p in ids
        ],
        "resolve": {"nodes": list(nodes.values())},
    }


class ArchitectureTests(unittest.TestCase):
    def test_desktop_can_use_ui_and_share_core_with_cli(self):
        data = graph(
            ["vrs", "vrs-core", "vrs-editor", "vrs-commands", "vrs-workspace", "vrs-desktop"],
            [
                ("vrs", "vrs-core"),
                ("vrs-desktop", "vrs-editor"),
                ("vrs-desktop", "vrs-commands"),
                ("vrs-commands", "vrs-editor"),
                ("vrs-desktop", "vrs-workspace"),
                ("vrs-workspace", "vrs-editor"),
                ("vrs-editor", "vrs-core"),
                ("vrs-desktop", "eframe"),
                ("eframe", "egui"),
            ],
        )
        self.assertEqual(violations(data), [])

    def test_desktop_must_go_through_editor(self):
        data = graph(["vrs-core", "vrs-desktop"], [("vrs-desktop", "vrs-core")])
        self.assertIn(
            "dependencia interna prohibida vrs-desktop -> vrs-core", violations(data)
        )

    def test_editor_is_independent_of_frontends(self):
        data = graph(
            ["vrs-editor", "vrs-desktop"],
            [("vrs-editor", "vrs-desktop"), ("vrs-editor", "adapter"), ("adapter", "egui")],
        )
        errors = violations(data)
        self.assertIn("dependencia interna prohibida vrs-editor -> vrs-desktop", errors)
        self.assertIn(
            "interfaz gráfica en una capa independiente vrs-editor -> adapter -> egui",
            errors,
        )

    def test_workspace_owns_views_without_ui_or_direct_core_access(self):
        data = graph(
            ["vrs-editor", "vrs-core", "vrs-workspace", "vrs-desktop"],
            [
                ("vrs-editor", "vrs-workspace"),
                ("vrs-workspace", "vrs-core"),
                ("vrs-workspace", "vrs-desktop"),
                ("vrs-workspace", "adapter"),
                ("adapter", "qt_widgets"),
            ],
        )
        errors = violations(data)
        for edge in (
            "vrs-editor -> vrs-workspace",
            "vrs-workspace -> vrs-core",
            "vrs-workspace -> vrs-desktop",
        ):
            self.assertIn(f"dependencia interna prohibida {edge}", errors)
        self.assertIn(
            "interfaz gráfica en una capa independiente vrs-workspace -> adapter -> qt_widgets",
            errors,
        )

    def test_commands_are_independent_of_windows_and_document_registry(self):
        edges = [
            ("vrs-editor", "vrs-commands"),
            ("vrs-commands", "vrs-workspace"),
            ("vrs-commands", "vrs-desktop"),
        ]
        data = graph(
            ["vrs-editor", "vrs-commands", "vrs-workspace", "vrs-desktop"],
            edges + [("vrs-commands", "adapter"), ("adapter", "qt_widgets")],
        )
        errors = violations(data)
        for source, target in edges:
            self.assertIn(f"dependencia interna prohibida {source} -> {target}", errors)
        self.assertIn(
            "interfaz gráfica en una capa independiente vrs-commands -> adapter -> qt_widgets",
            errors,
        )

    def test_services_use_models_and_importer_without_ui(self):
        models = ["vrs-editor", "vrs-workspace", "vrs-extensions"]
        members = [*models, "vrs-services", "vrs-desktop", "vrs-commands"]
        edges = [("vrs-services", model) for model in models]
        self.assertEqual(
            violations(graph(members, [*edges, ("vrs-desktop", "vrs-services")])),
            [],
        )
        for source, target in [
            *[(model, "vrs-services") for model in models],
            ("vrs-desktop", "vrs-extensions"),
            ("vrs-services", "vrs-desktop"),
            ("vrs-services", "vrs-commands"),
        ]:
            self.assertIn(
                f"dependencia interna prohibida {source} -> {target}",
                violations(graph(members, [(source, target)])),
            )
        for ui in ["egui", "qt_widgets"]:
            edges = [("vrs-services", "helper"), ("helper", ui)]
            self.assertIn(
                f"interfaz gráfica en una capa independiente vrs-services -> helper -> {ui}",
                violations(graph(members, edges)),
            )

    def test_application_coordinates_workspace_without_ui(self):
        members = ["vrs-app", "vrs-workspace", "vrs-editor", "vrs-desktop", "vrs-commands"]
        edges = [
            ("vrs-desktop", "vrs-app"),
            ("vrs-app", "vrs-workspace"),
            ("vrs-app", "vrs-commands"),
        ]
        self.assertEqual(violations(graph(members, edges)), [])
        for source, target in edges:
            self.assertIn(
                f"dependencia interna prohibida {target} -> {source}",
                violations(graph(members, [(target, source)])),
            )
        for ui in ["egui", "qt_widgets"]:
            self.assertIn(
                f"interfaz gráfica en una capa independiente vrs-app -> picker -> {ui}",
                violations(graph(members, [("vrs-app", "picker"), ("picker", ui)])),
            )

    def test_editor_is_dev_only_for_application_even_with_mixed_kinds(self):
        for kinds in (["dev"], [None], ["build"], ["dev", None], []):
            with self.subTest(kinds=kinds):
                data = graph(["vrs-app", "vrs-editor"], [("vrs-app", "vrs-editor")])
                for node in data["resolve"]["nodes"]:
                    for edge in node["deps"]:
                        edge["dep_kinds"] = [{"kind": kind} for kind in kinds]
                expected = [] if kinds == ["dev"] else [
                    "dependencia interna prohibida vrs-app -> vrs-editor"
                ]
                self.assertEqual(violations(data), expected)

    def test_qt_bridge_only_exposes_rust_and_needs_no_widgets(self):
        allowed = ["vrs-app", "vrs-workspace", "vrs-editor", "vrs-commands", "vrs-services"]
        bridge = "vrs-qt-bridge"
        members = [bridge, *allowed, "vrs-desktop", "vrs-core"]
        valid = [(bridge, target) for target in [*allowed, "cxx", "cxx-build"]]
        self.assertEqual(violations(graph(members, valid)), [])
        for src, dst in [(bridge, "vrs-core"), (bridge, "vrs-desktop"), ("vrs-app", bridge)]:
            self.assertIn(
                f"dependencia interna prohibida {src} -> {dst}",
                violations(graph(members, [(src, dst)])),
            )
        self.assertIn(
            f"interfaz gráfica en una capa independiente {bridge} -> qt_widgets",
            violations(graph(members, [(bridge, "qt_widgets")])),
        )

    def test_reversed_and_cyclic_dependency(self):
        data = graph(["vrs", "vrs-core"], [("vrs", "vrs-core"), ("vrs-core", "vrs")])
        errors = violations(data)
        self.assertIn("dependencia interna prohibida vrs-core -> vrs", errors)
        self.assertIn("ciclo del workspace vrs -> vrs-core -> vrs", errors)

    def test_new_member_needs_policy(self):
        self.assertEqual(
            violations(graph(["new"], [])), ["new sin regla de arquitectura"]
        )

    def test_external_local_crate_cannot_bypass_policy(self):
        data = graph(["vrs-core"], [("vrs-core", "other")], outside=["other"])
        self.assertIn(
            "paquete local fuera del workspace vrs-core -> other", violations(data)
        )

    def test_alias_and_transitive_ui_dependency(self):
        for name in ["egui", "qt_widgets", "cxx-qt-lib", "winit", "accesskit_winit"]:
            with self.subTest(package=name):
                data = graph(
                    ["vrs-extensions"],
                    [("vrs-extensions", "adapter"), ("adapter", name + "@1")],
                )
                self.assertEqual(
                    violations(data),
                    [
                        f"interfaz gráfica en una capa independiente vrs-extensions -> adapter -> {name}"
                    ],
                )

    def test_gui_is_not_inherited_from_unrelated_package_version(self):
        data = graph(
            ["vrs", "vrs-desktop"],
            [("vrs", "helper@1"), ("vrs-desktop", "helper@2"), ("helper@2", "wgpu")],
        )
        self.assertEqual(violations(data), [])

    @patch("sys.stderr")
    @patch("sys.stdout")
    @patch("check_architecture.subprocess.check_output")
    def test_one_bad_platform_fails_the_check(self, output, stdout, stderr):
        import json

        def metadata(command, cwd):
            self.assertIn("--all-features", command)
            target = command[command.index("--filter-platform") + 1]
            edges = [("vrs", "eframe")] if "windows" in target else []
            return json.dumps(graph(["vrs"], edges))

        output.side_effect = metadata
        self.assertEqual(main(), 1)
        self.assertEqual(output.call_count, len(TARGETS))
        self.assertIn("x86_64-pc-windows-msvc", str(stderr.write.call_args_list))


if __name__ == "__main__":
    unittest.main()
