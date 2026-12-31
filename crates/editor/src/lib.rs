#![forbid(unsafe_code)]
//! Modelo de edición UTF-8. Un documento y un historial para todas sus vistas.
//! Las posiciones cuentan grafemas desde cero. Los saltos CRLF son indivisibles.
mod clipboard;
mod cursors;
mod indent;
mod indentation;
pub use indentation::Indentation;
mod jump;
pub use jump::LineJump;
mod navigation;
pub mod syntax;
mod words;

use cursors::Cursors;
pub use navigation::{Line, Target};
use std::path::{Path, PathBuf};
use vrs_core::Edit;
pub use vrs_core::{Document, Error, Position, Selection, TAB_SIZE, TabSize, utf16_units};

#[derive(Debug, PartialEq)]
pub enum Command {
    Insert(String),
    Paste { text: String, line: bool },
    Cut,
    SetIndentation(Indentation),
    DetectIndentation,
    TrimTrailingWhitespace,
    ConvertIndentation { spaces: bool },
    Indent,
    Outdent,
    Newline,
    InsertLine { above: bool },
    Delete { backward: bool },
    DeleteWord { backward: bool },
    Move { target: Target, extend: bool },
    SelectAll,
    Undo,
    Redo,
}

/// Toda modificación de texto pasa por execute para mantener las anclas,
/// la revisión y la caché de sintaxis sincronizadas.
pub struct Editor {
    doc: Document,
    indentation: Indentation,
    cursors: Cursors,
    states: Vec<syntax::State>,
    revision: u64,
    eol: &'static str,
}

impl Default for Editor {
    fn default() -> Self {
        Self::new(Document::default())
    }
}

impl Editor {
    /// Adopta el documento sin copiar el texto ni reiniciar su historial.
    pub fn new(doc: Document) -> Self {
        let text = doc.text();
        let eol = match text.find(['\r', '\n']).and_then(|i| text.get(i..)) {
            Some(tail) if tail.starts_with("\r\n") => "\r\n",
            Some(tail) if tail.starts_with('\r') => "\r",
            None if cfg!(windows) => "\r\n",
            _ => "\n",
        };
        Self {
            indentation: Indentation::detect(text),
            doc,
            eol,
            revision: 0,
            cursors: Cursors::default(),
            states: Vec::new(),
        }
    }

    pub fn open(path: PathBuf) -> Result<Self, Error> {
        Ok(Self::new(Document::open(path)?))
    }

    pub fn save(&mut self, path: &Path) -> Result<(), Error> {
        self.doc.save(path)
    }

