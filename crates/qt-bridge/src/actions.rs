//! Traduce las entradas de Qt al resolvedor y los efectos de la aplicación a diálogos.
use super::{
    Error, Session,
    ffi::{self, Choice, Directive, Task},
};
use vrs_app::{Dialog, Effect, Intent, Outcome, Reply};
use vrs_commands::{Action, Focus, Key, Platform, Resolution, Stroke};
use vrs_editor::Command;

impl From<ffi::Button> for Key {
    fn from(button: ffi::Button) -> Self {
        match button {
            ffi::Button::J => Key::J,
            ffi::Button::Backslash => Key::Backslash,
            ffi::Button::BracketLeft => Key::BracketLeft,
            ffi::Button::BracketRight => Key::BracketRight,
            ffi::Button::Num0 => Key::Num0,
            ffi::Button::Num1 => Key::Num1,
            ffi::Button::Num2 => Key::Num2,
            ffi::Button::P => Key::P,
            ffi::Button::G => Key::G,
            ffi::Button::R => Key::R,
            ffi::Button::Space => Key::Space,
            ffi::Button::F12 => Key::F12,
            ffi::Button::X => Key::X,
            ffi::Button::I => Key::I,
            ffi::Button::N => Key::N,
            ffi::Button::O => Key::O,
            ffi::Button::S => Key::S,
            ffi::Button::F => Key::F,
            ffi::Button::W => Key::W,
            ffi::Button::Q => Key::Q,
            ffi::Button::E => Key::E,
            ffi::Button::Tab => Key::Tab,
            ffi::Button::B => Key::B,
            ffi::Button::Z => Key::Z,
            ffi::Button::A => Key::A,
            ffi::Button::Home => Key::Home,
            ffi::Button::End => Key::End,
            ffi::Button::K => Key::K,
            ffi::Button::F1 => Key::F1,
            ffi::Button::Y => Key::Y,
            ffi::Button::Escape => Key::Escape,
            ffi::Button::Enter => Key::Enter,
            ffi::Button::Delete => Key::Delete,
            ffi::Button::Backspace => Key::Backspace,
            ffi::Button::PageUp => Key::PageUp,
            ffi::Button::PageDown => Key::PageDown,
            ffi::Button::ArrowUp => Key::ArrowUp,
            ffi::Button::ArrowDown => Key::ArrowDown,
            ffi::Button::ArrowLeft => Key::ArrowLeft,
            ffi::Button::ArrowRight => Key::ArrowRight,
            ffi::Button::Other => Key::Other,
            _ => Key::Other,
        }
    }
}

impl ffi::Input {
    pub(super) fn stroke(&self) -> Stroke {
        Stroke {
            key: self.button.into(),
            ctrl: self.ctrl,
            meta: self.meta,
            alt: self.alt,
            shift: self.shift,
        }
    }
}

impl From<Task> for Directive {
    fn from(task: Task) -> Self {
        Self {
            task,
            question: 0,
            saved: false,
            split_from: 0,
        }
    }
}

impl Session {
    fn adapt(&mut self, result: Outcome) -> Result<Directive, Error> {
        let mut question = 0;
        let task = match result.effect {
            Effect::Exit => Task::Exit,
            Effect::Prompt(prompt) => {
                question = prompt.token();
                match prompt.dialog() {
                    Dialog::Confirm => Task::Confirm,
                    Dialog::SaveAs => Task::SaveAs,
                    Dialog::Folder => Task::Folder,
                    Dialog::File => Task::Open,
                    Dialog::Extension => Task::Import,
                }
            }
            Effect::Opened(vrs_app::Opened::Folder(project)) => {
                self.replace_project(project);
                Task::Project
            }
            Effect::None | Effect::Switched | Effect::Opened(_) => Task::Refresh,
            Effect::Import(path) => {
                self.extensions.import(&path)?;
                Task::Imported
            }
        };
        Ok(Directive {
            question,
            saved: result.saved,
            ..task.into()
        })
    }
}

