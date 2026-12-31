//! Proyección por vista. Los puntos usan UTF-16. La barra de estado cuenta escalares.
use super::{Error, Session, ffi};
use vrs_editor::{Command, Editor, Position, Selection, Target};
use vrs_workspace::{Error::Closed, ViewId};

fn status(editor: &Editor, advance: bool) -> ffi::Progress {
    let doc = editor.document();
    ffi::Progress {
        indexed: doc.advance_index(if advance { 8 } else { 0 }),
        bytes: doc.text().len(),
        lines: doc.indexed_lines(),
        revision: editor.revision(),
    }
}

impl Session {
    pub(super) fn ready(&self) -> Result<(), Error> {
        if self.documents.prompt().is_some() || self.documents.closing() {
            return Err(vrs_app::Error::Busy.into());
        }
        Ok(())
    }

    pub(super) fn view(&self, token: usize) -> Option<ViewId> {
        self.tabs
            .groups()
            .iter()
            .map(|g| g.current())
            .find(|v| v.token() == token)
    }

    pub(super) fn progress(&self, advance: bool) -> ffi::Progress {
        status(self.tabs.current(), advance)
    }

    pub(super) fn set_indentation(
        &mut self,
        token: usize,
        spaces: bool,
        width: usize,
    ) -> Result<(), Error> {
        use vrs_editor::{Indentation, TabSize};
        self.ready()?;
        if self.tabs.active().token() != token {
            return Err(vrs_app::Error::Stale.into());
        }
        let size = TabSize::ALL
            .into_iter()
            .find(|size| size.width() == width)
            .ok_or(vrs_app::Error::InvalidReply)?;
        self.tabs
            .execute(Command::SetIndentation(Indentation { size, spaces }))?;
        Ok(())
    }

    pub(super) fn panes(&self, advance: bool) -> Result<Vec<ffi::Pane>, Error> {
        let mut indexed = std::collections::BTreeSet::new();
        self.tabs
            .groups()
            .iter()
            .map(|group| {
                let view = group.current();
                let editor = self.tabs.editor(view.document()).ok_or(Closed)?;
                // Preparar el primer tramo al mostrar el documento, incluso si
                // otra vista ya tiene un temporizador de indexación en marcha.
                let advance = advance || editor.document().advance_index(0) == 0;
                let selection = editor.selection_for(view.token()).ok_or(Closed)?;
                let indentation = editor.indentation();
                let coordinate = |position: Position| -> Result<_, Error> {
                    let metrics = editor
                        .document()
                        .cursor_metrics_at(position, indentation.size)?;
                    let point = ffi::Point {
                        row: metrics.utf16.line,
                        column: metrics.utf16.character,
                    };
                    Ok((point, metrics))
                };
                let (head, cursor) = coordinate(selection.head)?;
                let (anchor, selected_scalars) = if selection.head == selection.anchor {
                    (head, 0)
                } else {
                    let (point, start) = coordinate(selection.anchor)?;
                    (point, cursor.scalars.abs_diff(start.scalars))
                };
                let title = editor
                    .path()
                    .and_then(|path| path.file_name())
                    .map(|name| name.to_string_lossy().into_owned())
                    .unwrap_or_else(|| self.untitled(view.document()));
                Ok(ffi::Pane {
                    language: vrs_services::extensions::language(editor).into(),
                    group: group.id().token(),
                    blank: self.tabs.initial_blank(),
                    token: view.token(),
                    active: view == self.tabs.active(),
                    dirty: editor.dirty(),
                    title,
                    eol: match editor.eol() {
                        "\r\n" => "CRLF",
                        "\r" => "CR",
                        _ => "LF",
                    }
                    .into(),
                    status_column: cursor.column,
                    tab_size: indentation.size.width(),
                    insert_spaces: indentation.spaces,
                    selected_scalars,
                    head,
                    anchor,
                    state: status(editor, advance && indexed.insert(view.document())),
                })
            })
            .collect()
    }

    pub(super) fn row_update(&self, token: usize, previous: u64) -> ffi::RowUpdate {
        if let Some(view) = self.view(token)
            && let Some(editor) = self.tabs.editor(view.document())
            && previous.checked_add(1) == Some(editor.revision())
            && let Some(row) = editor.document().last_changed_line()
        {
            return ffi::RowUpdate { single: true, row };
        }
        ffi::RowUpdate::default()
    }

    pub(super) fn visible(&self, token: usize, first: usize, count: usize) -> Vec<String> {
        let Some(editor) = self
            .view(token)
            .and_then(|view| self.tabs.editor(view.document()))
        else {
            return Vec::new();
        };
        let end = first
            .saturating_add(count)
            .min(editor.document().indexed_lines());
        if first >= end {
            return Vec::new();
        }
        editor
            .visible_text(first..end)
            .map(|(_, text)| text.to_owned())
            .collect()
    }

    fn focus_pointer(&mut self, view: ViewId) -> Result<(), Error> {
        self.finish_cycle(false)?;
        self.resolver.cancel();
        if !self.tabs.focus(view) {
            return Err(Closed.into());
        }
        Ok(())
    }

    pub(super) fn select_span(
        &mut self,
        token: usize,
        anchor: ffi::Point,
        head: ffi::Point,
        span: ffi::PointerSpan,
    ) -> Result<(), Error> {
        self.ready()?;
        let view = self.view(token).ok_or(Closed)?;
        let editor = self.tabs.editor(view.document()).ok_or(Closed)?;
        let at = |p: ffi::Point| {
            editor
                .line(p.row)
                .and_then(|line| line.at_utf16(p.column))
                .ok_or(Error::Position)
        };
        let selection = match span {
            ffi::PointerSpan::Lines => editor
                .line_selection(anchor.row, head.row)
                .ok_or(Error::Position)?,
            ffi::PointerSpan::ToLine => editor
                .selection_to_line(at(anchor)?, head.row)
                .ok_or(Error::Position)?,
            ffi::PointerSpan::Words => {
                let start = at(anchor)?;
                let end = if head == anchor { start } else { at(head)? };
                editor.word_selection(Selection {
                    anchor: start,
                    head: end,
                })?
            }
            _ => return Err(Error::Position),
        };
        self.focus_pointer(view)?;
        self.tabs.select(selection)?;
        Ok(())
    }

    pub(super) fn point(
        &mut self,
        token: usize,
        position: ffi::Point,
        extend: bool,
    ) -> Result<(), Error> {
        self.ready()?;
        let view = self.view(token).ok_or(Closed)?;
        let at = self
            .tabs
            .editor(view.document())
            .ok_or(Closed)?
            .line(position.row)
            .and_then(|line| line.at_utf16(position.column))
            .ok_or(Error::Position)?;
        self.focus_pointer(view)?;
        self.tabs.execute(Command::Move {
            target: Target::At(at),
            extend,
        })?;
        Ok(())
    }

    pub(super) fn line_target(&self, token: usize, query: &str) -> Result<ffi::LineTarget, Error> {
        use vrs_editor::LineJump;
        self.ready()?;
        if self.tabs.active().token() != token {
            return Err(Closed.into());
        }
        let target = self.tabs.current().line_jump(query);
        let (row, column) = match target {
            LineJump::Ready { row, column } => (row, column),
            _ => (0, None),
        };
        Ok(ffi::LineTarget {
            valid: matches!(target, LineJump::Ready { .. }),
            pending: target == LineJump::Pending,
            explicit_column: column.is_some(),
            position: ffi::Point {
                row,
                column: column.unwrap_or_default(),
            },
        })
    }
}
