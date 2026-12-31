//! Los índices absolutos externos son unidades UTF-16. Solo se calculan
//! bajo demanda para los métodos de entrada y las tecnologías de asistencia.
use super::{Error, Session, ffi};
use vrs_editor::{Command, Document, Editor, Position, Selection, utf16_units};
use vrs_workspace::Error::Closed;

fn position(doc: &Document, units: usize) -> Result<Position, Error> {
    let at = doc.byte_at_utf16(units).ok_or(Error::Position)?;
    let pos = doc.position_after(at).ok_or(Error::Position)?;
    if doc.byte_offset(pos)? != at {
        return Err(Error::Position);
    }
    Ok(pos)
}

impl Session {
    fn editor_for(&self, token: usize) -> Result<&Editor, Error> {
        let view = self.view(token).ok_or(Closed)?;
        Ok(self.tabs.editor(view.document()).ok_or(Closed)?)
    }

    // Qt pide el detalle solo con accesibilidad activa. Los lectores
    // pueden volver a consultar por rangos al recibir el aviso general.
    pub(super) fn text_change(
        &self,
        token: usize,
        previous: u64,
    ) -> Result<ffi::TextChange, Error> {
        const MAX_BYTES: usize = 64 * 1024;
        let editor = self.editor_for(token)?;
        if previous.checked_add(1) == Some(editor.revision())
            && let Some(edit) = editor.document().last_change()
            && edit.removed.len() + edit.inserted.len() <= MAX_BYTES
        {
            return Ok(ffi::TextChange {
                start: edit.start_utf16,
                removed: edit.removed.to_owned(),
                inserted: edit.inserted.to_owned(),
            });
        }
        Ok(ffi::TextChange::default())
    }

    // El protocolo text-input-v3 limita el contexto a 4000 bytes UTF-8.
    // Incluir la selección siempre que quepa, con ambos extremos relativos
    // al mismo fragmento. No recorrer líneas completas ni copiar el documento.
    pub(super) fn input_context(&self, token: usize) -> Result<ffi::InputContext, Error> {
        const LIMIT: usize = 4000;
        let editor = self.editor_for(token)?;
        let sel = editor.selection_for(token).ok_or(Closed)?;
        let doc = editor.document();
        let text = doc.text();
        let head = doc.byte_offset(sel.head)?;
        let left = text.ceil_char_boundary(head.saturating_sub(LIMIT));
        let right = text.floor_char_boundary(head.saturating_add(LIMIT));
        let before = text.get(left..head).ok_or(Error::Position)?;
        let after = text.get(head..right).ok_or(Error::Position)?;
        let start = before.rfind(['\r', '\n']).map_or(left, |i| left + i + 1);
        let end = after.find(['\r', '\n']).map_or(right, |i| head + i);
        // La selección de varias filas se representa solo en la fila activa.
        let anchor = if sel.anchor == sel.head {
            head
        } else if doc.utf16_position(sel.anchor)?.line == doc.utf16_position(sel.head)?.line {
            doc.byte_offset(sel.anchor)?.clamp(start, end)
        } else {
            head
        };
        let padding = (LIMIT - head.abs_diff(anchor)) / 2;
        let from = head
            .min(anchor)
            .saturating_sub(padding)
            .min(end.saturating_sub(LIMIT))
            .max(start);
        let from = text.ceil_char_boundary(from);
        let to = text.floor_char_boundary(end.min(from.saturating_add(LIMIT)));
        let units = |byte| {
            text.get(from..byte)
                .map(|s| s.encode_utf16().count())
                .ok_or(Error::Position)
        };
        let cursor = units(head)?;
        Ok(ffi::InputContext {
            text: text.get(from..to).ok_or(Error::Position)?.to_owned(),
            cursor,
            anchor: if anchor == head {
                cursor
            } else {
                units(anchor)?
            },
        })
    }

    pub(super) fn offsets(&self, token: usize) -> Result<ffi::Offsets, Error> {
        let editor = self.editor_for(token)?;
        let sel = editor.selection_for(token).ok_or(Closed)?;
        let head = editor.document().utf16_offset(sel.head)?;
        let anchor = if sel.anchor == sel.head {
            head
        } else {
            editor.document().utf16_offset(sel.anchor)?
        };
        Ok(ffi::Offsets { anchor, head })
    }

