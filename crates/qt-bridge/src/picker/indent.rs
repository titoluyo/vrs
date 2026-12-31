//! El menú de sangría solo puede modificar la vista para la que se abrió.
use super::{Directive, Error, Item, Mode, Session, Task, ViewId, palette::title_marks};
use crate::ffi::IndentOption;
use vrs_commands::Action;
use vrs_editor::{Command, Indentation, TabSize};

#[derive(Clone, Copy)]
pub(super) enum Operation {
    Width(Option<bool>),
    Apply(Indentation),
    Detect,
    Convert(bool),
    Trim,
}

const OPTIONS: [(Operation, &str); 7] = [
    (Operation::Width(Some(true)), "Indent Using Spaces"),
    (Operation::Width(Some(false)), "Indent Using Tabs"),
    (Operation::Width(None), "Change Tab Display Size"),
    (Operation::Detect, "Detect Indentation from Content"),
    (Operation::Convert(true), "Convert Indentation to Spaces"),
    (Operation::Convert(false), "Convert Indentation to Tabs"),
    (Operation::Trim, "Trim Trailing Whitespace"),
];

#[derive(Clone, Copy)]
pub(super) enum Stage {
    Actions,
    Width(Indentation),
}

impl Stage {
    pub(super) fn filter(
        self,
        view: ViewId,
        query: &str,
        items: &mut Vec<Item>,
        rows: &mut Vec<IndentOption>,
    ) -> Task {
        let query = query.trim().to_ascii_lowercase();
        let mut push = |op, title: &str, section: &str, selected| {
            let marks = title_marks(title, &query);
            if !query.is_empty() && marks.is_empty() {
                return;
            }
            items.push(Item::Indent(view, op));
            rows.push(IndentOption {
                title: title.into(),
                section: section.into(),
                selected,
                marks,
            });
        };
        match self {
            Self::Actions => {
                for (op, title) in OPTIONS {
                    let section = match op {
                        Operation::Width(Some(true)) => "change view",
                        Operation::Detect => "convert file",
                        _ => "",
                    };
                    push(op, title, section, false);
                }
                Task::Indentation
            }
            Self::Width(current) => {
                for size in TabSize::ALL {
                    let title = if size == TabSize::default() {
                        format!("{}  Configured Tab Size", size.width())
                    } else {
                        size.width().to_string()
                    };
                    push(
                        Operation::Apply(Indentation { size, ..current }),
                        &title,
                        "",
                        size == current.size,
                    );
                }
                Task::TabWidth
            }
        }
    }
}

impl Session {
    pub(crate) fn indentation_picker(&mut self, token: usize) -> Result<Directive, Error> {
        self.ready()?;
        let view = self.tabs.active();
        if view.token() != token {
            return Err(vrs_app::Error::Stale.into());
        }
        self.cancel_input();
        self.picker.mode = Some(Mode::Indent(view, Stage::Actions));
        Ok(Task::Indentation.into())
    }

    pub(super) fn choose_indent(
        &mut self,
        view: ViewId,
        op: Operation,
    ) -> Result<Directive, Error> {
        if self.tabs.active() != view {
            return Err(vrs_app::Error::Stale.into());
        }
        let command = match op {
            Operation::Width(spaces) => {
                let mut current = self.tabs.current().indentation();
                if let Some(spaces) = spaces {
                    current.spaces = spaces;
                }
                self.picker.mode = Some(Mode::Indent(view, Stage::Width(current)));
                return Ok(Task::TabWidth.into());
            }
            Operation::Apply(value) => Command::SetIndentation(value),
            Operation::Detect => Command::DetectIndentation,
            Operation::Trim => Command::TrimTrailingWhitespace,
            Operation::Convert(spaces) => {
                return self.dispatch(if spaces {
                    Action::IndentationToSpaces
                } else {
                    Action::IndentationToTabs
                });
            }
        };
        self.tabs.execute(command)?;
        Ok(Task::Reveal.into())
    }
}
