//! La opción conserva la ruta nativa o la acción de la lista que se mostró.
mod indent;
mod keyboard;
mod palette;
use super::{
    Error, Session,
    ffi::{Directive, FileMark, FileRow, Matches, Task},
};
use std::path::PathBuf;
use vrs_app::Opened;
use vrs_commands::{Action, Platform};
use vrs_editor::{LineJump, Selection};
use vrs_services::files::{self, Files, Location, highlights, split_location};
use vrs_workspace::{OpenMode, ViewId};

enum Mode {
    Indent(ViewId, indent::Stage),
    Quick(Option<Files>),
    Keyboard,
}

enum Item {
    Indent(ViewId, indent::Operation),
    File(PathBuf, Option<Location>),
    Command(Action),
}

struct PendingJump {
    view: ViewId,
    revision: u64,
    selection: Selection,
    target: Location,
}

#[derive(Default)]
pub(super) struct Picker {
    mode: Option<Mode>,
    jump: Option<PendingJump>,
    generation: u64,
    items: Vec<Item>,
    recent: Vec<Action>,
    keybinding_precedence: bool,
}

// Nombres del perfil en inglés. El filtro también acepta el título en español y el ID.
fn label(action: Action) -> &'static str {
    use Action::*;
    match action {
        Complete => "Trigger Suggest",
        Definition => "Go to Definition",
        Server => "Rust: Toggle rust-analyzer (trusted projects only)",
        ImportExtension => "Extensions: Import from Folder...",
        SearchFile => "Find",
        SearchProject => "Search: Find in Files",
        Panel => "View: Toggle Primary Side Bar Visibility",
        FocusSide => "View: Focus into Primary Side Bar",
        CloseSide => "View: Close Primary Side Bar",
        MoveSide => "View: Toggle Primary Side Bar Position",
        Secondary => "View: Toggle Secondary Side Bar Visibility",
        Bottom => "View: Toggle Panel Visibility",
        ClearCommandHistory => "Clear Command History",
        MaximizePanel => "View: Toggle Maximized Panel",
        ShowExplorer => "View: Show Explorer",
        Extensions => "View: Show Extensions",
        QuickOpen => "Go to File...",
        GoLine => "Go to Line...",
        Split => "View: Split Editor",
        Keyboard => "Preferences: Open Keyboard Shortcuts",
        Open => "File: Open File...",
        New => "File: New Text File",
        Save => "File: Save",
        SaveAs => "File: Save As...",
        Folder => "File: Open Folder...",
        Close => "View: Close Editor",
        CloseWindow => "Close Window",
        Quit => "Exit",
        IndentationToSpaces => "Convert Indentation to Spaces",
        IndentationToTabs => "Convert Indentation to Tabs",
        InsertLineAbove => "Insert Line Above",
        InsertLineBelow => "Insert Line Below",
        Undo => "Undo",
        Redo => "Redo",
        All => "Select All",
        First => "Go to Beginning of File",
        Last => "Go to End of File",
        GroupOne => "View: Focus First Editor Group",
        GroupTwo => "View: Focus Second Editor Group",
        Palette => "Show All Commands",
        Previous => "View: Open Previous Recently Used Editor in Group",
        Next => "View: Open Next Recently Used Editor in Group",
        NextEditor => "View: Open Next Editor",
        PreviousEditor => "View: Open Previous Editor",
        NextEditorInGroup => "View: Open Next Editor in Group",
        PreviousEditorInGroup => "View: Open Previous Editor in Group",
    }
}

impl Picker {
    pub(super) fn mode_active(&self) -> bool {
        self.mode.is_some()
    }
}

impl Session {
    pub(super) fn clear_command_history(&mut self) {
        self.picker.recent.clear();
    }

    pub(super) fn start_picker(&mut self, action: Action) -> Result<Directive, Error> {
        let (mode, task) = match action {
            Action::QuickOpen => (Mode::Quick(None), Task::Quick),
            Action::Palette => (Mode::Quick(None), Task::Palette),
            Action::GoLine => (Mode::Quick(None), Task::GoLine),
            Action::Keyboard => (Mode::Keyboard, Task::Keyboard),
            _ => return Err(vrs_app::Error::InvalidReply.into()),
        };
        self.cancel_input();
        self.picker.mode = Some(mode);
        Ok(task.into())
    }

    pub(super) fn cancel_input(&mut self) {
        self.resolver.cancel();
        self.picker.mode = None;
        self.picker.jump = None;
        self.picker.items.clear();
    }

    pub(super) fn set_keybinding_precedence(&mut self, enabled: bool) {
        self.picker.keybinding_precedence = enabled;
    }

    #[cfg(test)]
    pub(super) fn filter(&mut self, query: &str) -> Result<Matches, Error> {
        self.filter_visible(query, true)
    }

