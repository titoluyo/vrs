//! Edición de la sangría y continuación al insertar un salto de línea.
use crate::{Command, Editor, Error, Position, Selection};
use std::borrow::Cow;
use unicode_segmentation::UnicodeSegmentation;

// Un espacio con una marca combinante ya forma parte del texto.
fn leading(line: &str) -> impl Iterator<Item = &str> {
    line.graphemes(true)
        .take_while(|c| matches!(*c, " " | "\t"))
}

/// El último nivel puede terminar en un tabulador o en espacios.
fn previous_stop(line: &str, width: usize) -> std::ops::Range<usize> {
    let (mut start, mut end, mut column) = (0, 0, 0);
    for c in leading(line) {
        if column == 0 {
            start = end;
        }
        end += 1;
        column = if c == "\t" { 0 } else { (column + 1) % width };
    }
    start..end
}

impl Editor {
    /// Continuar la sangría hasta el inicio de la selección. Solo el texto
    /// nuevo se normaliza al modo del documento. El sufijo permanece intacto.
    pub(super) fn newline(&mut self, selection: Selection) -> Result<Position, Error> {
        let text = self.line_break(selection.anchor.min(selection.head))?;
        self.replace(selection, &text)
    }

    /// Al insertar encima se continúa la fila precedente. En la primera
    /// fila el salto queda detrás del cursor, sin copiar ninguna sangría.
    pub(super) fn insert_line(&mut self, above: bool) -> Result<(), Error> {
        let selection = self.selection();
        let row = self.doc.utf16_position(selection.head)?.line;
        let next_row = if above { row } else { row + 1 };
        let at = match self.doc.line_start(next_row) {
            Some((start, _)) => Position(start.0.saturating_sub(1)),
            None => self.last()?,
        };
        let mut text = self.line_break(at)?;
        // En un archivo mixto, un salto aislado podría fusionarse con
        // el contiguo y no crear ninguna fila. Conservar ambos originales.
        if matches!(text.as_ref(), "\r" | "\n") {
            let byte = self.doc.byte_offset(at)?;
            let (left, right) = self
                .doc
                .text()
                .split_at_checked(byte)
                .ok_or(Error::InvalidPosition(at))?;
            if (text == "\n" && left.ends_with('\r')) || (text == "\r" && right.starts_with('\n')) {
                text = Cow::Borrowed("\r\n");
            }
        }
        let offset = if next_row == 0 { 0 } else { text.len() };
        self.cursors.capture(&self.doc)?;
        let edit = self.doc.insert_with_caret(selection, at, &text, offset)?;
        self.apply_batch(next_row.saturating_sub(1), edit)
    }