    pub fn document(&self) -> &Document {
        &self.doc
    }
    pub fn path(&self) -> Option<&Path> {
        self.doc.path()
    }
    pub fn indentation(&self) -> Indentation {
        self.indentation
    }
    pub fn eol(&self) -> &'static str {
        self.eol
    }
    /// Solo aumenta cuando cambia el texto, incluso al deshacer o rehacer.
    pub fn revision(&self) -> u64 {
        self.revision
    }
    pub fn selection(&self) -> Selection {
        self.cursors.active.selection
    }

    /// Consulta otra vista sin alterar el cursor activo ni la columna preferida.
    pub fn selection_for(&self, view: usize) -> Option<Selection> {
        self.cursors.selection_for(view)
    }

    /// La primera activación vincula la selección inicial a una vista.
    pub fn activate(&mut self, view: usize) {
        self.cursors.activate(view);
    }
    /// Al cerrar la vista activa, recupera una de las selecciones restantes.
    pub fn detach(&mut self, view: usize) {
        self.cursors.detach(view);
    }

    fn changed(&mut self, edit: &Edit) -> Result<(), Error> {
        self.revision += 1;
        self.cursors.translate(&self.doc, edit)
    }

    pub fn dirty(&self) -> bool {
        self.doc.is_modified() && (self.path().is_some() || !self.doc.text().is_empty())
    }

    /// Valida antes de cambiar la selección, conservando su orientación.
    pub fn select(&mut self, selection: Selection) -> Result<(), Error> {
        // Todas las posiciones entre cero y el extremo mayor son válidas.
        self.doc.byte_offset(selection.anchor.max(selection.head))?;
        self.cursors.active.selection = selection;
        self.cursors.active.preferred_column = None;
        Ok(())
    }
    pub fn selected(&self) -> Result<&str, Error> {
        let Selection { anchor, head } = self.selection();
        let a = self.doc.byte_offset(anchor.min(head))?;
        let b = self.doc.byte_offset(anchor.max(head))?;
        self.doc
            .text()
            .get(a..b)
            .ok_or(Error::InvalidPosition(head))
    }

    /// Una operación de historial para todos los rangos. Conservar el cursor
    /// original al deshacer y desplazar las otras vistas según cada cambio.
    fn edit_ranges<'a>(
        &mut self,
        first: usize,
        replacements: impl IntoIterator<Item = (std::ops::Range<usize>, &'a str)>,
    ) -> Result<(), Error> {
        let selection = self.selection();
        self.cursors.capture(&self.doc)?;
        let edit = self.doc.replace_many(selection, replacements)?;
        self.apply_batch(first, edit)
    }

    fn apply_batch(&mut self, first: usize, edit: Option<Edit>) -> Result<(), Error> {
        if let Some(edit) = edit {
            self.states.truncate(first);
            self.changed(&edit)?;
            self.select(
                edit.restored_selection(&self.doc)
                    .ok_or(Error::InvalidPosition(self.selection().head))?,
            )?;
        }
        Ok(())
    }

    fn replace(&mut self, selection: Selection, text: &str) -> Result<Position, Error> {
        let Selection { anchor, head } = selection;
        let byte = self.doc.byte_offset(anchor.min(head))?;
        let row = if self.states.is_empty() {
            0
        } else {
            self.doc.utf16_position(anchor.min(head))?.line
        };
        self.cursors.capture(&self.doc)?;
        let change = if selection == self.selection() {
            self.doc.replace_selected(selection, text)?
        } else {
            // Retroceso y Supr expanden el cursor sin seleccionar texto.
            self.doc.replace_edit(selection, text)?
        };
        if let Some(edit) = change {
            self.states
                .truncate(row.saturating_sub(usize::from(text.starts_with('\n'))));
            self.changed(&edit)?;
        }
        self.doc
            .position_after(byte + text.len())
            .ok_or(Error::InvalidPosition(head))
    }

    pub fn execute(&mut self, cmd: Command) -> Result<(), Error> {
        let mut selection = self.selection();
        let next = match cmd {
            Command::Move { target, extend } => {
                let vertical = matches!(target, Target::Rows(_));
                let next = self.destination(target, extend)?;
                if !vertical {
                    self.cursors.active.preferred_column = None;
                }
                if !extend {
                    self.cursors.active.selection.anchor = next;
                }
                self.cursors.active.selection.head = next;
                return Ok(());
            }
            Command::SelectAll => {
                self.cursors.active.selection = Selection {
                    anchor: Position(0),
                    head: self.last()?,
                };
                self.cursors.active.preferred_column = None;
                return Ok(());
            }
            Command::DetectIndentation => {
                self.indentation = Indentation::detect(self.doc.text());
                return Ok(());
            }
            Command::TrimTrailingWhitespace => return self.trim_trailing_whitespace(),
            Command::SetIndentation(value) => {
                self.indentation = value;
                return Ok(());
            }
            Command::ConvertIndentation { spaces } => return self.convert_indentation(spaces),
            Command::Indent | Command::Outdent => return self.indent(cmd == Command::Outdent),
            Command::Paste { text, line } => return self.paste(text, line),
            Command::Cut => return self.cut(),
            Command::Insert(text) => self.replace(selection, &text)?,
            Command::InsertLine { above } => return self.insert_line(above),
            Command::Newline => self.newline(selection)?,
            Command::DeleteWord { backward } => return self.delete_word(backward),
            Command::Delete { backward } => {
                if selection.head == selection.anchor {
                    let target = if backward {
                        Target::Left
                    } else {
                        Target::Right
                    };
                    selection.head = self.destination(target, true)?;
                }
                self.replace(selection, "")?
            }
            Command::Undo | Command::Redo => {
                self.cursors.capture(&self.doc)?;
                let edit = if cmd == Command::Undo {
                    self.doc.undo_edit()
                } else {
                    self.doc.redo_edit()
                };
                let Some(edit) = edit else { return Ok(()) };
                self.states.clear();
                self.changed(&edit)?;
                if let Some(original) = edit.restored_selection(&self.doc) {
                    return self.select(original);
                }
                self.doc
                    .position_after(edit.end)
                    .ok_or(Error::InvalidPosition(selection.head))?
            }
        };
        self.cursors.active.preferred_column = None;
        self.cursors.active.selection = Selection {
            anchor: next,
            head: next,
        };
        Ok(())
    }
}
