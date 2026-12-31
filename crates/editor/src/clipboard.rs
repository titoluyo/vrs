//! Semántica de línea y de selección independiente del portapapeles del sistema.
use crate::{Command, Editor, Error};

/// Solo las inserciones procedentes de Pegar adoptan el salto del documento.
fn normalize(text: String, eol: &str) -> String {
    if !text.contains(['\r', '\n']) || (eol == "\n" && !text.contains('\r')) {
        return text;
    }
    let mut result = String::with_capacity(text.len());
    let mut rest = text.as_str();
    while let Some((before, tail)) = rest.split_once(['\r', '\n']) {
        result.push_str(before);
        result.push_str(eol);
        let cr = rest
            .get(before.len()..)
            .is_some_and(|s| s.starts_with('\r'));
        rest = if cr {
            tail.strip_prefix('\n').unwrap_or(tail)
        } else {
            tail
        };
    }
    result.push_str(rest);
    result
}

impl Editor {
    /// Una copia sin selección incluye un salto incluso en la última fila.
    pub fn copy_text(&self) -> Result<String, Error> {
        let selection = self.selection();
        if selection.anchor != selection.head {
            return Ok(self.selected()?.to_owned());
        }
        let row = self.doc.utf16_position(selection.head)?.line;
        let line = self
            .line(row)
            .ok_or(Error::InvalidPosition(selection.head))?;
        let mut output = String::with_capacity(line.text.len() + self.eol.len());
        output.push_str(line.text);
        output.push_str(self.eol);
        Ok(output)
    }

    pub(super) fn paste(&mut self, text: String, line: bool) -> Result<(), Error> {
        if text.is_empty() {
            return Ok(());
        }
        let text = normalize(text, self.eol);
        let sel = self.selection();
        if line
            && sel.head == sel.anchor
            && text
                .strip_suffix(self.eol)
                .is_some_and(|body| !body.contains(['\r', '\n']))
        {
            let row = self.doc.utf16_position(sel.head)?.line;
            let (_, start) = self
                .doc
                .line_start(row)
                .ok_or(Error::InvalidPosition(sel.head))?;
            return self.edit_ranges(row, [(start..start, text.as_str())]);
        }
        self.execute(Command::Insert(text))
    }

    pub(super) fn cut(&mut self) -> Result<(), Error> {
        let sel = self.selection();
        if sel.head != sel.anchor {
            return self.execute(Command::Delete { backward: false });
        }
        let row = self.doc.utf16_position(sel.head)?.line;
        let (pos, start) = self
            .doc
            .line_start(row)
            .ok_or(Error::InvalidPosition(sel.head))?;
        if let Some((_, next)) = self.doc.line_start(row + 1) {
            return self.edit_ranges(row, [(start..next, "")]);
        }
        // Última fila sin terminador. Retirar el grafema de salto anterior,
        // que puede ocupar dos bytes en un archivo CRLF.
        let previous = crate::Position(pos.0.saturating_sub(1));
        let from = self.doc.byte_offset(previous)?;
        self.edit_ranges(row.saturating_sub(1), [(from..self.doc.text().len(), "")])
    }
}
