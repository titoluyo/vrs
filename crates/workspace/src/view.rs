use std::{ops::Range, path::Path};
use vrs_editor::{Editor, Line, Selection, syntax::State};

/// Préstamo para presentar una vista sin poder cambiar el foco ni editar el texto.
pub struct View<'a> {
    pub(super) editor: &'a mut Editor,
    pub(super) selection: Selection,
}

impl View<'_> {
    pub fn path(&self) -> Option<&Path> {
        self.editor.path()
    }
    pub fn row(&self) -> Result<usize, vrs_editor::Error> {
        Ok(self
            .editor
            .document()
            .utf16_position(self.selection.head)?
            .line)
    }
    pub fn indexed_lines(&self) -> usize {
        self.editor.document().indexed_lines()
    }
    pub fn visible_text(&self, rows: Range<usize>) -> impl Iterator<Item = (usize, &str)> {
        self.editor.visible_text(rows)
    }
    pub fn visible_lines(&self, rows: Range<usize>) -> impl Iterator<Item = (usize, Line<'_>)> {
        self.editor.visible_lines(rows)
    }
    pub fn syntax(&self, row: usize) -> Option<State> {
        self.editor.syntax(row)
    }
    pub fn selection(&self) -> Selection {
        self.selection
    }
    pub fn prepare_syntax(&mut self, row: usize) -> bool {
        self.editor.prepare_syntax(row)
    }
}
