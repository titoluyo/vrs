#![forbid(unsafe_code)]
//! Resolución de atajos sin ventana. El adaptador aporta foco, tiempo y teclas.
mod keys;
mod list;
mod registry;
pub use keys::{Key, Platform, Stroke};
pub use list::{ListKind, ListSelection, ListUpdate};
pub use registry::{Action, BINDINGS, Binding, filtered};
use std::time::{Duration, Instant};
use vrs_editor::{Command, Target};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Focus {
    Editor,
    EditorWithSearch,
    SearchField,
    Explorer,
    PanelBody,
    Extensions,
    TabSwitcher,
    Composing,
    Blocked,
}

#[derive(Debug, PartialEq)]
pub enum Resolution {
    Dispatch(Action),
    Edit(Command),
    Cut,
    Tab,
    CloseSearch,
    CloseExtensions,
    CancelCycle,
    AcceptCycle,
    Waiting,
    Cancelled,
    Ignored,
}

pub struct Resolver {
    platform: Platform,
    pending: Option<(Stroke, Instant)>,
}

impl Default for Resolver {
    fn default() -> Self {
        Self::new(Platform::current())
    }
}

impl Resolver {
    pub fn new(platform: Platform) -> Self {
        Self {
            platform,
            pending: None,
        }
    }

    pub fn cancel(&mut self) {
        self.pending = None;
    }

    /// El adaptador puede programar un repintado para retirar el aviso.
    pub fn remaining(&mut self, focus: Focus, now: Instant) -> Option<Duration> {
        let (_, start) = self.pending?;
        let remaining = Duration::from_secs(4).saturating_sub(now.saturating_duration_since(start));
        if remaining.is_zero() || !matches!(focus, Focus::Editor | Focus::EditorWithSearch) {
            self.cancel();
            None
        } else {
            Some(remaining)
        }
    }

    pub fn press(&mut self, focus: Focus, stroke: Stroke, now: Instant, page: usize) -> Resolution {
        use Action::*;
        use Resolution::*;
        if self.remaining(focus, now).is_some()
            && let Some((prefix, _)) = self.pending.take()
        {
            return BINDINGS
                .iter()
                .find(|b| b.enabled(focus) && b.strokes(self.platform).eq([prefix, stroke]))
                .map_or(Cancelled, |b| Dispatch(b.action()));
        }
        let escape = stroke.key == Key::Escape;
        let binding = registry::binding(self.platform, stroke).filter(|b| b.enabled(focus));
        match focus {
            Focus::Explorer | Focus::PanelBody if stroke == Stroke::plain(Key::F1) => {
                return Dispatch(Palette);
            }
            Focus::Extensions if escape => return CloseExtensions,
            Focus::TabSwitcher if escape => return CancelCycle,
            Focus::TabSwitcher if !stroke.meta && !stroke.alt && !stroke.shift => {
                return match stroke.key {
                    Key::ArrowDown => Dispatch(Next),
                    Key::ArrowUp => Dispatch(Previous),
                    Key::Enter => AcceptCycle,
                    _ => binding.map_or(Ignored, |b| Dispatch(b.action())),
                };
            }
            Focus::SearchField | Focus::EditorWithSearch if escape => return CloseSearch,
            Focus::Editor | Focus::EditorWithSearch => {}
            _ => return binding.map_or(Ignored, |b| Dispatch(b.action())),
        }
        if let Some(binding) = binding {
            if binding.second(self.platform).is_some() {
                self.pending = Some((stroke, now));
                return Waiting;
            }
            return Dispatch(binding.action());
        }
        if stroke == Stroke::plain(Key::F1) {
            return Dispatch(Palette);
        }
        if stroke == self.platform.primary(Key::X) {
            return Cut;
        }
        if stroke == self.platform.primary(Key::Y) {
            return Dispatch(Redo);
        }
        edit(self.platform, stroke, page)
    }
}

impl Action {
    /// Las acciones de menú, paleta y teclado producen el mismo comando de edición.
    pub fn edit_command(self) -> Option<Command> {
        use Action::*;
        Some(match self {
            IndentationToSpaces | IndentationToTabs => Command::ConvertIndentation {
                spaces: self == IndentationToSpaces,
            },
            InsertLineAbove | InsertLineBelow => Command::InsertLine {
                above: self == InsertLineAbove,
            },
            Undo => Command::Undo,
            Redo => Command::Redo,
            All => Command::SelectAll,
            First | Last => Command::Move {
                target: if self == First {
                    Target::First
                } else {
                    Target::Last
                },
                extend: false,
            },
            _ => return None,
        })
    }
}

fn edit(platform: Platform, stroke: Stroke, page: usize) -> Resolution {
    use Resolution::*;
    let plain = !stroke.ctrl && !stroke.alt && !stroke.meta;
    let mac_cmd = platform == Platform::MacOS && stroke.meta && !stroke.ctrl && !stroke.alt;
    let primary = Stroke {
        shift: false,
        ..stroke
    } == platform.primary(stroke.key);
    let word = !stroke.meta
        && match platform {
            Platform::MacOS => stroke.alt && !stroke.ctrl,
            Platform::Linux | Platform::Windows => stroke.ctrl && !stroke.alt,
        };
    let page = isize::try_from(page.max(1)).unwrap_or(isize::MAX);
    let target = match stroke.key {
        Key::Backspace | Key::Delete if word && !stroke.shift => {
            return Edit(Command::DeleteWord {
                backward: stroke.key == Key::Backspace,
            });
        }
        Key::Delete if plain && stroke.shift && platform != Platform::MacOS => return Cut,
        Key::Backspace | Key::Delete if plain => {
            return Edit(Command::Delete {
                backward: stroke.key == Key::Backspace,
            });
        }
        Key::Enter if plain => return Edit(Command::Newline),
        Key::Tab if plain && stroke.shift => return Edit(Command::Outdent),
        Key::Tab if plain => return Tab,
        Key::Home if primary => Target::First,
        Key::End if primary => Target::Last,
        Key::ArrowUp if mac_cmd => Target::First,
        Key::ArrowDown if mac_cmd => Target::Last,
        Key::ArrowLeft if mac_cmd => Target::Home,
        Key::ArrowRight if mac_cmd => Target::End,
        Key::ArrowUp if plain => Target::Rows(-1),
        Key::ArrowDown if plain => Target::Rows(1),
        Key::PageUp if plain => Target::Rows(-page),
        Key::PageDown if plain => Target::Rows(page),
        Key::ArrowLeft if word => Target::WordLeft,
        Key::ArrowLeft if plain => Target::Left,
        Key::ArrowRight if !stroke.meta && (stroke.ctrl ^ stroke.alt) => Target::WordRight,
        Key::ArrowRight if plain => Target::Right,
        Key::Home if plain => Target::Home,
        Key::End if plain => Target::End,
        _ => return Ignored,
    };
    Edit(Command::Move {
        target,
        extend: stroke.shift,
    })
}
