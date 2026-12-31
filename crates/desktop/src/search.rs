use crate::{App, project};
use eframe::egui::{self, Context, Key, RichText};
use std::{path::Path, time::Duration};
use vrs_services::search::{Search as Service, Source, Status};
use vrs_workspace::{OpenMode, Workspace};

#[derive(Default)]
pub struct Search {
    pub visible: bool,
    pub project: bool,
    focus: bool,
    query: String,
    service: Service,
    error: Option<String>,
    selected: Option<usize>,
}

impl Search {
    pub fn open(&mut self, project: bool) {
        if self.project != project {
            self.clear();
        }
        self.project = project;
        self.visible = true;
        self.focus = true;
    }
    pub fn clear(&mut self) {
        self.service.clear();
        self.error = None;
        self.selected = None;
    }
    pub fn close(&mut self) {
        self.service.cancel();
        self.visible = false;
        self.focus = false;
    }
    fn start(&mut self, root: Option<&Path>, tabs: &Workspace) {
        self.clear();
        if self.query.is_empty() {
            return;
        }
        let dir = if self.project {
            let Some(path) = root else {
                self.error = Some("Abre una carpeta primero".into());
                return;
            };
            Some(path)
        } else {
            None
        };

        if let Err(e) = self.service.start(&self.query, dir, tabs) {
            self.error = Some(e.to_string());
        }
    }
    fn status(&self) -> std::borrow::Cow<'_, str> {
        if let Some(error) = &self.error {
            return error.as_str().into();
        }
        match self.service.status() {
            Status::Idle => "".into(),
            Status::Running => "Buscando…".into(),
            Status::Cancelled => "Cancelada".into(),
            Status::Limit => "Límite alcanzado".into(),
            Status::Finished { skipped: 0 } => "Completada".into(),
            Status::Finished { skipped } => format!("{skipped} omitidos").into(),
            Status::Interrupted => "Búsqueda interrumpida".into(),
        }
    }
    pub fn typing(&self, ctx: &Context) -> bool {
        self.visible && (self.focus || ctx.memory(|m| m.has_focus("search_text".into())))
    }
    pub fn escape(&mut self, ctx: &Context) {
        if self.service.running() {
            self.service.cancel();
        } else {
            self.close();
        }
        ctx.memory_mut(|m| m.stop_text_input());
    }

    fn show(&mut self, ui: &mut egui::Ui, root: Option<&Path>, tabs: &Workspace) -> Option<usize> {
        let mut chosen = None;
        ui.horizontal(|ui| {
            ui.label(
                RichText::new(if self.project {
                    "BUSCAR EN CARPETA"
                } else {
                    "BUSCAR EN ARCHIVO"
                })
                .small()
                .color(crate::view::ACCENT),
            );
            if ui.small_button("×").clicked() {
                self.close();
            }
        });
        ui.horizontal(|ui| {
            for (project, label) in [(false, "Archivo"), (true, "Carpeta")] {
                if ui
                    .selectable_label(self.project == project, label)
                    .clicked()
                {
                    self.open(project);
                }
            }
        });
        let input = ui.add(
            egui::TextEdit::singleline(&mut self.query)
                .id("search_text".into())
                .hint_text("Texto exacto")
                .desired_width(f32::INFINITY),
        );
        if std::mem::take(&mut self.focus) {
            input.request_focus();
        }
        if input.changed() {
            self.clear();
        }
        let enter = input.lost_focus() && ui.input(|i| i.key_pressed(Key::Enter));
        ui.horizontal(|ui| {
            if ui.button("Buscar").clicked() || enter {
                input.surrender_focus();
                self.start(root, tabs);
            }
            if self.service.running() && ui.button("Cancelar").clicked() {
                self.service.cancel();
            }
        });
        self.service.poll();
        if self.service.running() {
            ui.ctx().request_repaint_after(Duration::from_millis(16));
        }
        ui.label(format!(
            "{} resultados · {}",
            self.service.hits().len(),
            self.status()
        ));
        ui.separator();
        egui::ScrollArea::vertical().show_rows(ui, 42., self.service.hits().len(), |ui, range| {
            for i in range {
                let hit = &self.service.hits()[i];
                let label = match hit.source() {
                    Source::Tab(id, _) => tabs
                        .editor(*id)
                        .map(|editor| project::title(tabs, *id, editor))
                        .unwrap_or_else(|| "Pestaña cerrada".into()),
                    Source::File(path) => root
                        .and_then(|p| path.strip_prefix(p).ok())
                        .unwrap_or(path)
                        .display()
                        .to_string(),
                };
                let title = format!("{} · {}   {}", label, hit.row() + 1, hit.preview());
                let button = egui::Button::new(title.as_str())
                    .selected(self.selected == Some(i))
                    .truncate();
                if ui
                    .add_sized([ui.available_width(), 42.], button)
                    .on_hover_text(title)
                    .clicked()
                {
                    chosen = Some(i);
                }
            }
        });
        chosen
    }
}

