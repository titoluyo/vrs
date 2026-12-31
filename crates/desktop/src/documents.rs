//! Traduce los efectos del flujo de documentos a la ventana actual.
use crate::{Action, App, TabAction};
use eframe::egui::{self, Context, ViewportCommand};
use egui_file_dialog::DialogState;
use std::path::PathBuf;
use vrs_app::{Dialog, Effect, Error, Intent, Opened, Outcome, Prompt, Reply};
use vrs_workspace::OpenMode;

impl App {
    pub(super) fn open(&mut self, path: PathBuf) -> bool {
        self.open_mode(path, false)
    }

    pub(super) fn open_mode(&mut self, path: PathBuf, preview: bool) -> bool {
        let mode = if preview {
            OpenMode::Preview
        } else {
            OpenMode::Permanent
        };
        match self.documents.open(&mut self.tabs, path, mode) {
            Ok(opened) => {
                self.opened(opened);
                true
            }
            Err(error) => {
                self.message = error.to_string();
                false
            }
        }
    }

    fn opened(&mut self, opened: Opened) {
        match opened {
            Opened::File(_) => self.switched(),
            Opened::Folder(project) => {
                self.tree.project = project;
                self.tree.visible = true;
                self.client = None;
                self.search.close();
                self.search.clear();
                self.message.clear();
            }
        }
    }

    pub(super) fn tab(&mut self, ctx: &Context, action: TabAction) {
        match action {
            TabAction::Pin(view) => self.tabs.pin(view),
            TabAction::Select(view) => {
                if !self.tabs.focus(view) {
                    return;
                }
            }
            TabAction::New => return self.dispatch(ctx, Action::New),
            TabAction::Close(view) => return self.request(ctx, Intent::CloseTab(view)),
        }
        self.switched();
    }

    pub(super) fn request(&mut self, ctx: &Context, intent: Intent) {
        let result = self.documents.dispatch(&mut self.tabs, intent);
        self.apply(ctx, result);
    }

    pub(super) fn answer(&mut self, ctx: &Context, prompt: Prompt, reply: Reply) {
        let result = self.documents.answer(&mut self.tabs, prompt, reply);
        ctx.memory_mut(|m| m.stop_text_input());
        self.apply(ctx, result);
    }

    pub(super) fn apply(&mut self, ctx: &Context, result: Result<Outcome, Error>) {
        let outcome = match result {
            Ok(outcome) => outcome,
            Err(error) => {
                self.message = error.to_string();
                return;
            }
        };
        match outcome.effect {
            Effect::None => {}
            Effect::Opened(opened) => {
                self.opened(opened);
            }
            Effect::Switched => self.switched(),
            Effect::Import(path) => self.import_extension(&path),
            Effect::Exit => ctx.send_viewport_cmd(ViewportCommand::Close),
            Effect::Prompt(prompt) => match prompt.dialog() {
                Dialog::File => self.dialog.pick_file(),
                Dialog::Folder | Dialog::Extension => self.dialog.pick_directory(),
                Dialog::SaveAs => self.dialog.save_file(),
                Dialog::Confirm => self.switched(),
            },
        }
        if outcome.saved {
            self.message = match self.tree.project.refresh() {
                Ok(()) => "Guardado".into(),
                Err(error) => format!("Guardado · {error}"),
            };
        }
    }

    pub(super) fn dialogs(&mut self, ctx: &Context) {
        let Some(prompt) = self.documents.prompt() else {
            return;
        };
        if prompt.dialog() != Dialog::Confirm {
            self.dialog.update(ctx);
            if let Some(path) = self.dialog.take_picked() {
                self.answer(ctx, prompt, Reply::Path(path));
            } else if self.dialog.state() == DialogState::Cancelled {
                self.answer(ctx, prompt, Reply::Cancel);
            }
            return;
        }
        let mut reply = None;
        let modal = egui::Modal::new("dirty".into()).show(ctx, |ui| {
            ui.heading("Cambios sin guardar");
            let target = prompt
                .target_path(&self.tabs)
                .map(|path| path.display().to_string())
                .unwrap_or_else(|| self.name());
            ui.label(format!("¿Guardar los cambios de «{target}»?"));
            ui.add_space(12.);
            ui.horizontal(|ui| {
                if ui.button("Guardar").clicked() {
                    reply = Some(Reply::Save);
                }
                if ui.button("Descartar").clicked() {
                    reply = Some(Reply::Discard);
                }
                if ui.button("Cancelar").clicked() {
                    reply = Some(Reply::Cancel);
                }
            });
        });
        if modal.should_close() {
            reply = Some(Reply::Cancel);
        }
        if let Some(reply) = reply {
            self.answer(ctx, prompt, reply);
        }
    }
}
