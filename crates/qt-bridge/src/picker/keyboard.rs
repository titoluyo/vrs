//! Presentación y búsqueda de los atajos registrados para el perfil en inglés.
use crate::ffi::Keybinding;
use vrs_commands::{Action, BINDINGS, Binding, Focus, Key, Platform, Stroke};

fn context(binding: &Binding) -> String {
    // EditorWithSearch también satisface editorTextFocus.
    [
        (Focus::Editor, "editorTextFocus"),
        (Focus::SearchField, "searchInputFocus"),
        (Focus::Extensions, "extensionsFocus"),
        (Focus::PanelBody, "panelFocus"),
        (Focus::Explorer, "filesExplorerFocus"),
        (Focus::TabSwitcher, "inEditorsPicker"),
    ]
    .into_iter()
    .filter_map(|(focus, label)| binding.enabled(focus).then_some(label))
    .collect::<Vec<_>>()
    .join(" || ")
}

fn key_name(stroke: Stroke) -> String {
    let mut text = String::new();
    for (active, name) in [
        (stroke.ctrl, "Ctrl+"),
        (stroke.meta, "⌘+"),
        (stroke.alt, "Alt+"),
        (stroke.shift, "Shift+"),
    ] {
        if active {
            text.push_str(name);
        }
    }
    match stroke.key {
        Key::Backslash => text.push('\\'),
        Key::BracketLeft => text.push('['),
        Key::BracketRight => text.push(']'),
        Key::ArrowLeft => text.push_str("Left"),
        Key::ArrowRight => text.push_str("Right"),
        Key::Num0 => text.push('0'),
        Key::Num1 => text.push('1'),
        Key::Num2 => text.push('2'),
        key => text.push_str(&format!("{key:?}")),
    }
    text
}

fn entry(binding: &Binding, keys: String) -> Keybinding {
    Keybinding {
        recent: false,
        similar: false,
        marks: Vec::new(),
        id: binding.action().id().into(),
        context: if !keys.is_empty() {
            context(binding)
        } else {
            String::new()
        },
        title: super::label(binding.action()).into(),
        keys,
    }
}

// La paleta y la tabla deben poder localizar el mismo identificador,
// incluso para los comandos que no tienen una secuencia asignada.
pub(super) fn entries(
    platform: Platform,
) -> impl Iterator<Item = (Action, Keybinding, &'static str, String)> {
    Action::UNBOUND
        .iter()
        .map(|&(action, name)| {
            let unbound = Keybinding {
                id: action.id().into(),
                title: super::label(action).into(),
                context: String::new(),
                keys: String::new(),
                recent: false,
                similar: false,
                marks: Vec::new(),
            };
            (action, unbound, name, String::new())
        })
        .chain(BINDINGS.iter().map(move |b| {
            let keys = b
                .strokes(platform)
                .map(key_name)
                .collect::<Vec<_>>()
                .join(" ");
            (b.action(), entry(b, keys), b.title(), b.shortcut(platform))
        }))
}

// Una pulsación completa puede iniciar una secuencia. Evitar confundir
// el prefijo de una tecla (F1) con otra tecla (F12).
fn matches_keys(keys: &str, query: &str) -> bool {
    keys.eq_ignore_ascii_case(query)
        || keys
            .split_once(' ')
            .is_some_and(|(first, _)| first.eq_ignore_ascii_case(query))
}

pub(super) fn filter(query: &str, platform: Platform, precedence: bool) -> Vec<Keybinding> {
    let mut query = query.trim().to_lowercase();
    if platform == Platform::MacOS && query.starts_with('"') && query.contains("cmd+") {
        query = query.replace("cmd+", "⌘+");
    }
    let mut rows = Vec::new();
    // La tabla incluye una fila por atajo. La paleta conserva una por acción.
    let alternates = BINDINGS.iter().filter_map(|binding| {
        let stroke = binding.alternate(platform)?;
        Some((
            binding.action(),
            entry(binding, key_name(stroke)),
            binding.title(),
            stroke.label(),
        ))
    });
    for (_, row, name, shortcut) in entries(platform).chain(alternates) {
        let matches = if query.is_empty() {
            true
        } else if let Some(command) = query.strip_prefix("@command:") {
            row.id.eq_ignore_ascii_case(command.trim())
        } else if let Some(exact) = query.strip_prefix('"').and_then(|q| q.strip_suffix('"')) {
            matches_keys(&row.keys, exact) || matches_keys(&shortcut, exact)
        } else {
            let terms = format!(
                "{} {} {} {} {} {}",
                row.title, name, row.id, row.keys, shortcut, row.context
            )
            .to_lowercase();
            query.split_whitespace().all(|part| terms.contains(part))
        };
        if matches {
            rows.push(row);
        }
    }
    if precedence {
        // El resolvedor recorre BINDINGS en orden. Mantener ese orden estable
        // al filtrar y dejar al final las acciones que no tienen atajo.
        rows.sort_by_key(|row| row.keys.is_empty());
    } else {
        rows.sort_by(|a, b| a.title.cmp(&b.title));
    }
    rows
}

