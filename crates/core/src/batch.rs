//! Sustituciones disjuntas. El historial retiene solo los fragmentos modificados.
//! Las coordenadas de destino permiten recorrer el mismo lote en sentido inverso.
use super::{Document, Edit, Error, Index, Position, Selection, history::Change};
use std::{
    cmp::Ordering,
    ops::Range,
    sync::{Arc, Mutex},
};

#[derive(Debug)]
struct Part {
    before: usize,
    after: usize,
    removed: Box<str>,
    inserted: Box<str>,
}

impl Part {
    fn spans(&self, undo: bool) -> (Range<usize>, usize, &str) {
        if undo {
            (
                self.after..self.after + self.inserted.len(),
                self.before,
                &self.removed,
            )
        } else {
            (
                self.before..self.before + self.removed.len(),
                self.after,
                &self.inserted,
            )
        }
    }
}

#[derive(Debug)]
pub(super) struct Batch {
    parts: Box<[Part]>,
    anchor: usize,
    head: usize,
    caret_after: Option<usize>,
}

#[derive(Clone, Debug)]
pub(super) struct Applied {
    batch: Arc<Batch>,
    undo: bool,
}

impl Applied {
    pub fn translate(&self, byte: usize) -> usize {
        self.batch.translate(byte, self.undo, false)
    }

    pub fn selection(&self, doc: &Document) -> Option<Selection> {
        if !self.undo
            && let Some(caret) = self.batch.caret_after
        {
            let head = doc.position_after(caret)?;
            return Some(Selection { anchor: head, head });
        }
        let (anchor, head) = (self.batch.anchor, self.batch.head);
        let point = |byte, opposite| {
            // Una selección que empieza justo en una inserción incluye el nuevo prefijo.
            let mapped = if self.undo {
                byte
            } else {
                self.batch.translate(byte, false, byte < opposite)
            };
            doc.position_after(mapped)
        };
        Some(Selection {
            anchor: point(anchor, head)?,
            head: point(head, anchor)?,
        })
    }
}

impl Batch {
    pub fn cost(&self) -> usize {
        size_of::<Self>()
            + 2 * size_of::<usize>()
            + size_of_val(&*self.parts)
            + self
                .parts
                .iter()
                .map(|part| part.removed.len() + part.inserted.len())
                .sum::<usize>()
    }

    pub fn single(&self) -> Option<(usize, &str, &str)> {
        let [part] = &*self.parts else { return None };
        Some((part.before, &part.removed, &part.inserted))
    }

    fn translate(&self, byte: usize, undo: bool, left: bool) -> usize {
        let n = self.parts.partition_point(|part| {
            let start = part.spans(undo).0.start;
            start < byte || (!left && start == byte)
        });
        let Some(i) = n.checked_sub(1) else {
            return byte;
        };
        let (src, dst, value) = self.parts[i].spans(undo);
        dst + value.len() + byte.saturating_sub(src.end)
    }

    pub fn apply(
        self: &Arc<Self>,
        text: &mut String,
        index: &mut Mutex<Index>,
        undo: bool,
    ) -> Option<Edit> {
        let start = self.parts.first()?.before;
        let (last, dst, value) = self.parts.last()?.spans(undo);
        let end = dst + value.len();
        let mut output = String::with_capacity(end - start);
        let mut cursor = start;
        for part in &self.parts {
            let (range, _, value) = part.spans(undo);
            output.push_str(text.get(cursor..range.start)?);
            output.push_str(value);
            cursor = range.end;
        }
        Document::edit(text, index, start..last.end, &output);
        Some(Edit {
            start,
            old_end: last.end,
            end,
            direction: Ordering::Equal,
            batch: Some(Applied {
                batch: Arc::clone(self),
                undo,
            }),
        })
    }
}

impl Document {
    /// Aplica en una sola revisión rangos UTF-8 ordenados y disjuntos del texto
    /// original. Valida todos los límites antes de cambiar el texto o el historial.
    pub fn replace_many<'a>(
        &mut self,
        selection: Selection,
        replacements: impl IntoIterator<Item = (Range<usize>, &'a str)>,
    ) -> Result<Option<Edit>, Error> {
        self.replace_batch(selection, replacements, None)
    }

    /// Inserta sin reemplazar la selección. El cursor de la vista activa queda
    /// a `offset` bytes dentro del texto nuevo. Deshacer restaura la selección
    /// orientada y rehacer recupera el mismo cursor.
    pub fn insert_with_caret(
        &mut self,
        selection: Selection,
        at: Position,
        text: &str,
        offset: usize,
    ) -> Result<Option<Edit>, Error> {
        if !text.is_char_boundary(offset) {
            return Err(Error::InvalidBatch);
        }
        let byte = self.byte_offset(at)?;
        self.replace_batch(selection, [(byte..byte, text)], Some(byte + offset))
    }

    fn replace_batch<'a>(
        &mut self,
        selection: Selection,
        replacements: impl IntoIterator<Item = (Range<usize>, &'a str)>,
        caret_after: Option<usize>,
    ) -> Result<Option<Edit>, Error> {
        let anchor = self.byte_offset(selection.anchor)?;
        let head = self.byte_offset(selection.head)?;
        let (mut source, mut destination) = (0, 0);
        let mut parts = Vec::new();
        for (range, value) in replacements {
            let removed = self.text.get(range.clone()).ok_or(Error::InvalidBatch)?;
            let gap = range.start.checked_sub(source).ok_or(Error::InvalidBatch)?;
            if removed != value {
                parts.push(Part {
                    before: range.start,
                    after: destination + gap,
                    removed: removed.into(),
                    inserted: value.into(),
                });
            }
            source = range.end;
            destination += gap + value.len();
        }
        if parts.is_empty() {
            return Ok(None);
        }
        let batch = Arc::new(Batch {
            parts: parts.into_boxed_slice(),
            anchor,
            head,
            caret_after,
        });
        let edit = batch
            .apply(&mut self.text, &mut self.index, false)
            .ok_or(Error::InvalidBatch)?;
        self.history.push(Change::Batch(batch));
        Ok(Some(edit))
    }
}
