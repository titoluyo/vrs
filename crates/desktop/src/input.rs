//! Adaptación de eventos de egui al modelo de comandos.
use crate::{App, Command, TabAction};
use eframe::egui::{self, Context, Event, ImeEvent, Key, Modifiers};
use std::time::Instant;
use vrs_commands::{
    Focus, Key as Logical, ListKind, ListSelection, ListUpdate, Platform, Resolution, Stroke,
};

pub(super) fn normalize(input: &mut egui::RawInput) {
    // egui-winit puede emitir Text inmediatamente después de Alt+tecla.
    // El evento Key conserva los modificadores aunque ya se haya soltado Alt.
    // Con Ctrl o Cmd ya filtra el texto. El siguiente puede ser independiente.
    let mut skip_text = false;
    input.events.retain(|event| {
        let skip = skip_text && matches!(event, Event::Text(_));
        skip_text = pressed(event)
            .is_some_and(|s| s.alt && !s.ctrl && !s.meta && !s.allows_text(Platform::current()));
        !skip
    });

    // egui-winit traduce incluso Mayús+X a Cut cuando se pulsa el modificador
    // principal. Recuperar el atajo antes de que un campo de texto lo consuma.
    let mut modifiers = input.modifiers;
    for event in input.events.iter_mut().rev() {
        match event {
            egui::Event::Key {
                key: Key::X,
                pressed: false,
                modifiers: m,
                ..
            } => modifiers = *m,
            egui::Event::Cut if modifiers.command && modifiers.shift => {
                *event = egui::Event::Key {
                    key: Key::X,
                    physical_key: None,
                    pressed: true,
                    repeat: false,
                    modifiers,
                };
            }
            _ => {}
        }
    }
}
fn stroke(key: Key, m: Modifiers) -> Stroke {
    let key = match key {
        Key::J => Logical::J,
        Key::Backslash => Logical::Backslash,
        Key::OpenBracket | Key::OpenCurlyBracket => Logical::BracketLeft,
        Key::CloseBracket | Key::CloseCurlyBracket => Logical::BracketRight,
        Key::Num1 => Logical::Num1,
        Key::Num2 => Logical::Num2,
        Key::P => Logical::P,
        Key::G => Logical::G,
        Key::R => Logical::R,
        Key::Space => Logical::Space,
        Key::F12 => Logical::F12,
        Key::X => Logical::X,
        Key::I => Logical::I,
        Key::N => Logical::N,
        Key::O => Logical::O,
        Key::S => Logical::S,
        Key::F => Logical::F,
        Key::W => Logical::W,
        Key::Q => Logical::Q,
        Key::E => Logical::E,
        Key::Tab => Logical::Tab,
        Key::B => Logical::B,
        Key::Z => Logical::Z,
        Key::A => Logical::A,
        Key::Home => Logical::Home,
        Key::End => Logical::End,
        Key::K => Logical::K,
        Key::F1 => Logical::F1,
        Key::Y => Logical::Y,
        Key::Escape => Logical::Escape,
        Key::Enter => Logical::Enter,
        Key::Delete => Logical::Delete,
        Key::Backspace => Logical::Backspace,
        Key::PageUp => Logical::PageUp,
        Key::PageDown => Logical::PageDown,
        Key::ArrowUp => Logical::ArrowUp,
        Key::ArrowDown => Logical::ArrowDown,
        Key::ArrowLeft => Logical::ArrowLeft,
        Key::ArrowRight => Logical::ArrowRight,
        _ => Logical::Other,
    };
    let mac = Platform::current() == Platform::MacOS;
    Stroke {
        key,
        ctrl: m.ctrl || (!mac && m.command),
        meta: m.mac_cmd || (mac && m.command),
        shift: m.shift,
        alt: m.alt,
    }
}

fn pressed(event: &Event) -> Option<Stroke> {
    // egui-winit sustituye la pulsación por Cut. Los atajos con Mayús
    // ya recuperaron sus modificadores en normalize.
    if matches!(event, Event::Cut) {
        return Some(Platform::current().primary(Logical::X));
    }
    if let Event::Key {
        key,
        modifiers,
        pressed: true,
        ..
    } = event
    {
        Some(stroke(*key, *modifiers))
    } else {
        None
    }
}

/// La paleta consume el lote de entrada completo. Solo recuperar el guardado
/// inmediato tras Intro, sin interpretar texto ni saltar otras acciones.
pub(super) fn save_after_enter(ctx: &Context) -> bool {
    ctx.input(|input| {
        if !input.focused || input.raw.events.contains(&Event::WindowFocused(false)) {
            return false;
        }
        let mut events = input.raw.events.iter();
        if !events.any(|e| pressed(e).is_some_and(|s| s.key == Logical::Enter)) {
            return false;
        }
        let Some(event) = events.find(|e| !matches!(e, Event::Key { pressed: false, .. })) else {
            return false;
        };
        if !matches!(event, Event::Key { repeat: false, .. }) {
            return false;
        }
        pressed(event).is_some_and(|key| {
            vrs_commands::BINDINGS.iter().any(|binding| {
                binding.action() == vrs_commands::Action::Save
                    && binding.strokes(Platform::current()).eq([key])
            })
        })
    })
}

pub(super) fn list_input(
    ui: &egui::Ui,
    selection: &mut ListSelection,
    kind: ListKind,
    count: usize,
    changed: bool,
) -> ListUpdate {
    ui.input(|i| {
        selection.update(
            kind,
            count,
            changed,
            i.events.iter().filter_map(pressed).map(|s| s.key),
        )
    })
}