#[cfg(test)]
mod tests {
    use super::*;

    fn filter(query: &str, platform: Platform) -> Vec<Keybinding> {
        super::filter(query, platform, false)
    }

    #[test]
    fn precedence_follows_the_resolver_without_reordering_the_catalogue() {
        for platform in [Platform::Linux, Platform::MacOS, Platform::Windows] {
            let rows = super::filter("", platform, true);
            let ids = rows.iter().map(|row| row.id.as_str());
            let registry = BINDINGS
                .iter()
                .filter(|b| b.strokes(platform).next().is_some())
                .map(|b| b.action().id());
            let unbound = BINDINGS
                .iter()
                .filter(|b| b.strokes(platform).next().is_none())
                .map(|b| b.action().id());
            assert!(
                ids.eq(registry
                    .chain(
                        BINDINGS
                            .iter()
                            .filter(|b| b.alternate(platform).is_some())
                            .map(|b| b.action().id())
                    )
                    .chain(Action::UNBOUND.iter().map(|(action, _)| action.id()))
                    .chain(unbound))
            );
            let panel = super::filter("toggle panel", platform, true);
            // Secondary también coincide por su contexto panelFocus.
            assert_eq!(panel.len(), 3);
            assert_eq!(panel[0].id, Action::Bottom.id());
            assert_eq!(panel[1].id, Action::Secondary.id());
            assert!(panel[1].context.contains("panelFocus"));
            assert_eq!(panel[2].id, Action::MaximizePanel.id());
            let sorted = filter("toggle panel", platform);
            assert_eq!(sorted[0].id, Action::MaximizePanel.id());
            assert_eq!(sorted[1].id, Action::Bottom.id());
        }
    }

    #[test]
    fn mac_alternates_have_their_own_rows_but_one_palette_command() {
        for (action, direction, bracket) in [
            (Action::PreviousEditor, "Left", "["),
            (Action::NextEditor, "Right", "]"),
        ] {
            let platform = Platform::MacOS;
            let rows = filter(&format!("@command:{}", action.id()), platform);
            assert_eq!(rows.len(), 2);
            assert_eq!(rows[0].keys, format!("⌘+Alt+{direction}"));
            assert_eq!(rows[1].keys, format!("⌘+Shift+{bracket}"));
            assert_eq!(rows[0].context, rows[1].context);
            let query = format!("\"cmd+shift+{bracket}\"");
            let recorded = filter(&query, platform);
            assert_eq!(recorded.len(), 1);
            assert_eq!(recorded[0].id, action.id());
            assert_eq!(entries(platform).filter(|row| row.0 == action).count(), 1);
            for system in [Platform::Linux, Platform::Windows] {
                assert!(filter(&query, system).is_empty());
                assert!(filter(&format!("\"ctrl+shift+{bracket}\""), system).is_empty());
            }
        }
    }

    #[test]
    fn recording_matches_whole_strokes_and_physical_modifiers() {
        for platform in [Platform::Linux, Platform::Windows, Platform::MacOS] {
            let (primary, other) = if platform == Platform::MacOS {
                ("cmd", "ctrl")
            } else {
                ("ctrl", "cmd")
            };
            let rows = filter(&format!("\"{primary}+k {primary}+s\""), platform);
            assert_eq!(rows.len(), 1);
            assert_eq!(rows[0].id, Action::Keyboard.id());
            for keys in [
                "f1",
                &format!("{other}+k"),
                &format!("{primary}+k {primary}+w"),
            ] {
                assert!(filter(&format!("\"{keys}\""), platform).is_empty());
            }
            assert_eq!(filter("\"ctrl+shift+tab\"", platform).len(), 1);
        }
    }

