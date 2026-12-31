//! Adaptador de presentación para los eventos del cliente LSP.
mod actions;
use crate::App;
pub(crate) use actions::Menu;
use eframe::egui::{self, Context};
use std::path::Path;
pub(crate) use vrs_services::lsp::Client;
use vrs_services::lsp::{Response, Severity};

impl App {
    pub fn toggle_server(&mut self, ctx: &Context) {
        if self.client.take().is_some() {
            self.message = "rust-analyzer detenido".into();
            return;
        }
        let Some(root) = self
            .tree
            .project
            .root()
            .or_else(|| self.tabs.current().path().and_then(Path::parent))
        else {
            self.message = "Abre una carpeta o un archivo de Rust".into();
            return;
        };

        // El contexto se comparte solo para despertar la ventana cuando hay mensajes.
        let window = ctx.clone();
        match Client::start(root, move || window.request_repaint()) {
            Ok(client) => {
                self.message.clear();
                self.client = Some(client);
                ctx.request_repaint();
            }
            Err(e) => self.message = format!("rust-analyzer · {e}"),
        }
    }

    pub fn language(&mut self, ctx: &Context) {
        let blocked = self.blocked() || self.search.typing(ctx);
        let Some(client) = &mut self.client else {
            self.menu = None;
            return;
        };
        let update = match client.poll(&self.tabs, blocked) {
            Ok(update) => update,
            Err(e) => {
                self.client = None;
                self.menu = None;
                self.message = format!("LSP · {e}. Pulsa Rust para reiniciar.");
                return;
            }
        };
        if let Some(delay) = update.next_poll {
            ctx.request_repaint_after(delay);
        }
        match update.response {
            Some(Response::Completion(items)) => self.menu = Some(Menu::new(items)),
            Some(Response::Definition(location)) => self.definition(location),
            Some(Response::Message(message)) => self.message = message,
            None => {}
        }
    }
    pub fn problems(&mut self, ctx: &Context) {
        let Some(client) = &self.client else {
            return;
        };

        let diagnostics = client.diagnostics(&self.tabs);
        if diagnostics.is_empty() {
            return;
        }
        let mut jump = None;
        egui::TopBottomPanel::bottom("diagnostics")
            .resizable(true)
            .default_height(90.)
            .show(ctx, |ui| {
                ui.add_enabled_ui(!self.blocked(), |ui| {
                    ui.label(format!("Diagnósticos · {}", diagnostics.len()));
                    egui::ScrollArea::vertical().show(ui, |ui| {
                        for d in diagnostics {
                            let (line, column) = d.start();
                            let severity = match d.severity() {
                                Severity::Error => "Error",
                                Severity::Warning => "Aviso",
                                Severity::Info => "Info",
                            };
                            let label = format!(
                                "{severity} · {}:{}  {}",
                                line.saturating_add(1),
                                column.saturating_add(1),
                                d.message()
                            );
                            if ui.link(label).clicked() {
                                jump = d.selection(self.tabs.current());
                            }
                        }
                    });
                });
            });
        if let Some(selection) = jump {
            self.reveal_selection(selection);
        }
    }
    pub fn server_label(&self) -> &'static str {
        match &self.client {
            None => "Rust · iniciar",
            Some(c) if c.ready() => "Rust · detener",
            _ => "Rust · iniciando…",
        }
    }
}
#[cfg(test)]
mod tests;