impl App {
    pub fn search_ui(&mut self, ctx: &Context) {
        let enabled = !self.blocked();
        egui::SidePanel::left("results")
            .default_width(300.)
            .min_width(210.)
            .show(ctx, |ui| {
                if let Some(i) = ui
                    .add_enabled_ui(enabled, |ui| {
                        self.search.show(ui, self.tree.project.root(), &self.tabs)
                    })
                    .inner
                {
                    self.goto_result(ctx, i);
                }
            });
    }
    fn goto_result(&mut self, ctx: &Context, i: usize) {
        let Some(hit) = self.search.service.hits().get(i) else {
            return;
        };
        match hit.source() {
            Source::Tab(id, _) => {
                if let Err(error) = self.tabs.show_document(*id, OpenMode::Permanent) {
                    self.message = error.to_string();
                    return;
                }
                self.switched();
            }
            Source::File(path) => {
                if !self.open(path.to_path_buf()) {
                    return;
                }
            }
        }
        let Some(selection) = self.search.service.selection(i, &self.tabs) else {
            self.message = "El texto cambió. Repite la búsqueda.".into();
            return;
        };
        if self.reveal_selection(selection) {
            self.search.selected = Some(i);
            ctx.memory_mut(|m| m.stop_text_input());
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use egui::{Event, Modifiers};
    use std::{fs, thread, time::Instant};

    type Result = std::result::Result<(), Box<dyn std::error::Error>>;

    fn finish(search: &mut Search) {
        let start = Instant::now();
        while search.service.running() {
            search.service.poll();
            assert!(start.elapsed() < Duration::from_secs(5));
            thread::yield_now();
        }
    }

    fn frame(app: &mut App, ctx: &Context, event: Event) {
        let _output = ctx.run(
            egui::RawInput {
                events: vec![event],
                ..Default::default()
            },
            |ctx| {
                app.input(ctx);
                if app.search.visible {
                    app.search_ui(ctx);
                }
            },
        );
    }

    fn press(key: Key, modifiers: Modifiers) -> Event {
        Event::Key {
            key,
            physical_key: None,
            pressed: true,
            repeat: false,
            modifiers,
        }
    }

    #[test]
    fn typing_and_cancelling_during_search_disconnects_old_results() -> Result {
        let mut app = App::default();
        let ctx = Context::default();
        // El productor no puede terminar sin que se vacíe el canal muchas veces.
        app.execute(crate::Command::Insert("x".repeat(5000)));
        frame(&mut app, &ctx, press(Key::F, Modifiers::COMMAND));
        frame(&mut app, &ctx, Event::Text("x".into()));
        assert_eq!(app.search.query, "x");
        assert_eq!(app.tabs.current().document().text().len(), 5000);
        frame(&mut app, &ctx, press(Key::Enter, Modifiers::NONE));
        assert!(app.search.service.running());
        frame(&mut app, &ctx, Event::Text("fin".into()));
        assert!(app.tabs.current().document().text().ends_with("fin"));
        frame(&mut app, &ctx, press(Key::Escape, Modifiers::NONE));
        assert!(!app.search.service.running());
        assert_eq!(app.search.status(), "Cancelada");
        Ok(())
    }

    #[test]
    fn project_search_uses_unsaved_text_and_opens_unicode_results() -> Result {
        let root = tempfile::tempdir()?;
        let folder = root.path().join("árbol");
        fs::create_dir(&folder)?;
        let file = folder.join("prueba.txt");
        fs::write(&file, "a\rb\r\nc\n🌐 e\u{301} e\u{301}")?;
        fs::write(root.path().join("bin"), b"e\x00")?;
        fs::write(root.path().join("invalid"), b"e\xff")?;
        fs::create_dir(root.path().join("target"))?;
        fs::write(root.path().join("target/out"), "e")?;
        let dirty = root.path().join("dirty");
        fs::write(&dirty, "eee")?;
        let mut app = App::default();
        assert!(app.open(root.path().into()));
        assert!(app.open(dirty));
        app.execute(crate::Command::SelectAll);
        app.execute(crate::Command::Insert("e".into()));
        app.search.open(true);
        app.search.query = "e".into();
        app.search.start(app.tree.project.root(), &app.tabs);
        finish(&mut app.search);
        assert_eq!(app.search.service.hits().len(), 3);
        assert_eq!(app.search.status(), "2 omitidos");
        assert_eq!(app.search.service.hits()[2].row(), 3);
        let ctx = Context::default();
        app.goto_result(&ctx, 2);
        assert_eq!(app.tabs.current().selected()?, "e\u{301}");
        assert_eq!(app.tabs.current().cursor()?, (3, 5));
        app.execute(crate::Command::Insert("z".into()));
        app.goto_result(&ctx, 2);
        assert!(app.message.contains("cambió"));
        app.goto_result(&ctx, 0);
        assert_eq!(app.tabs.current().selected()?, "e");
        Ok(())
    }

    #[test]
    fn old_search_hit_cannot_select_a_reopened_document() -> Result {
        let root = tempfile::tempdir()?;
        let path = root.path().join("ejemplo.txt");
        fs::write(&path, "mismo texto")?;
        let mut app = App::default();
        assert!(app.open(path.to_owned()));
        app.search.query = "texto".into();
        app.search.start(None, &app.tabs);
        finish(&mut app.search);
        assert_eq!(app.search.service.hits().len(), 1);
        app.tabs.close_confirmed();
        assert!(app.open(path));
        let reopened = app.tabs.active();
        app.goto_result(&Context::default(), 0);
        assert_eq!(app.tabs.active(), reopened);
        assert_eq!(app.tabs.current().selected()?, "");
        assert!(app.message.contains("cerrado"));
        Ok(())
    }
}
