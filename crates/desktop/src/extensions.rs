//! Recursos declarativos de la sesión. Las entradas ejecutables solo se enumeran.
use crate::App;
use eframe::egui::{self, Context};
use std::path::{Path, PathBuf};
use vrs_services::extensions::{Catalog, available, language};

#[derive(Default)]
pub struct Extensions {
    pub visible: bool,
    catalog: Catalog,
    filter: String,
}
impl Extensions {
    pub(super) fn close(&mut self, ctx: &Context) {
        self.visible = false;
        self.filter.clear();
        ctx.memory_mut(|m| m.stop_text_input());
    }
}
enum Choice {
    Import,
    Reset,
    Theme(usize, usize),
    Insert(usize, usize),
    Close,
}
impl App {
    pub fn arguments(&mut self, mut paths: impl Iterator<Item = PathBuf>) {
        let mut options = true;
        while let Some(path) = paths.next() {
            if options && path == Path::new("--") {
                options = false;
            } else if options && path == Path::new("--extension") {
                if let Some(folder) = paths.next() {
                    self.import_extension(&folder);
                } else {
                    self.message = "Falta la carpeta de la extensión".into();
                }
            } else {
                self.open(path);
            }
        }
    }
    pub fn import_extension(&mut self, path: &Path) {
        let ext = match self.extensions.catalog.import(path) {
            Ok(ext) => ext,
            Err(e) => {
                self.message = format!("Error al importar · {e}");
                return;
            }
        };
        self.message = format!(
            "{} · {} temas · {} fragmentos · {} comandos inactivos · {} avisos",
            ext.id,
            ext.themes.len(),
            ext.snippets.len(),
            ext.commands.len(),
            ext.warnings.len()
        );
        self.view.theme(self.extensions.catalog.theme());
    }

    fn snippet_result(&mut self, result: Result<bool, vrs_workspace::Error>) -> bool {
        match result {
            Ok(false) => return false,
            Ok(true) => {
                self.message.clear();
                self.view.reveal = true;
            }
            Err(e) => self.message = e.to_string(),
        }
        true
    }

    pub fn expand_prefix(&mut self) -> bool {
        let result = self.extensions.catalog.expand_prefix(&mut self.tabs);
        self.snippet_result(result)
    }