    fn line_break(&self, point: Position) -> Result<Cow<'static, str>, Error> {
        let size = self.indentation.size;
        let metrics = self.doc.cursor_metrics_at(point, size)?;
        if metrics.utf16.character == 0 {
            return Ok(Cow::Borrowed(self.eol));
        }
        let (start, byte) = self
            .doc
            .line_start(metrics.utf16.line)
            .ok_or(Error::InvalidPosition(point))?;
        let rest = self
            .doc
            .text()
            .get(byte..)
            .ok_or(Error::InvalidPosition(point))?;
        let count = leading(rest).take(point.0 - start.0).count();
        if count == 0 {
            return Ok(Cow::Borrowed(self.eol));
        }
        let end = Position(start.0 + count);
        let column = if end == point {
            metrics.column
        } else {
            self.doc.cursor_metrics_at(end, size)?.column
        };
        let mut text = String::from(self.eol);
        self.indentation.append_prefix(&mut text, column);
        Ok(Cow::Owned(text))
    }

    /// Recortar únicamente espacios y tabuladores finales. Conservar las
    /// secuencias CRLF y no fusionar dos saltos separados por una fila vacía.
    pub(super) fn trim_trailing_whitespace(&mut self) -> Result<(), Error> {
        let mut changes = Vec::new();
        let mut offset = 0;
        let mut after_cr = false;
        for part in self.doc.text().split_inclusive(['\r', '\n']) {
            let line = part.trim_end_matches(['\r', '\n']);
            let keep = if line.ends_with([' ', '\t']) {
                line.len()
                    - line
                        .graphemes(true)
                        .rev()
                        .take_while(|g| matches!(*g, " " | "\t"))
                        .map(str::len)
                        .sum::<usize>()
            } else {
                line.len()
            };
            if keep < line.len() {
                let join = after_cr && keep == 0 && part.ends_with('\n');
                changes.push((
                    offset + keep..offset + line.len(),
                    if join { "\r" } else { "" },
                ));
            }
            after_cr = part.ends_with('\r');
            offset += part.len();
        }
        if changes.is_empty() {
            return Ok(());
        }
        self.edit_ranges(0, changes)
    }

    /// Cambiar solo la sangría inicial del documento, en un único paso de historial.
    /// Una tabulación equivale al ancho completo, incluso tras espacios sueltos.
    pub(super) fn convert_indentation(&mut self, spaces: bool) -> Result<(), Error> {
        let unit = crate::Indentation {
            spaces: true,
            ..self.indentation
        }
        .next_stop(0);
        let (from, to) = if spaces { ("\t", unit) } else { (unit, "\t") };
        let mut changes = Vec::new();
        let mut offset = 0;
        for line in self.doc.text().split_inclusive(['\r', '\n']) {
            let length = leading(line).map(str::len).sum::<usize>();
            let prefix = line.get(..length).ok_or(Error::InvalidBatch)?;
            if prefix.contains(from) {
                changes.push((offset..offset + length, prefix.replace(from, to)));
            }
            offset += line.len();
        }
        if !changes.is_empty() {
            self.edit_ranges(
                0,
                changes
                    .iter()
                    .map(|(range, text)| (range.clone(), text.as_str())),
            )?;
        }
        self.indentation.spaces = spaces;
        Ok(())
    }

    pub(super) fn indent(&mut self, outdent: bool) -> Result<(), Error> {
        let selection = self.selection();
        let lo = selection.anchor.min(selection.head);
        let hi = selection.anchor.max(selection.head);
        let first = self.doc.utf16_position(lo)?.line;
        let last = self.doc.utf16_position(hi)?;
        let (start, byte) = self
            .doc
            .line_start(first)
            .ok_or(Error::InvalidPosition(lo))?;
        if !outdent && first == last.line {
            let whole_line = lo != hi
                && lo == start
                && self
                    .doc
                    .text()
                    .get(self.doc.byte_offset(hi)?..)
                    .is_some_and(|tail| tail.is_empty() || tail.starts_with(['\r', '\n']));
            if !whole_line {
                let column = self
                    .doc
                    .cursor_metrics_at(lo, self.indentation.size)?
                    .column;
                return self.execute(Command::Insert(self.indentation.next_stop(column).into()));
            }
        }
        let end = last.line + usize::from(first == last.line || last.character != 0);
        let mut replacements = Vec::new();
        let text = self
            .doc
            .text()
            .get(byte..)
            .ok_or(Error::InvalidPosition(lo))?;
        let breaks = text.match_indices(['\r', '\n']).filter_map(|(i, eol)| {
            let after = i + eol.len();
            let rest = text.get(after..)?;
            (eol != "\r" || !rest.starts_with('\n')).then_some((byte + after, rest))
        });
        for (offset, rest) in std::iter::once((byte, text))
            .chain(breaks)
            .take(end - first)
        {
            if outdent {
                let range = previous_stop(rest, self.indentation.size.width());
                if !range.is_empty() {
                    replacements.push((offset + range.start..offset + range.end, ""));
                }
            } else if !rest.is_empty() && !rest.starts_with(['\r', '\n']) {
                let leading = if self.indentation.spaces {
                    rest.bytes().take_while(|&c| c == b' ').count()
                } else {
                    0
                };
                replacements.push((offset..offset, self.indentation.next_stop(leading)));
            }
        }
        if replacements.is_empty() {
            return Ok(());
        }
        self.edit_ranges(first, replacements)
    }
}