    #[test]
    fn line_commands_share_ids_keys_and_editor_focus() {
        for platform in [Platform::Linux, Platform::Windows, Platform::MacOS] {
            let primary = if platform == Platform::MacOS {
                "cmd"
            } else {
                "ctrl"
            };
            for (id, key, title) in [
                (
                    "editor.action.insertLineBefore",
                    "shift+enter",
                    "Insert Line Above",
                ),
                (
                    "editor.action.insertLineAfter",
                    "enter",
                    "Insert Line Below",
                ),
            ] {
                for query in [format!("@command:{id}"), format!("\"{primary}+{key}\"")] {
                    let rows = filter(&query, platform);
                    assert_eq!(rows.len(), 1);
                    assert_eq!(rows[0].id, id);
                    assert_eq!(rows[0].title, title);
                    assert_eq!(rows[0].context, "editorTextFocus");
                }
            }
        }
    }

    #[test]
    fn table_uses_platform_keys_and_contexts() {
        for platform in [Platform::Linux, Platform::Windows, Platform::MacOS] {
            let primary = if platform == Platform::MacOS {
                "⌘"
            } else {
                "Ctrl"
            };
            assert_eq!(
                filter("", platform).len(),
                BINDINGS.len()
                    + Action::UNBOUND.len()
                    + if platform == Platform::MacOS { 2 } else { 0 }
            );
            let panel = filter("@command:workbench.action.toggleMaximizedPanel", platform);
            assert_eq!(panel.len(), 1);
            assert_eq!(panel[0].title, "View: Toggle Maximized Panel");
            assert!(panel[0].keys.is_empty());
            let row = filter("@command:workbench.action.openGlobalKeybindings", platform);
            assert_eq!(row.len(), 1);
            assert_eq!(row[0].context, "editorTextFocus");
            assert_eq!(row[0].keys, format!("{primary}+K {primary}+S"));
            assert_eq!(
                filter(&format!("\"{primary}+K {primary}+S\""), platform).len(),
                1
            );
            assert_eq!(filter(&format!("\"{primary}+K\""), platform).len(), 3);
            assert!(filter("@command:workbench.action", platform).is_empty());
            assert_eq!(filter("inEditorsPicker", platform).len(), 2);
            let quit = filter("@command:workbench.action.quit", platform);
            assert_eq!(quit.len(), 1);
            let bound = platform != Platform::Windows;
            if bound {
                assert_eq!(quit[0].keys, format!("{primary}+Q"));
                assert!(quit[0].context.contains("editorTextFocus"));
            } else {
                assert!(quit[0].keys.is_empty() && quit[0].context.is_empty());
                assert!(filter("\"ctrl+q\"", platform).is_empty());
            }
            let secondary = filter(&format!("\"{primary}+alt+b\""), platform);
            assert_eq!(secondary.len(), 1);
            assert_eq!(secondary[0].id, Action::Secondary.id());
            assert_eq!(secondary[0].keys, format!("{primary}+Alt+B"));
            let focus = filter("@command:workbench.action.focusSideBar", platform);
            assert_eq!(focus.len(), 1);
            assert_eq!(focus[0].keys, format!("{primary}+0"));
            let explorer = filter("@command:workbench.view.explorer", platform);
            assert_eq!(explorer.len(), 1);
            assert_eq!(explorer[0].title, "View: Show Explorer");
            assert_eq!(explorer[0].keys, format!("{primary}+Shift+E"));
            assert!(explorer[0].context.contains("filesExplorerFocus"));
            assert_eq!(
                filter("searchInputFocus", platform).len(),
                6 + usize::from(bound)
            );
            assert_eq!(
                filter("extensionsFocus", platform).len(),
                5 + usize::from(bound)
            );
            assert_eq!(filter("mayús guardar", platform).len(), 1);
            assert_eq!(filter("shift guardar", platform).len(), 1);
            assert_eq!(filter("\"Ctrl+G\"", platform).len(), 1);
        }
    }
}
