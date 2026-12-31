//! Identidad de diagnósticos y menús de completado en la sesión de Qt.
use super::{
    Error, Session,
    ffi::{Directive, LanguageUpdate, Task},
};
use std::path::Path;
use vrs_app::Opened;
use vrs_editor::Command;
use vrs_services::lsp::{Client, Completions, Query, Response, Severity};
use vrs_workspace::{OpenMode, ViewId, Workspace};

#[derive(Default)]
pub(super) struct Language {
    client: Option<Client>,
    reported: Option<(ViewId, u64, u64)>,
    generation: u64,
    menu: u64,
    suggestions: Option<Completions>,
}

fn identity(client: &Client, tabs: &Workspace) -> (ViewId, u64, u64) {
    (
        tabs.active(),
        tabs.current().revision(),
        client.diagnostics_epoch(tabs),
    )
}

impl Language {
    #[cfg(test)]
    pub(super) fn pending(&self) -> bool {
        self.client.as_ref().is_some_and(Client::pending)
    }

    pub(super) fn stop(&mut self) {
        self.client = None;
        self.suggestions = None;
        self.reported = None;
        self.generation += 1;
    }
}

impl Session {
    pub(super) fn toggle_server(&mut self) -> Result<Directive, Error> {
        self.ready()?;
        if self.language.client.is_some() {
            self.language.stop();
        } else {
            let root = self
                .navigation
                .root()
                .or_else(|| self.tabs.current().path().and_then(Path::parent))
                .ok_or(Error::NoServer)?;
            // El temporizador de Qt consulta el canal en el hilo propietario.
            // Ningún hilo de E/S guarda punteros a la ventana.
            self.language.client = Some(Client::start(root, || {}).map_err(Error::Language)?);
        }
        Ok(Task::Language.into())
    }

    pub(super) fn query_language(&mut self, query: Query) -> Result<Directive, Error> {
        self.ready()?;
        self.dismiss_suggestions();
        self.language
            .client
            .as_mut()
            .ok_or(Error::NoServer)?
            .request(&self.tabs, query)
            .map_err(Error::Language)?;
        Ok(Task::Language.into())
    }

    pub(super) fn language_update(&mut self, blocked: bool) -> Result<LanguageUpdate, Error> {
        let blocked = blocked
            || self.ready().is_err()
            || self.picker.mode_active()
            || self.navigation.cycling();
        let state = &mut self.language;
        let mut ui = LanguageUpdate {
            running: false,
            ready: false,
            message: String::new(),
            changed: false,
            problems: Vec::new(),
            generation: state.generation,
            suggestions: Vec::new(),
            menu: 0,
            reveal: false,
        };
        let Some(client) = state.client.as_mut() else {
            return Ok(ui);
        };
        let update = match client.poll(&self.tabs, blocked) {
            Ok(update) => update,
            Err(error) => {
                state.stop();
                return Err(Error::Language(error));
            }
        };
        ui.running = true;
        ui.ready = client.ready();
        match update.response {
            Some(Response::Completion(items)) => {
                state.menu += 1;
                ui.suggestions = items.labels().map(str::to_owned).collect();
                state.suggestions = Some(items);
            }
            Some(Response::Definition(definition)) => {
                if !matches!(
                    self.documents.open(
                        &mut self.tabs,
                        definition.path().to_owned(),
                        OpenMode::Permanent
                    )?,
                    Opened::File(_)
                ) {
                    return Err(Error::Folder);
                }
                let selection = definition
                    .selection(self.tabs.current())
                    .ok_or(Error::Position)?;
                self.tabs.select(selection)?;
                ui.reveal = true;
            }
            Some(Response::Message(message)) => ui.message = message,
            None => {}
        }
        if let Some(items) = &state.suggestions {
            if items.current(client, &self.tabs) {
                ui.menu = state.menu;
            } else {
                state.suggestions = None;
            }
        }
        let key = identity(client, &self.tabs);
        if state.reported != Some(key) {
            state.reported = Some(key);
            state.generation += 1;
            ui.generation = state.generation;
            ui.changed = true;
            ui.problems = client
                .diagnostics(&self.tabs)
                .iter()
                .map(|problem| {
                    let severity = match problem.severity() {
                        Severity::Error => "Error",
                        Severity::Warning => "Aviso",
                        Severity::Info => "Info",
                    };
                    let (line, column) = problem.start();
                    format!(
                        "{severity} · {}:{}  {}",
                        line.saturating_add(1),
                        column.saturating_add(1),
                        problem.message()
                    )
                })
                .collect();
        }
        Ok(ui)
    }

    pub(super) fn problem(&mut self, generation: u64, row: usize) -> Result<Directive, Error> {
        self.ready()?;
        let client = self.language.client.as_ref().ok_or(Error::NoServer)?;
        if generation != self.language.generation
            || self.language.reported != Some(identity(client, &self.tabs))
        {
            return Err(vrs_app::Error::Stale.into());
        }
        let selection = client
            .diagnostics(&self.tabs)
            .get(row)
            .and_then(|d| d.selection(self.tabs.current()))
            .ok_or(Error::Position)?;
        self.tabs.select(selection)?;
        Ok(Task::Reveal.into())
    }

    pub(super) fn dismiss_suggestions(&mut self) {
        self.language.suggestions = None;
    }

    pub(super) fn complete(&mut self, menu: u64, row: usize) -> Result<Directive, Error> {
        self.ready()?;
        if menu != self.language.menu {
            return Err(vrs_app::Error::Stale.into());
        }
        let client = self.language.client.as_ref().ok_or(Error::NoServer)?;
        let (selection, text) = self
            .language
            .suggestions
            .take()
            .and_then(|items| items.choose(row, client, &self.tabs))
            .ok_or(vrs_app::Error::Stale)?;
        self.tabs.select(selection)?;
        self.tabs.execute(Command::Insert(text))?;
        Ok(Task::Reveal.into())
    }
}
