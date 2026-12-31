#![forbid(unsafe_code)]
//! Edición UTF-8 independiente de la interfaz.
mod batch;
mod columns;
mod history;
pub use columns::{TAB_SIZE, TabSize};
mod index;
pub use index::units_in as utf16_units;
mod storage;
pub use history::DEFAULT_HISTORY_LIMIT;
use history::History;
use index::Index;
use std::{
    cmp::Ordering,
    io,
    ops::Range,
    sync::{Mutex, PoisonError},
};

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("posición fuera del documento: {0:?}")]
    InvalidPosition(Position),
    #[error("los cambios deben estar ordenados y respetar los límites UTF-8")]
    InvalidBatch,
    #[error("el destino debe ser un archivo regular con permiso de escritura")]
    InvalidTarget,
    #[error(
        "El archivo cambió fuera de esta ventana. Usa «Guardar como» en otra ruta para conservar tu versión."
    )]
    ExternalChange,
    #[error("Otro proceso está usando el archivo. Vuelve a intentar guardar o elige otra ruta.")]
    SaveBusy,
    #[error(transparent)]
    Io(#[from] io::Error),
}

/// Índice global de grafema extendido desde cero. CRLF ocupa una posición.
#[derive(Debug, Copy, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub struct Position(pub usize);
/// Extremos reversibles. El superior queda excluido.
#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub struct Selection {
    pub anchor: Position,
    pub head: Position,
}
/// Coordenadas de protocolo desde cero, con columna en unidades UTF-16.
#[derive(Debug, Copy, Clone, PartialEq, Eq, Default)]
pub struct Utf16Position {
    pub line: usize,
    pub character: usize,
}

/// Coordenadas del mismo límite de grafema sin volver a recorrer su prefijo.
#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub struct CursorMetrics {
    pub utf16: Utf16Position,
    /// Escalares Unicode desde el inicio, incluidos CR y LF.
    pub scalars: usize,
    /// Columna desde cero en escalares con tabulaciones expandidas.
    pub column: usize,
}

/// Intervalo UTF-8 reemplazado. Permite trasladar anclas de otras vistas,
/// incluso cuando una edición une grafemas o deshace esa unión.
#[derive(Clone, Debug)]
pub struct Edit {
    batch: Option<batch::Applied>,
    start: usize,
    old_end: usize,
    pub end: usize,
    direction: Ordering,
}

impl Edit {
    /// Selección tras aplicar o revertir un lote, o deshacer un reemplazo explícito.
    pub fn restored_selection(&self, doc: &Document) -> Option<Selection> {
        if let Some(batch) = &self.batch {
            return batch.selection(doc);
        }
        if self.direction == Ordering::Equal {
            return None;
        }
        let start = doc.position_after(self.start)?;
        let end = doc.position_after(self.end)?;
        Some(if self.direction == Ordering::Less {
            Selection {
                anchor: start,
                head: end,
            }
        } else {
            Selection {
                anchor: end,
                head: start,
            }
        })
    }

    pub fn translate(&self, byte: usize) -> usize {
        if let Some(batch) = &self.batch {
            return batch.translate(byte);
        }
        if byte < self.start {
            byte
        } else {
            self.end.saturating_add(byte.saturating_sub(self.old_end))
        }
    }
}

/// Última modificación conservada, orientada en el sentido de la operación.
#[derive(Debug, PartialEq, Eq)]
pub struct TextChange<'a> {
    pub start_utf16: usize,
    pub removed: &'a str,
    pub inserted: &'a str,
}

#[derive(Default)]
pub struct Document {
    text: String,
    // Solo protegemos la caché, que también crece durante consultas compartidas.
    index: Mutex<Index>,
    history: History,
    saved: Option<storage::SavedFile>,
}