impl App {
    fn focus(&self, ctx: &Context) -> Focus {
        if self.documents.closing() || self.documents.prompt().is_some() {
            Focus::Blocked
        } else if self.cycle.is_some() {
            Focus::TabSwitcher
        } else if self.extensions.visible {
            Focus::Extensions
        } else if self.blocked() {
            Focus::Blocked
        } else if !self.preedit.is_empty() {
            Focus::Composing
        } else if self.search.typing(ctx) {
            Focus::SearchField
        } else if self.search.visible {
            Focus::EditorWithSearch
        } else {
            Focus::Editor
        }
    }

    pub(super) fn waiting(&mut self, ctx: &Context) -> bool {
        if let Some(delay) = self.resolver.remaining(self.focus(ctx), Instant::now()) {
            ctx.request_repaint_after(delay);
            true
        } else {
            false
        }
    }

    fn resolve_key(&mut self, ctx: &Context, focus: Focus, stroke: Stroke) -> bool {
        use Resolution::*;
        match self
            .resolver
            .press(focus, stroke, Instant::now(), self.view.page)
        {
            Dispatch(vrs_commands::Action::Secondary) => return false,
            Dispatch(action) => {
                if focus == Focus::Extensions {
                    self.extensions.close(ctx);
                }
                self.dispatch_key(ctx, action);
            }
            Cut => self.copy_selection(ctx, true),
            Edit(command) => self.execute(command),
            Tab => {
                if !self.expand_prefix() {
                    self.execute(Command::Indent);
                }
            }
            CloseSearch => self.search.escape(ctx),
            CloseExtensions => self.extensions.close(ctx),
            CancelCycle => self.cycle = None,
            AcceptCycle => self.accept_cycle(ctx),
            Cancelled => return true,
            Waiting | Ignored => {}
        }
        false
    }

    fn finish_cycle(&mut self, ctx: &Context) {
        if !ctx.input(|i| i.modifiers.ctrl) {
            self.accept_cycle(ctx);
        }
    }

    fn accept_cycle(&mut self, ctx: &Context) {
        if let Some(view) = self.cycle.take() {
            self.tab(ctx, TabAction::Select(view));
        }
    }

    #[cfg(test)]
    pub(super) fn key(&mut self, ctx: &Context, key: Key, modifiers: Modifiers) {
        self.resolve_key(ctx, self.focus(ctx), stroke(key, modifiers));
        self.finish_cycle(ctx);
    }

    fn copy_selection(&mut self, ctx: &Context, cut: bool) {
        let editor = self.tabs.current();
        let result = if cut {
            editor.selected().map(str::to_owned)
        } else {
            editor.copy_text()
        };
        match result {
            Ok(text) if text.is_empty() => {}
            Ok(text) => {
                let selection = editor.selection();
                self.line_copy
                    .copied(&text, selection.head == selection.anchor);
                ctx.copy_text(text);
                if cut {
                    self.execute(Command::Delete { backward: false });
                }
            }
            Err(e) => self.message = e.to_string(),
        }
    }

    pub(super) fn event(&mut self, ctx: &Context, event: Event) {
        match event {
            Event::Ime(ImeEvent::Preedit(s)) => {
                self.resolver.cancel();
                self.preedit = s;
            }
            Event::Ime(ImeEvent::Commit(s)) => {
                self.resolver.cancel();
                self.preedit.clear();
                if !s.is_empty() {
                    self.execute(Command::Insert(s));
                }
            }
            Event::Ime(ImeEvent::Disabled) => self.preedit.clear(),
            Event::Paste(text) if self.preedit.is_empty() && !text.is_empty() => {
                let line = self.line_copy.pasted(&text, None);
                self.execute(Command::Paste { text, line });
            }
            Event::Text(s) if self.preedit.is_empty() && !s.is_empty() => {
                self.execute(Command::Insert(s))
            }
            Event::Copy if self.preedit.is_empty() => self.copy_selection(ctx, false),
            _ => {}
        }
    }

    pub(super) fn input(&mut self, ctx: &Context) {
        if ctx.input(|i| i.viewport().close_requested()) && !self.documents.closing() {
            if !self.blocked() {
                self.request(ctx, vrs_app::Intent::CloseWindow);
            }
            if !self.documents.closing() {
                ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            }
        }
        if ctx.input(|i| !i.focused || i.events.contains(&Event::WindowFocused(false))) {
            self.resolver.cancel();
            self.cycle = None;
            self.preedit.clear();
            return;
        }
        if !self.blocked() {
            for path in ctx.input(|i| {
                i.raw
                    .dropped_files
                    .iter()
                    .filter_map(|f| f.path.to_owned())
                    .collect::<Vec<_>>()
            }) {
                self.open(path);
            }
        }
        let mut suppress_text = false;
        for event in ctx.input(|i| i.events.to_owned()) {
            let focus = self.focus(ctx);
            if focus == Focus::Blocked {
                break;
            }
            if let Some(stroke) = pressed(&event) {
                suppress_text = self.resolve_key(ctx, focus, stroke);
                if matches!(
                    focus,
                    Focus::Extensions | Focus::TabSwitcher | Focus::SearchField
                ) && self.focus(ctx) != focus
                {
                    break;
                }
            } else if matches!(
                focus,
                Focus::Editor | Focus::EditorWithSearch | Focus::Composing
            ) {
                // egui puede entregar texto junto a la tecla o un evento de portapapeles sin tecla.
                if matches!(event, Event::Text(_) | Event::Copy | Event::Paste(_))
                    && (suppress_text || self.waiting(ctx))
                {
                    self.resolver.cancel();
                    suppress_text = false;
                    continue;
                }
                self.event(ctx, event);
            }
        }
        self.finish_cycle(ctx);
    }
}