    pub(super) fn filter_visible(
        &mut self,
        query: &str,
        primary_visible: bool,
    ) -> Result<Matches, Error> {
        let picker = &mut self.picker;
        let mode = picker.mode.as_mut().ok_or(vrs_app::Error::Stale)?;
        picker.items.clear();
        picker.generation += 1;
        let mut rows = Vec::new();
        let mut bindings = Vec::new();
        let mut indentation = Vec::new();
        let mut pending = false;
        // La tecla solo elige el prefijo inicial. Cambiarlo invalida también
        // las filas y los resultados pendientes de la consulta anterior.
        let task = match mode {
            Mode::Indent(view, stage) => {
                stage.filter(*view, query, &mut picker.items, &mut indentation)
            }
            Mode::Keyboard => {
                bindings =
                    keyboard::filter(query, Platform::current(), picker.keybinding_precedence);
                Task::Keyboard
            }
            Mode::Quick(files) if query.starts_with(':') => {
                *files = None;
                Task::GoLine
            }
            Mode::Quick(files) if query.starts_with('>') => {
                *files = None;
                bindings =
                    palette::commands(&mut picker.items, &picker.recent, query, primary_visible);
                Task::Palette
            }
            Mode::Quick(slot) => {
                let (query, location) = split_location(query);
                let root = self.navigation.root();
                let results = if query.is_empty() {
                    *slot = None;
                    files::recent(root, &self.tabs)
                } else {
                    let files = match slot {
                        Some(files) => files,
                        None => slot.insert(Files::start(root, &self.tabs)?),
                    };
                    pending = files.poll();
                    files.matches(query)
                };
                for file in results {
                    let marks = highlights(&file.label, query)
                        .into_iter()
                        .map(|range| FileMark {
                            start: range.start,
                            length: range.len(),
                        })
                        .collect();
                    rows.push(FileRow {
                        id: file.id,
                        label: file.label.into_owned(),
                        marks,
                    });
                    picker
                        .items
                        .push(Item::File(file.path.to_owned(), location));
                }
                Task::Quick
            }
        };
        Ok(Matches {
            indentation,
            task,
            bindings,
            rows,
            pending,
            generation: picker.generation,
        })
    }

    pub(super) fn forget_recent(&mut self, generation: u64, row: usize) -> Result<(), Error> {
        self.ready()?;
        let picker = &mut self.picker;
        // Solo el historial presenta archivos sin inventario de búsqueda.
        if generation != picker.generation || !matches!(picker.mode, Some(Mode::Quick(None))) {
            return Err(vrs_app::Error::Stale.into());
        }
        let Some(Item::File(path, _)) = picker.items.get(row) else {
            return Err(vrs_app::Error::Stale.into());
        };
        if !self.tabs.forget_recent(path) {
            return Err(vrs_app::Error::Stale.into());
        }
        picker.items.clear();
        Ok(())
    }

    pub(super) fn choose(&mut self, generation: u64, row: usize) -> Result<Directive, Error> {
        self.choose_in(generation, row, OpenMode::Permanent)
    }

    pub(super) fn choose_beside(
        &mut self,
        generation: u64,
        row: usize,
    ) -> Result<Directive, Error> {
        self.choose_in(generation, row, OpenMode::Beside)
    }

    fn choose_in(
        &mut self,
        generation: u64,
        row: usize,
        mode: OpenMode,
    ) -> Result<Directive, Error> {
        self.ready()?;
        if generation != self.picker.generation
            || row >= self.picker.items.len()
            || (mode == OpenMode::Beside && !matches!(self.picker.items[row], Item::File(..)))
        {
            return Err(vrs_app::Error::Stale.into());
        }
        let item = self.picker.items.swap_remove(row);
        self.cancel_input();
        match item {
            Item::Indent(view, op) => self.choose_indent(view, op),
            Item::Command(action) => {
                let directive = self.dispatch(action)?;
                if action != Action::ClearCommandHistory {
                    self.picker.recent.retain(|previous| *previous != action);
                    self.picker.recent.insert(0, action);
                }
                Ok(directive)
            }
            Item::File(path, location) => {
                let Opened::File(view) = self.documents.open(&mut self.tabs, path, mode)? else {
                    return Err(Error::Folder);
                };
                self.picker.jump = location.map(|target| PendingJump {
                    view,
                    revision: self.tabs.current().revision(),
                    selection: self.tabs.current().selection(),
                    target,
                });
                Ok(Task::Refresh.into())
            }
        }
    }

    /// Se consulta tras el lote normal de indexación, sin recorrer el sufijo.
    /// Una edición, cambio de vista o selección posterior tiene prioridad.
    pub(super) fn finish_location(&mut self) -> Result<bool, Error> {
        let Some(jump) = self.picker.jump.take() else {
            return Ok(false);
        };
        let editor = self.tabs.current();
        if self.ready().is_err()
            || self.tabs.active() != jump.view
            || editor.revision() != jump.revision
            || editor.selection() != jump.selection
        {
            return Ok(false);
        }
        match editor.file_jump(jump.target.line, jump.target.column) {
            LineJump::Ready { row, column } => {
                let point = super::ffi::Point {
                    row,
                    column: column.unwrap_or_default(),
                };
                self.point(jump.view.token(), point, false)?;
                Ok(true)
            }
            LineJump::Pending => {
                self.picker.jump = Some(jump);
                Ok(false)
            }
            LineJump::Prompt => Err(Error::Position),
        }
    }
}