impl Document {
    pub fn new(text: String) -> Self {
        Self {
            text,
            ..Self::default()
        }
    }
    pub fn text(&self) -> &str {
        &self.text
    }
    pub fn is_modified(&self) -> bool {
        self.history.is_modified()
    }
    /// Cero desactiva el historial. Una operación mayor que el límite lo vacía.
    pub fn set_history_limit(&mut self, bytes: usize) {
        self.history.set_limit(bytes);
    }
    /// Fragmentos y nodos de deshacer y rehacer, sin gastos del asignador.
    pub fn history_bytes(&self) -> usize {
        self.history.used()
    }
    fn index(&self) -> std::sync::MutexGuard<'_, Index> {
        // Las consultas solo agregan bloques completos.
        self.index.lock().unwrap_or_else(PoisonError::into_inner)
    }
    /// Devuelve los bytes indexados tras añadir hasta N bloques. Cero consulta el progreso.
    pub fn advance_index(&self, blocks: usize) -> usize {
        self.index().advance(&self.text, blocks)
    }
    /// Líneas descubiertas hasta ahora, incluida la última línea parcial.
    pub fn indexed_lines(&self) -> usize {
        self.index().known_lines()
    }

    /// Inicio de una línea desde cero en grafemas y bytes. Amplía el índice si hace falta.
    pub fn line_start(&self, row: usize) -> Option<(Position, usize)> {
        self.index().line_start(&self.text, row)
    }

    /// Primer límite de grafema en el byte indicado o después de él.
    pub fn position_after(&self, byte: usize) -> Option<Position> {
        self.index().position_after(&self.text, byte)
    }

    pub fn byte_offset(&self, position: Position) -> Result<usize, Error> {
        Ok(self.index().locate(&self.text, position)?.bytes)
    }
    pub fn cursor_metrics(&self, position: Position) -> Result<CursorMetrics, Error> {
        self.cursor_metrics_at(position, TabSize::default())
    }

    pub fn cursor_metrics_at(
        &self,
        position: Position,
        size: TabSize,
    ) -> Result<CursorMetrics, Error> {
        let prefix = self.index().locate(&self.text, position)?;
        Ok(CursorMetrics {
            utf16: prefix.end,
            scalars: prefix.scalars,
            column: prefix.columns.column(size),
        })
    }

    pub fn utf16_position(&self, position: Position) -> Result<Utf16Position, Error> {
        Ok(self.index().locate(&self.text, position)?.end)
    }

    /// Desplazamiento absoluto en unidades UTF-16, incluidos ambos caracteres de CRLF.
    pub fn utf16_offset(&self, position: Position) -> Result<usize, Error> {
        Ok(self.index().locate(&self.text, position)?.units)
    }

    /// Longitud UTF-16. No amplía el prefijo indexado.
    pub fn utf16_len(&self) -> usize {
        self.index().utf16_len(&self.text)
    }

    /// Traduce para lectura un límite entre escalares, incluso dentro de un
    /// grafema. Rechaza posiciones entre sustitutos y fuera del texto.
    pub fn byte_at_utf16(&self, units: usize) -> Option<usize> {
        self.index().byte_at_utf16(&self.text, units)
    }

    /// Fragmento de lectura con extremos absolutos en UTF-16, sin ampliar el índice.
    pub fn utf16_range(&self, range: Range<usize>) -> Option<&str> {
        let bytes = self.index().utf16_range(&self.text, range)?;
        self.text.get(bytes)
    }

    fn edit(text: &mut String, index: &mut Mutex<Index>, range: Range<usize>, replacement: &str) {
        text.replace_range(range.clone(), replacement);
        index
            .get_mut()
            .unwrap_or_else(PoisonError::into_inner)
            .repair(text, range, replacement.len());
    }
    pub fn insert(&mut self, at: Position, text: &str) -> Result<(), Error> {
        self.replace(
            Selection {
                anchor: at,
                head: at,
            },
            text,
        )
    }
    pub fn delete(&mut self, selection: Selection) -> Result<(), Error> {
        self.replace(selection, "")
    }
    pub fn replace(&mut self, selection: Selection, text: &str) -> Result<(), Error> {
        self.replace_edit(selection, text).map(|_| ())
    }
    pub fn replace_edit(
        &mut self,
        selection: Selection,
        text: &str,
    ) -> Result<Option<Edit>, Error> {
        self.replace_range(selection, text, Ordering::Equal)
    }

    /// Conserva la orientación al reemplazar una selección del usuario.
    pub fn replace_selected(
        &mut self,
        selection: Selection,
        text: &str,
    ) -> Result<Option<Edit>, Error> {
        self.replace_range(selection, text, selection.anchor.cmp(&selection.head))
    }

    fn replace_range(
        &mut self,
        selection: Selection,
        text: &str,
        direction: Ordering,
    ) -> Result<Option<Edit>, Error> {
        let Selection { anchor, head } = selection;
        let byte = self.byte_offset(anchor.min(head))?;
        let end = if anchor == head {
            byte
        } else {
            self.byte_offset(anchor.max(head))?
        };
        let removed = self
            .text
            .get(byte..end)
            .ok_or(Error::InvalidPosition(head))?;
        if removed != text {
            self.history.record(byte, removed, text, direction);
            Self::edit(&mut self.text, &mut self.index, byte..end, text);
            return Ok(Some(Edit {
                batch: None,
                direction: Ordering::Equal,
                start: byte,
                old_end: end,
                end: byte + text.len(),
            }));
        }
        Ok(None)
    }
    /// Préstamo del historial sin completar el índice. Si la edición no
    /// se retuvo, ya fue expulsada o incluye varios rangos, el consumidor
    /// debe consultar de nuevo el documento.
    pub fn last_change(&self) -> Option<TextChange<'_>> {
        let (byte, removed, inserted) = self.history.last()?;
        Some(TextChange {
            start_utf16: self.index().units_before(&self.text, byte)?,
            removed,
            inserted,
        })
    }

    /// Fila que basta con volver a leer si se conserva la revisión anterior.
    /// Si cambia un separador, falta historial o el índice aún no llega al
    /// cambio, el consumidor debe volver a consultar su ventana.
    pub fn last_changed_line(&self) -> Option<usize> {
        let (byte, removed, inserted) = self.history.last()?;
        if removed.contains(['\r', '\n']) || inserted.contains(['\r', '\n']) {
            return None;
        }
        // Quitar el texto entre CR y LF puede fusionar dos saltos en uno.
        // Deshacer la operación vuelve a separarlos.
        if self.text.get(..byte)?.ends_with('\r')
            && self.text.get(byte + inserted.len()..)?.starts_with('\n')
        {
            return None;
        }
        self.index().indexed_line_at(&self.text, byte)
    }

    pub fn undo(&mut self) -> bool {
        self.undo_edit().is_some()
    }

    /// Devuelve el cursor tras el fragmento restaurado.
    pub fn undo_with_caret(&mut self) -> Option<Position> {
        let end = self.undo_edit()?;
        self.position_after(end.end)
    }
    pub fn undo_edit(&mut self) -> Option<Edit> {
        let change = match self.history.undo()? {
            history::Change::Single(change) => change,
            history::Change::Batch(batch) => {
                return batch.apply(&mut self.text, &mut self.index, true);
            }
        };
        let end = change.byte + change.removed.len();
        Self::edit(
            &mut self.text,
            &mut self.index,
            change.byte..change.byte + change.inserted.len(),
            &change.removed,
        );
        Some(Edit {
            batch: None,
            direction: change.direction,
            start: change.byte,
            old_end: change.byte + change.inserted.len(),
            end,
        })
    }
    pub fn redo(&mut self) -> bool {
        self.redo_edit().is_some()
    }

    /// Devuelve el cursor tras el fragmento restaurado.
    pub fn redo_with_caret(&mut self) -> Option<Position> {
        let end = self.redo_edit()?;
        self.position_after(end.end)
    }
    pub fn redo_edit(&mut self) -> Option<Edit> {
        let change = match self.history.redo()? {
            history::Change::Single(change) => change,
            history::Change::Batch(batch) => {
                return batch.apply(&mut self.text, &mut self.index, false);
            }
        };
        let end = change.byte + change.inserted.len();
        Self::edit(
            &mut self.text,
            &mut self.index,
            change.byte..change.byte + change.removed.len(),
            &change.inserted,
        );
        Some(Edit {
            batch: None,
            direction: Ordering::Equal,
            start: change.byte,
            old_end: change.byte + change.removed.len(),
            end,
        })
    }
}