impl Session {
    pub(super) fn request(&mut self, intent: Intent) -> Result<Directive, Error> {
        self.resolver.cancel();
        let outcome = self.documents.dispatch(&mut self.tabs, intent)?;
        self.adapt(outcome)
    }

    pub(super) fn close_window(&mut self) -> Result<Directive, Error> {
        if self.documents.closing() {
            return Ok(Task::Exit.into());
        }
        self.request(Intent::CloseWindow)
    }

    fn pending_prompt(&self, question: u64) -> Result<vrs_app::Prompt, Error> {
        self.documents
            .prompt()
            .filter(|p| p.token() == question)
            .ok_or_else(|| vrs_app::Error::Stale.into())
    }

    pub(super) fn confirmation_target(&self, question: u64) -> Result<String, Error> {
        let prompt = self.pending_prompt(question)?;
        if prompt.dialog() != Dialog::Confirm {
            return Err(vrs_app::Error::InvalidReply.into());
        }
        Ok(prompt
            .target_path(&self.tabs)
            .map(|path| path.display().to_string())
            .unwrap_or_else(|| self.untitled(prompt.view().document())))
    }

    pub(super) fn answer(
        &mut self,
        question: u64,
        choice: Choice,
        path: &str,
    ) -> Result<Directive, Error> {
        let prompt = self.pending_prompt(question)?;
        let reply = match choice {
            Choice::Save => Reply::Save,
            Choice::Discard => Reply::Discard,
            Choice::Path if !path.is_empty() => Reply::Path(path.into()),
            _ => Reply::Cancel,
        };
        let outcome = self.documents.answer(&mut self.tabs, prompt, reply)?;
        self.adapt(outcome)
    }

    fn edit(&mut self, command: Command) -> Result<Directive, Error> {
        self.tabs.execute(command)?;
        Ok(Task::Reveal.into())
    }

    pub(super) fn command(&mut self, id: &str) -> Result<Directive, Error> {
        let action = Action::by_id(id).ok_or(vrs_app::Error::InvalidReply)?;
        self.finish_cycle(false)?;
        self.resolver.cancel();
        self.dispatch(action)
    }

    pub(super) fn dispatch(&mut self, action: Action) -> Result<Directive, Error> {
        use vrs_app::Dispatch;
        let source = self.tabs.active();
        match self.documents.action(&mut self.tabs, action)? {
            Dispatch::Group { .. } if action == Action::Split => Ok(Directive {
                split_from: source.token(),
                ..Task::Split.into()
            }),
            Dispatch::Document(outcome) => self.adapt(outcome),
            Dispatch::Edited | Dispatch::Group { reveal: true } => Ok(Task::Reveal.into()),
            Dispatch::Group { reveal: false } => Ok(Task::Refresh.into()),
            Dispatch::Interface(Action::Server) => self.toggle_server(),
            Dispatch::Interface(Action::Complete) => {
                self.query_language(vrs_services::lsp::Query::Complete)
            }
            Dispatch::Interface(Action::Definition) => {
                self.query_language(vrs_services::lsp::Query::Definition)
            }
            Dispatch::Interface(Action::ImportExtension) => self.request(Intent::Import),
            Dispatch::Interface(Action::ShowExplorer) => Ok(Task::Explorer.into()),
            Dispatch::Interface(Action::Extensions) => Ok(Task::Extensions.into()),
            Dispatch::Interface(
                action @ (Action::QuickOpen | Action::Palette | Action::GoLine | Action::Keyboard),
            ) => self.start_picker(action),
            Dispatch::Interface(Action::SearchFile) => Ok(Task::Find.into()),
            Dispatch::Interface(Action::SearchProject) => Ok(Task::FindProject.into()),
            Dispatch::Interface(Action::CloseSide) => Ok(Task::CloseSide.into()),
            Dispatch::Interface(Action::MoveSide) => Ok(Task::MoveSide.into()),
            Dispatch::Interface(Action::FocusSide) => Ok(Task::FocusSide.into()),
            Dispatch::Interface(Action::Secondary) => Ok(Task::Secondary.into()),
            Dispatch::Interface(Action::Panel) => Ok(Task::Sidebar.into()),
            Dispatch::Interface(Action::ClearCommandHistory) => {
                Ok(Task::ConfirmClearHistory.into())
            }
            Dispatch::Interface(Action::MaximizePanel) => Ok(Task::MaximizePanel.into()),
            Dispatch::Interface(Action::Bottom) => Ok(Task::Panel.into()),
            Dispatch::Interface(Action::Folder) => self.request(Intent::Folder),
            Dispatch::Interface(step @ (Action::Next | Action::Previous)) => {
                self.navigation
                    .step(self.tabs.group(), step == Action::Next);
                Ok(Task::Refresh.into())
            }
            Dispatch::Interface(_) => Ok(Task::Ignored.into()),
        }
    }

