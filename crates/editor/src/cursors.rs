//! Solo se conserva una selección por vista. La aplicación asigna su identidad.
use crate::{Document, Edit, Error, Position, Selection};

#[derive(Clone, Copy)]
pub(super) struct Cursor {
    pub selection: Selection,
    pub preferred_column: Option<usize>,
}

impl Default for Cursor {
    fn default() -> Self {
        Self {
            selection: Selection {
                anchor: Position(0),
                head: Position(0),
            },
            preferred_column: None,
        }
    }
}

struct Parked {
    view: usize,
    cursor: Cursor,
    bytes: (usize, usize),
}

#[derive(Default)]
pub(super) struct Cursors {
    view: Option<usize>,
    pub active: Cursor,
    parked: Vec<Parked>,
}

impl Cursors {
    pub fn selection_for(&self, view: usize) -> Option<Selection> {
        if self.view == Some(view) {
            return Some(self.active.selection);
        }
        self.parked
            .iter()
            .find(|slot| slot.view == view)
            .map(|slot| slot.cursor.selection)
    }

    pub fn activate(&mut self, view: usize) {
        let Some(previous) = self.view.replace(view) else {
            return;
        };
        if previous == view {
            return;
        }
        let old = Parked {
            view: previous,
            cursor: self.active,
            bytes: (0, 0),
        };
        if let Some(slot) = self.parked.iter_mut().find(|v| v.view == view) {
            self.active = std::mem::replace(slot, old).cursor;
        } else {
            // La vista nueva hereda la selección y la columna de la activa.
            self.parked.push(old);
        }
    }

    pub fn detach(&mut self, view: usize) {
        if self.view == Some(view) {
            if let Some(other) = self.parked.first() {
                self.activate(other.view);
            } else {
                self.view = None;
            }
        }
        self.parked.retain(|v| v.view != view);
    }

    // Capturar los dos límites en el texto anterior. Los grafemas pueden
    // fusionarse o separarse al insertar o deshacer.
    pub fn capture(&mut self, doc: &Document) -> Result<(), Error> {
        for slot in &mut self.parked {
            let Selection { anchor, head } = slot.cursor.selection;
            slot.bytes = (doc.byte_offset(anchor)?, doc.byte_offset(head)?);
        }
        Ok(())
    }

    pub fn translate(&mut self, doc: &Document, edit: &Edit) -> Result<(), Error> {
        for slot in &mut self.parked {
            let translate = |byte, original| {
                doc.position_after(edit.translate(byte))
                    .ok_or(Error::InvalidPosition(original))
            };
            let Selection { anchor, head } = slot.cursor.selection;
            slot.cursor.selection = Selection {
                anchor: translate(slot.bytes.0, anchor)?,
                head: translate(slot.bytes.1, head)?,
            };
            slot.cursor.preferred_column = None;
        }
        Ok(())
    }
}
