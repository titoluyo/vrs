//! Movimiento y consulta de líneas sin materializar el documento completo.
use crate::{Editor, Error, Position, Selection, words::Gesture};
use std::ops::Range;
use unicode_segmentation::UnicodeSegmentation;

#[derive(Debug, PartialEq)]
pub enum Target {
    Left,
    Right,
    WordLeft,
    WordRight,
    Home,
    End,
    First,
    Last,
    Rows(isize),
    At(Position),
}

pub struct Line<'a> {
    pub start: Position,
    pub text: &'a str,
}

impl Line<'_> {
    /// Rechaza columnas UTF-16 que dividen un grafema o exceden la línea.
    pub fn at_utf16(&self, mut units: usize) -> Option<Position> {
        let mut at = self.start;
        for grapheme in self.text.graphemes(true) {
            if units == 0 {
                break;
            }
            units = units.checked_sub(grapheme.encode_utf16().count())?;
            at.0 += 1;
        }
        (units == 0).then_some(at)
    }

    pub fn at(&self, column: usize) -> Position {
        Position(self.start.0 + self.text.graphemes(true).take(column).count())
    }
}

/// CR y LF son ASCII y nunca forman parte de otro carácter UTF-8.
pub(super) fn first_break(text: &str) -> Option<(&str, &str)> {
    let at = memchr::memchr2(b'\r', b'\n', text.as_bytes())?;
    text.split_at_checked(at)
}

fn split_line(rest: &str) -> (&str, Option<&str>) {
    let Some((text, tail)) = first_break(rest) else {
        return (rest, None);
    };
    let suffix = tail
        .strip_prefix("\r\n")
        .or_else(|| tail.strip_prefix(['\r', '\n']));
    (text, suffix)
}

impl Editor {
    /// Una búsqueda para toda la ventana. Un sufijo vacío tras un salto
    /// representa la última fila, incluso si el documento termina en CRLF.
    fn window(
        &self,
        rows: Range<usize>,
    ) -> Option<(Position, impl Iterator<Item = (usize, &str)>)> {
        if rows.is_empty() {
            return None;
        }
        let (start, byte) = self.doc.line_start(rows.start)?;
        let mut next = self.doc.text().get(byte..);
        let lines = rows.map_while(move |row| {
            let (text, suffix) = split_line(next?);
            next = suffix;
            Some((row, text))
        });
        Some((start, lines))
    }

    /// Texto prestado para pintar o analizar sin calcular posiciones de cursor.
    pub fn visible_text(&self, rows: Range<usize>) -> impl Iterator<Item = (usize, &str)> {
        self.window(rows).into_iter().flat_map(|(_, lines)| lines)
    }

    /// Posiciones en grafemas para los clientes que también necesitan navegar.
    pub fn visible_lines(&self, rows: Range<usize>) -> impl Iterator<Item = (usize, Line<'_>)> {
        self.window(rows)
            .into_iter()
            .flat_map(|(mut start, lines)| {
                lines.map(move |(row, text)| {
                    let line = Line { start, text };
                    start.0 += text.graphemes(true).count() + 1;
                    (row, line)
                })
            })
    }

    pub fn line(&self, row: usize) -> Option<Line<'_>> {
        let (start, byte) = self.doc.line_start(row)?;
        let (text, _) = split_line(self.doc.text().get(byte..)?);
        Some(Line { start, text })
    }

    /// Incluye el salto real de cada fila, sin inventarlo al final del documento.
    pub fn line_selection(&self, anchor: usize, head: usize) -> Option<Selection> {
        let (start, _) = self.doc.line_start(anchor.min(head))?;
        let last = anchor.max(head);
        let line = self.line(last)?;
        let end = match self.doc.line_start(last.checked_add(1)?) {
            Some((position, _)) => position,
            None => line.at(usize::MAX),
        };
        Some(if anchor <= head {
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

    /// Desde un cursor dentro del texto, extender hasta el borde lejano
    /// de la fila pulsada. Volver a su propia fila cancela la extensión.
    pub fn selection_to_line(&self, anchor: Position, row: usize) -> Option<Selection> {
        let origin = self.doc.utf16_position(anchor).ok()?.line;
        let head = if origin == row {
            anchor
        } else {
            self.line_selection(origin, row)?.head
        };
        Some(Selection { anchor, head })
    }

    pub fn cursor(&self) -> Result<(usize, usize), Error> {
        let head = self.selection().head;
        let row = self.doc.utf16_position(head)?.line;
        let (start, _) = self
            .doc
            .line_start(row)
            .ok_or(Error::InvalidPosition(head))?;
        Ok((row, head.0 - start.0))
    }

    pub(super) fn last(&self) -> Result<Position, Error> {
        self.doc
            .position_after(self.doc.text().len())
            .ok_or(Error::InvalidPosition(self.selection().head))
    }

    pub(super) fn destination(&mut self, target: Target, extend: bool) -> Result<Position, Error> {
        let Selection { head, anchor } = self.selection();
        let to = match target {
            Target::At(p) => {
                self.doc.byte_offset(p)?;
                p
            }
            Target::First => Position(0),
            Target::Last => self.last()?,
            Target::Left if !extend && anchor != head => head.min(anchor),
            Target::Right if !extend && anchor != head => head.max(anchor),
            Target::Left => Position(head.0.saturating_sub(1)),
            Target::WordLeft => self.word_boundary(Gesture::MoveLeft)?,
            Target::WordRight => self.word_boundary(Gesture::MoveRight)?,
            Target::Right => {
                if self.doc.byte_offset(head)? == self.doc.text().len() {
                    head
                } else {
                    Position(head.0 + 1)
                }
            }
            Target::Home => {
                let row = self.doc.utf16_position(head)?.line;
                self.doc
                    .line_start(row)
                    .ok_or(Error::InvalidPosition(head))?
                    .0
            }
            Target::End => {
                let row = self.doc.utf16_position(head)?.line;
                // Cada separador, incluido CRLF, ocupa un solo grafema.
                // El índice ya conoce los recuentos de los bloques completos.
                match self.doc.line_start(row + 1) {
                    Some((next, _)) => Position(next.0 - 1),
                    None => self.last()?,
                }
            }
            Target::Rows(n) => {
                let (row, col) = self.cursor()?;
                let column = *self.cursors.active.preferred_column.get_or_insert(col);
                match self.line(row.saturating_add_signed(n)) {
                    Some(line) => line.at(column),
                    None => self.last()?,
                }
            }
        };
        Ok(to)
    }
}
