//! «Ir a la línea» puede consultar el prefijo indexado sin mover la selección.
use crate::Editor;
use unicode_segmentation::UnicodeSegmentation;

#[derive(Debug, PartialEq, Eq)]
pub enum LineJump {
    Prompt,
    Pending,
    /// Fila y columna UTF-16 desde cero. Sin columna explícita se usa el inicio.
    Ready {
        row: usize,
        column: Option<usize>,
    },
}

fn number(input: &str) -> Option<isize> {
    let text = input.trim_start();
    let digits = text.strip_prefix(['+', '-']).unwrap_or(text);
    let mut value = None;
    for c in digits.chars().map_while(|c| c.to_digit(10)) {
        value = Some(
            value
                .unwrap_or(0_isize)
                .saturating_mul(10)
                .saturating_add(c as isize),
        );
    }
    value.map(|n| if text.starts_with('-') { -n } else { n })
}

fn column(text: &str, requested: isize) -> usize {
    let target = if requested < 0 {
        text.encode_utf16()
            .count()
            .saturating_sub(requested.unsigned_abs())
    } else {
        (requested as usize).saturating_sub(1)
    };
    // Si se indica el interior de un grafema, ir al inicio de ese grafema.
    let mut units = 0;
    for grapheme in text.graphemes(true) {
        let next = units + grapheme.encode_utf16().count();
        if next > target {
            break;
        }
        units = next;
    }
    units
}

impl Editor {
    /// La construcción progresiva del índice sigue a cargo de quien presenta el documento.
    pub fn line_jump(&self, input: &str) -> LineJump {
        let text = input.strip_prefix(':').unwrap_or(input);
        let (line, col) = text
            .split_once([':', ','])
            .map_or((text, None), |(line, col)| (line, number(col)));
        let Some(line) = number(line) else {
            return LineJump::Prompt;
        };
        self.resolve_jump(line, col)
    }

    /// Ctrl+P usa coordenadas absolutas desde uno. Si la línea no existe,
    /// el destino es el final del documento, incluso sin columna explícita.
    pub fn file_jump(&self, line: usize, column: Option<usize>) -> LineJump {
        let clamp = |n| isize::try_from(n).unwrap_or(isize::MAX);
        let col = if line > self.doc.indexed_lines() {
            Some(isize::MAX)
        } else {
            column.map(clamp)
        };
        self.resolve_jump(clamp(line), col)
    }

    fn resolve_jump(&self, line: isize, col: Option<isize>) -> LineJump {
        let lines = self.doc.indexed_lines();
        let complete = self.doc.advance_index(0) == self.doc.text().len();
        if !complete && (line < 0 || line.unsigned_abs() > lines) {
            return LineJump::Pending;
        }
        let row = if line < 0 {
            lines.saturating_sub(line.unsigned_abs())
        } else {
            (line as usize).saturating_sub(1).min(lines - 1)
        };
        if col.is_some() && !complete && row == lines - 1 {
            return LineJump::Pending;
        }
        let column = col.and_then(|n| self.line(row).map(|line| column(line.text, n)));
        LineJump::Ready { row, column }
    }
}

#[cfg(test)]
mod tests {
    use super::LineJump::*;
    use crate::{Document, Editor};

    #[test]
    fn preview_never_finishes_the_index_or_moves_the_cursor() {
        let editor = Editor::new(Document::new("123456789\r\n".repeat(100_000)));
        let doc = editor.document();
        let original = (editor.selection(), editor.dirty(), editor.revision());
        let indexed = doc.advance_index(1);
        assert!(indexed < doc.text().len());
        assert_eq!(
            editor.line_jump(":2:3"),
            Ready {
                row: 1,
                column: Some(2)
            }
        );
        assert_eq!(editor.line_jump(":-1"), Pending);
        assert_eq!(editor.line_jump(":99999"), Pending);
        assert_eq!(doc.advance_index(0), indexed);
        doc.advance_index(usize::MAX);
        assert_eq!(
            editor.line_jump(":-1"),
            Ready {
                row: 100_000,
                column: None
            }
        );
        assert_eq!(
            (editor.selection(), editor.dirty(), editor.revision()),
            original
        );
    }

    #[test]
    fn columns_clamp_to_grapheme_boundaries_in_utf16() {
        let editor = Editor::new(Document::new("🌍éx\r\n123456789\n".into()));
        editor.document().advance_index(1);
        for (text, row, column) in [
            (":0", 0, None),
            ("1:2", 0, Some(0)),
            (":1:3", 0, Some(2)),
            ("1,4", 0, Some(2)),
            ("1:999", 0, Some(5)),
            ("-2:-3", 1, Some(6)),
            ("2:-1", 1, Some(8)),
            ("2:0", 1, Some(0)),
            ("2:", 1, None),
            ("2:a", 1, None),
            (" 2.4", 1, None),
            ("99999999999999999999999", 2, None),
            ("-99999:1", 0, Some(0)),
        ] {
            assert_eq!(editor.line_jump(text), Ready { row, column }, "{text}");
        }
        for text in [":", "a", ":--1", ":-"] {
            assert_eq!(editor.line_jump(text), Prompt);
        }
    }
}
