#![forbid(unsafe_code)]
//! Coordinación de documentos. El adaptador muestra los diálogos y devuelve
//! sus respuestas al mismo flujo, independientemente del origen del comando.
mod actions;
mod dropped;
mod line_copy;
pub use actions::Dispatch;
pub use dropped::Dropped;
pub use line_copy::LineCopy;
pub mod project;
use std::{
    collections::BTreeMap,
    path::{Path, PathBuf},
};
use vrs_workspace::{CloseStatus, DocumentId, OpenMode, ViewId, Workspace};

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error(transparent)]
    Command(vrs_workspace::Error),
    #[error("Hay una operación en curso")]
    Busy,
    #[error("La respuesta ya no corresponde al documento activo")]
    Stale,
    #[error("Respuesta incompatible con el diálogo")]
    InvalidReply,
    #[error("Error al abrir · {path} · {source}")]
    Open {
        path: PathBuf,
        source: vrs_workspace::Error,
    },
    #[error("Error al guardar · {0}")]
    Save(#[source] vrs_workspace::Error),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Dialog {
    File,
    Folder,
    Extension,
    SaveAs,
    Confirm,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Prompt {
    dialog: Dialog,
    view: ViewId,
    revision: u64,
    serial: u64,
}

impl Prompt {
    /// Distingue respuestas asíncronas de dos diálogos para la misma vista.
    pub fn token(self) -> u64 {
        self.serial
    }

    pub fn dialog(self) -> Dialog {
        self.dialog
    }
    /// Ruta del documento consultado, incluso si otro grupo muestra un homónimo.
    pub fn target_path(self, tabs: &Workspace) -> Option<&Path> {
        tabs.editor(self.view.document())?.path()
    }

    pub fn view(self) -> ViewId {
        self.view
    }
}

pub enum Intent {
    New,
    Open,
    Folder,
    Import,
    Save,
    SaveAs,
    CloseTab(ViewId),
    CloseWindow,
}

pub enum Reply {
    Path(PathBuf),
    Save,
    Discard,
    Cancel,
}

#[derive(Debug, PartialEq, Eq)]
pub enum Opened {
    File(ViewId),
    Folder(project::Project),
}

#[derive(Debug, PartialEq, Eq)]
pub enum Effect {
    None,
    Switched,
    Prompt(Prompt),
    Opened(Opened),
    Import(PathBuf),
    Exit,
}

/// Un guardado puede provocar otro diálogo o el cierre de la ventana.
#[derive(Debug, PartialEq, Eq)]
#[must_use]
pub struct Outcome {
    pub effect: Effect,
    pub saved: bool,
}

enum Close {
    Tab,
    // Los descartes se autorizan por revisión y solo se hacen efectivos al salir.
    Window(BTreeMap<DocumentId, u64>),
}

#[derive(Default)]
enum State {
    #[default]
    Ready,
    Waiting(Prompt, Option<Close>),
    Closing,
}

#[derive(Default)]
pub struct Documents {
    state: State,
    serial: u64,
}

impl Documents {
    pub fn prompt(&self) -> Option<Prompt> {
        match self.state {
            State::Waiting(prompt, _) => Some(prompt),
            _ => None,
        }
    }

    pub fn closing(&self) -> bool {
        matches!(self.state, State::Closing)
    }

    fn ready(&self) -> Result<(), Error> {
        if matches!(self.state, State::Ready) {
            Ok(())
        } else {
            Err(Error::Busy)
        }
    }

    pub fn open(
        &self,
        tabs: &mut Workspace,
        path: PathBuf,
        mode: OpenMode,
    ) -> Result<Opened, Error> {
        self.ready()?;
        let result = if path.is_dir() {
            project::Project::open(&path)
                .map(Opened::Folder)
                .map_err(vrs_workspace::Error::Io)
        } else {
            tabs.open(&path, mode).map(Opened::File)
        };
        result.map_err(|source| Error::Open { path, source })
    }

    pub fn dispatch(&mut self, tabs: &mut Workspace, intent: Intent) -> Result<Outcome, Error> {
        self.ready()?;
        let effect = match intent {
            Intent::New => {
                tabs.new_document();
                Effect::Switched
            }
            Intent::Open => self.ask(tabs, Dialog::File, None),
            Intent::Folder => self.ask(tabs, Dialog::Folder, None),
            Intent::Import => self.ask(tabs, Dialog::Extension, None),
            Intent::SaveAs => self.ask(tabs, Dialog::SaveAs, None),
            Intent::Save => return self.save(tabs, None, None),
            Intent::CloseTab(view) => match tabs.request_close(view) {
                CloseStatus::Stale => return Err(Error::Stale),
                CloseStatus::NeedsConfirmation => self.ask(tabs, Dialog::Confirm, Some(Close::Tab)),
                CloseStatus::Closed => Effect::Switched,
            },
            Intent::CloseWindow => self.advance(tabs, Some(Close::Window(BTreeMap::new()))),
        };
        Ok(Outcome {
            effect,
            saved: false,
        })
    }

    fn ask(&mut self, tabs: &Workspace, dialog: Dialog, close: Option<Close>) -> Effect {
        self.serial += 1;
        let prompt = Prompt {
            dialog,
            view: tabs.active(),
            revision: tabs.current().revision(),
            serial: self.serial,
        };
        self.state = State::Waiting(prompt, close);
        Effect::Prompt(prompt)
    }

    /// Una respuesta de un diálogo anterior nunca consume una pregunta nueva.
    pub fn answer(
        &mut self,
        tabs: &mut Workspace,
        prompt: Prompt,
        reply: Reply,
    ) -> Result<Outcome, Error> {
        if self.prompt() != Some(prompt) {
            return Err(Error::Stale);
        }
        let State::Waiting(_, close) = std::mem::take(&mut self.state) else {
            return Err(Error::Stale);
        };
        if prompt.view != tabs.active() || prompt.revision != tabs.current().revision() {
            return Err(Error::Stale);
        }
        let effect = match (prompt.dialog, reply) {
            (_, Reply::Cancel) => Effect::None,
            (Dialog::File | Dialog::Folder, Reply::Path(path)) => {
                Effect::Opened(self.open(tabs, path, OpenMode::Permanent)?)
            }
            (Dialog::Extension, Reply::Path(path)) => Effect::Import(path),
            (Dialog::SaveAs, Reply::Path(path)) => return self.save(tabs, Some(path), close),
            (Dialog::Confirm, Reply::Save) => return self.save(tabs, None, close),
            (Dialog::Confirm, Reply::Discard) => {
                let mut close = close.ok_or(Error::InvalidReply)?;
                if let Close::Window(discarded) = &mut close {
                    discarded.insert(prompt.view.document(), prompt.revision);
                }
                self.advance(tabs, Some(close))
            }
            _ => return Err(Error::InvalidReply),
        };
        Ok(Outcome {
            effect,
            saved: false,
        })
    }

    fn save(
        &mut self,
        tabs: &mut Workspace,
        path: Option<PathBuf>,
        close: Option<Close>,
    ) -> Result<Outcome, Error> {
        let Some(path) = path.or_else(|| tabs.current().path().map(PathBuf::from)) else {
            return Ok(Outcome {
                effect: self.ask(tabs, Dialog::SaveAs, close),
                saved: false,
            });
        };
        tabs.save(&path).map_err(Error::Save)?;
        Ok(Outcome {
            effect: self.advance(tabs, close),
            saved: true,
        })
    }

    fn advance(&mut self, tabs: &mut Workspace, close: Option<Close>) -> Effect {
        match close {
            None => Effect::None,
            Some(Close::Tab) => {
                tabs.close_confirmed();
                Effect::Switched
            }
            Some(Close::Window(discarded)) => {
                if let Some(view) =
                    tabs.dirty_view(|id, revision| discarded.get(&id) != Some(&revision))
                {
                    tabs.focus(view);
                    return self.ask(tabs, Dialog::Confirm, Some(Close::Window(discarded)));
                }
                self.state = State::Closing;
                Effect::Exit
            }
        }
    }
}