    pub(super) fn explorer_key(&mut self, input: ffi::Input) -> Result<Directive, Error> {
        self.surface_key(Focus::Explorer, input)
    }

    pub(super) fn panel_key(&mut self, input: ffi::Input) -> Result<Directive, Error> {
        self.surface_key(Focus::PanelBody, input)
    }

    pub(super) fn extension_key(&mut self, input: ffi::Input) -> Result<Directive, Error> {
        self.surface_key(Focus::Extensions, input)
    }

    fn surface_key(&mut self, focus: Focus, input: ffi::Input) -> Result<Directive, Error> {
        self.ready()?;
        match self
            .resolver
            .press(focus, input.stroke(), std::time::Instant::now(), 1)
        {
            // Al repetir el atajo en el árbol se vuelve al grupo activo sin ocultar la vista.
            Resolution::Dispatch(Action::ShowExplorer) if focus == Focus::Explorer => {
                Ok(Task::Refresh.into())
            }
            Resolution::Dispatch(action) => self.dispatch(action),
            Resolution::CloseExtensions => Ok(Task::Refresh.into()),
            _ => Ok(Task::Ignored.into()),
        }
    }

    pub(super) fn press(&mut self, token: usize, input: ffi::Input) -> Result<Directive, Error> {
        self.ready()?;
        if self.tabs.active().token() != token {
            return Err(vrs_workspace::Error::Closed.into());
        }
        let stroke = input.stroke();
        let text = !input.text.is_empty()
            && !input.text.chars().any(char::is_control)
            && stroke.allows_text(Platform::current());
        let focus = if self.navigation.cycling() {
            Focus::TabSwitcher
        } else if self.finder.open {
            Focus::EditorWithSearch
        } else {
            Focus::Editor
        };
        match self
            .resolver
            .press(focus, stroke, std::time::Instant::now(), input.page)
        {
            Resolution::Dispatch(action) => self.dispatch(action),
            Resolution::CloseSearch => Ok(Task::CloseSearch.into()),
            outcome @ (Resolution::CancelCycle | Resolution::AcceptCycle) => {
                self.finish_cycle(outcome == Resolution::AcceptCycle)?;
                Ok(Task::Refresh.into())
            }
            _ if self.navigation.cycling() => Ok(Task::Refresh.into()),
            Resolution::Edit(command) => self.edit(command),
            Resolution::Tab => {
                if self.extensions.catalog.expand_prefix(&mut self.tabs)? {
                    return Ok(Task::Reveal.into());
                }
                self.edit(Command::Indent)
            }
            Resolution::Ignored if text => self.edit(Command::Insert(input.text)),
            Resolution::Cut => Ok(Task::Cut.into()),
            Resolution::Waiting => Ok(Task::Waiting.into()),
            Resolution::Cancelled => Ok(Task::Refresh.into()),
            _ => Ok(Task::Ignored.into()),
        }
    }
}