    pub(super) fn length(&self, token: usize) -> Result<usize, Error> {
        Ok(self.editor_for(token)?.document().utf16_len())
    }

    pub(super) fn range(&self, token: usize, start: usize, end: usize) -> Result<String, Error> {
        let doc = self.editor_for(token)?.document();
        Ok(doc
            .utf16_range(start..end)
            .ok_or(Error::Position)?
            .to_owned())
    }

    // Qt incluye LF en la línea y admite consultas dentro de un grafema,
    // incluso en el segundo sustituto. Nunca entregar un carácter partido.
    pub(super) fn text_line(
        &self,
        token: usize,
        offset: usize,
        query: ffi::LineQuery,
    ) -> Result<ffi::TextLine, Error> {
        let doc = self.editor_for(token)?.document();
        let text = doc.text();
        let (byte, units) = if let Some(byte) = doc.byte_at_utf16(offset) {
            (byte, offset)
        } else {
            let previous = offset.checked_sub(1).ok_or(Error::Position)?;
            let byte = doc.byte_at_utf16(previous).ok_or(Error::Position)?;
            let scalar = text.get(byte..).and_then(|s| s.chars().next());
            if scalar.is_none_or(|c| c.len_utf16() != 2) {
                return Err(Error::Position);
            }
            (byte, previous)
        };
        let (left, right) = text.split_at_checked(byte).ok_or(Error::Position)?;
        // Distinguir una línea vacía tras el último LF de la falta de vecina.
        // Buscar solo en la dirección pedida, sin copiar la línea intermedia.
        let (prefix, suffix, pivot) = match query {
            ffi::LineQuery::Previous => {
                let mut parts = left.rsplitn(3, '\n');
                let skipped = parts.next().unwrap_or_default();
                let Some(previous) = parts.next() else {
                    return Ok(ffi::TextLine::default());
                };
                let pivot = units
                    .checked_sub(utf16_units(skipped) + 1)
                    .ok_or(Error::Position)?;
                (previous, "\n", pivot)
            }
            ffi::LineQuery::Current => (
                left.rsplit_once('\n').map_or(left, |(_, tail)| tail),
                right.split_inclusive('\n').next().unwrap_or_default(),
                units,
            ),
            ffi::LineQuery::Following => {
                let Some((skipped, rest)) = right.split_once('\n') else {
                    return Ok(ffi::TextLine::default());
                };
                let pivot = units + utf16_units(skipped) + 1;
                (
                    "",
                    rest.split_inclusive('\n').next().unwrap_or_default(),
                    pivot,
                )
            }
            _ => return Err(Error::Position),
        };
        let start = pivot
            .checked_sub(utf16_units(prefix))
            .ok_or(Error::Position)?;
        let mut line = String::with_capacity(prefix.len() + suffix.len());
        line.push_str(prefix);
        line.push_str(suffix);
        Ok(ffi::TextLine {
            found: true,
            start,
            text: line,
        })
    }

    pub(super) fn location(&self, token: usize, offset: usize) -> Result<ffi::Point, Error> {
        let doc = self.editor_for(token)?.document();
        let at = doc.utf16_position(position(doc, offset)?)?;
        Ok(ffi::Point {
            row: at.line,
            column: at.character,
        })
    }

    pub(super) fn offset(&self, token: usize, point: ffi::Point) -> Result<usize, Error> {
        let editor = self.editor_for(token)?;
        let at = editor
            .line(point.row)
            .and_then(|l| l.at_utf16(point.column))
            .ok_or(Error::Position)?;
        Ok(editor.document().utf16_offset(at)?)
    }

    fn selection_text(&self, token: usize) -> Result<&str, Error> {
        let editor = self.editor_for(token)?;
        let sel = editor.selection_for(token).ok_or(Closed)?;
        let doc = editor.document();
        let begin = doc.byte_offset(sel.anchor.min(sel.head))?;
        let end = doc.byte_offset(sel.anchor.max(sel.head))?;
        doc.text().get(begin..end).ok_or(Error::Position)
    }

    fn active_input(&self) -> Result<usize, Error> {
        self.ready()?;
        if self.navigation.cycling() || self.picker.mode_active() {
            return Err(vrs_app::Error::Stale.into());
        }
        Ok(self.tabs.active().token())
    }