    pub fn extensions_ui(&mut self, ctx: &Context) {
        if !self.extensions.visible {
            return;
        }
        let mut choice = None;
        let id = language(self.tabs.current());
        let panel = &mut self.extensions;
        egui::SidePanel::left("extensions")
            .default_width(300.)
            .min_width(190.)
            .show(ctx, |ui| {
                ui.horizontal_wrapped(|ui| {
                    ui.heading("Extensiones");
                    if ui.button("Importar carpeta…").clicked() {
                        choice = Some(Choice::Import);
                    }
                    if ui.button("Tema de vrs").clicked() {
                        choice = Some(Choice::Reset);
                    }
                    if ui.button("Cerrar").clicked() {
                        choice = Some(Choice::Close);
                    }
                });
                ui.label("Solo para esta sesión. Elige la carpeta que contiene package.json.");
                ui.add(
                    egui::TextEdit::singleline(&mut panel.filter)
                        .hint_text(format!("Filtrar fragmentos · {id}")),
                )
                .request_focus();
                let query = panel.filter.to_lowercase();
                egui::ScrollArea::vertical()
                    .max_height(ctx.screen_rect().height() * 0.55)
                    .show(ui, |ui| {
                        for (p, package) in panel.catalog.packages().iter().enumerate() {
                            ui.push_id(p, |ui| {
                                ui.separator();
                                ui.strong(&package.id);
                                if package.executable {
                                    ui.label("Código de la extensión desactivado");
                                }
                                if !package.commands.is_empty() || !package.warnings.is_empty() {
                                    ui.collapsing(
                                        format!(
                                            "{} comandos inactivos · {} avisos",
                                            package.commands.len(),
                                            package.warnings.len()
                                        ),
                                        |ui| {
                                            for text in
                                                package.commands.iter().chain(&package.warnings)
                                            {
                                                ui.label(text);
                                            }
                                        },
                                    );
                                }
                                for (i, theme) in package.themes.iter().enumerate() {
                                    if ui
                                        .selectable_label(
                                            panel.catalog.active() == Some((p, i)),
                                            format!("Tema · {}", theme.name),
                                        )
                                        .clicked()
                                    {
                                        choice = Some(Choice::Theme(p, i));
                                    }
                                }
                                for (s, snippet) in package.snippets.iter().enumerate() {
                                    if !available(snippet, id) {
                                        continue;
                                    }
                                    let label = format!(
                                        "{}   ·   {}",
                                        snippet.name,
                                        snippet.prefixes.join(", ")
                                    );
                                    if label.to_lowercase().contains(&query)
                                        && ui.button(label).on_hover_text(&snippet.text).clicked()
                                    {
                                        choice = Some(Choice::Insert(p, s));
                                    }
                                }
                            });
                        }
                    });
            });
        if choice.is_some() {
            panel.close(ctx);
        }
        match choice {
            Some(Choice::Import) => self.dispatch(ctx, crate::Action::ImportExtension),
            Some(Choice::Reset) => {
                panel.catalog.select_theme(None);
                self.view.theme(None);
            }
            Some(Choice::Theme(p, i)) => {
                panel.catalog.select_theme(Some((p, i)));
                self.view.theme(panel.catalog.theme());
            }
            Some(Choice::Insert(p, s)) => {
                let result = panel.catalog.insert_snippet(&mut self.tabs, p, s);
                self.snippet_result(result);
            }
            _ => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Command, view::BG};
    use egui::{Color32, Key, Modifiers};
    use vrs_editor::syntax::Token;
    fn aurora() -> PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../examples/aurora")
    }
    #[test]
    fn apply_and_reimport_preserve_document() {
        let mut app = App::default();
        app.execute(Command::Insert("á🌍".into()));
        app.arguments([PathBuf::from("--extension"), aurora()].into_iter());
        assert_eq!(app.view.colors.background, Color32::from_rgb(16, 21, 44));
        assert_eq!(app.view.colors.token(Token::Keyword), [255, 151, 194]);
        app.import_extension(&aurora());
        assert_eq!(app.extensions.catalog.packages().len(), 1);
        app.import_extension(&aurora().join("themes"));
        assert!(app.message.contains("Error"));
        assert_eq!(app.extensions.catalog.active(), Some((0, 0)));
        app.view.theme(None);
        assert_eq!(app.view.colors.background, BG);
        assert_eq!(app.tabs.current().document().text(), "á🌍");
        app.execute(Command::Undo);
        assert_eq!(app.tabs.current().document().text(), "");
    }
    #[test]
    fn tab_expansion_crlf_and_undo() -> Result<(), Box<dyn std::error::Error>> {
        let mut app = App::default();
        app.import_extension(&aurora());
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("x.rs");
        std::fs::write(&path, "// 🌍\r\nprueba")?;
        assert!(app.open(path));
        app.execute(Command::Move {
            target: crate::Target::Last,
            extend: false,
        });
        app.key(&Context::default(), Key::Tab, Modifiers::NONE);
        assert_eq!(
            app.tabs.current().document().text(),
            "// 🌍\r\n#[test]\r\nfn nombre() {\r\n\t\r\n}"
        );
        assert_eq!(app.tabs.current().selected().unwrap(), "nombre");
        app.execute(Command::Undo);
        assert_eq!(app.tabs.current().document().text(), "// 🌍\r\nprueba");
        Ok(())
    }
    #[test]
    fn scope_boundary_and_plain_tab() -> Result<(), Box<dyn std::error::Error>> {
        let mut app = App::default();
        app.import_extension(&aurora());
        app.execute(Command::Insert("hola".into()));
        assert!(!app.expand_prefix());
        app.key(&Context::default(), Key::Tab, Modifiers::NONE);
        assert_eq!(app.tabs.current().document().text(), "hola    ");
        let dir = tempfile::tempdir()?;
        app.tabs.save(&dir.path().join("x.rs"))?;
        app.execute(Command::Insert("prehola".into()));
        assert!(!app.expand_prefix());
        app.execute(Command::Insert(" hola".into()));
        assert!(app.expand_prefix());
        let editor = app.tabs.current();
        assert!(editor.document().text().ends_with("println!(\"Hola 🌍\");"));
        assert_eq!(
            editor
                .document()
                .byte_offset(editor.selection().head)
                .unwrap(),
            editor.document().text().len()
        );
        Ok(())
    }
    #[test]
    fn manager_blocks_typing_and_replaces_selection() -> Result<(), Box<dyn std::error::Error>> {
        let mut app = App::default();
        let ctx = Context::default();
        let dir = tempfile::tempdir()?;
        app.tabs.save(&dir.path().join("a.rs"))?;
        app.import_extension(&aurora());
        app.execute(Command::Insert("a".into()));
        app.execute(Command::SelectAll);
        app.key(&ctx, Key::X, Modifiers::COMMAND | Modifiers::SHIFT);
        assert!(app.blocked());
        let _frame = ctx.run(
            egui::RawInput {
                events: vec![egui::Event::Text("hola".into())],
                ..Default::default()
            },
            |ctx| {
                app.input(ctx);
                app.extensions_ui(ctx);
            },
        );
        assert_eq!(app.tabs.current().document().text(), "a");
        let i = app.extensions.catalog.packages()[0]
            .snippets
            .iter()
            .position(|s| s.name == "Saludo")
            .unwrap();
        assert!(app.extensions.catalog.insert_snippet(&mut app.tabs, 0, i)?);
        assert_eq!(
            app.tabs.current().document().text(),
            "println!(\"Hola 🌍\");"
        );
        app.execute(Command::Undo);
        assert_eq!(app.tabs.current().document().text(), "a");
        Ok(())
    }
}