    fn check_input(&self, token: usize) -> Result<(), Error> {
        if self.active_input()? != token {
            return Err(vrs_app::Error::Stale.into());
        }
        Ok(())
    }

    // El botón central también puede apuntar al grupo inactivo. Guardar la
    // identidad de ambas vistas sin mover el cursor ni copiar el documento.
    pub(super) fn clip_target(&self, token: usize) -> Result<ffi::ClipTarget, Error> {
        let active = self.active_input()?;
        let editor = self.editor_for(token)?;
        let Selection { anchor, head } = editor.selection_for(token).ok_or(Closed)?;
        Ok(ffi::ClipTarget {
            active,
            token,
            revision: editor.revision(),
            anchor: anchor.0,
            head: head.0,
        })
    }

    // Qt puede despachar otros eventos mientras transfiere el portapapeles.
    fn verify_clip(&self, target: &ffi::ClipTarget) -> Result<(), Error> {
        if self.clip_target(target.token)? != *target {
            return Err(vrs_app::Error::Stale.into());
        }
        Ok(())
    }

    pub(super) fn prepare_copy(&self, token: usize) -> Result<ffi::Clip, Error> {
        self.check_input(token)?;
        let target = self.clip_target(token)?;
        Ok(ffi::Clip {
            text: self.tabs.current().copy_text()?,
            line: target.anchor == target.head,
            target,
        })
    }

    pub(super) fn copied(&mut self, clip: &ffi::Clip, cut: bool) -> Result<(), Error> {
        self.check_input(clip.target.token)?;
        self.verify_clip(&clip.target)?;
        self.line_copy.copied(&clip.text, clip.line);
        if cut {
            self.tabs.execute(Command::Cut)?;
        }
        Ok(())
    }

    pub(super) fn paste(
        &mut self,
        target: &ffi::ClipTarget,
        text: &str,
        mode: ffi::ClipMode,
    ) -> Result<(), Error> {
        self.check_input(target.token)?;
        self.verify_clip(target)?;
        let marker = match mode {
            ffi::ClipMode::Line => Some(true),
            ffi::ClipMode::Selection => Some(false),
            _ => None,
        };
        let line = self.line_copy.pasted(text, marker);
        self.resolver.cancel();
        self.tabs.execute(Command::Paste {
            text: text.into(),
            line,
        })?;
        Ok(())
    }

    pub(super) fn paste_primary(
        &mut self,
        target: &ffi::ClipTarget,
        point: ffi::Point,
        text: &str,
    ) -> Result<(), Error> {
        self.verify_clip(target)?;
        self.point(target.token, point, false)?;
        self.insert(target.token, text)
    }

    pub(super) fn selected(&self, token: usize) -> Result<String, Error> {
        Ok(self.selection_text(token)?.to_owned())
    }

    // La selección primaria de Linux se publica automáticamente. Limitar
    // antes de copiar y conservar la selección anterior si excede el límite.
    pub(super) fn primary_selection(&self, token: usize) -> Result<String, Error> {
        const MAX_UNITS: usize = 65_536;
        let text = self.selection_text(token)?;
        if text.encode_utf16().nth(MAX_UNITS).is_some() {
            return Ok(String::new());
        }
        Ok(text.to_owned())
    }

    pub(super) fn insert(&mut self, token: usize, text: &str) -> Result<(), Error> {
        self.check_input(token)?;
        self.resolver.cancel();
        self.tabs.execute(Command::Insert(text.into()))?;
        Ok(())
    }

    pub(super) fn apply_range(
        &mut self,
        token: usize,
        start: usize,
        end: usize,
        replace: bool,
        text: &str,
    ) -> Result<(), Error> {
        self.ready()?;
        if self.navigation.cycling() || self.picker.mode_active() {
            return Err(vrs_app::Error::Busy.into());
        }
        let view = self.view(token).ok_or(Closed)?;
        let doc = self.editor_for(token)?.document();
        let anchor = position(doc, start)?;
        let head = if end == start {
            anchor
        } else {
            position(doc, end)?
        };
        if !self.tabs.focus(view) {
            return Err(Closed.into());
        }
        self.resolver.cancel();
        self.tabs.select(Selection { anchor, head })?;
        if replace {
            self.insert(token, text)?;
        }
        Ok(())
    }
}
