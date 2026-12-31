use super::*;
use crate::{Action, Command};
use vrs_commands::{ListKind, ListSelection};
use vrs_services::lsp::{Completions, Definition, Query};

pub(crate) struct Menu {
    items: Completions,
    selection: ListSelection,
}

impl Menu {
    pub(super) fn new(items: Completions) -> Self {
        Self {
            items,
            selection: ListSelection::default(),
        }
    }
}

impl App {
    pub fn query(&mut self, ctx: &Context, action: Action) {
        let Some(client) = &mut self.client else {
            self.message = "Inicia Rust en un proyecto de confianza".into();
            return;
        };
        let query = if action == Action::Complete {
            Query::Complete
        } else {
            Query::Definition
        };
        match client.request(&self.tabs, query) {
            Ok(()) => {
                self.message.clear();
                ctx.request_repaint();
            }
            Err(e) => self.message = e.to_string(),
        }
    }

    pub(super) fn definition(&mut self, location: Definition) {
        if !self.open(location.path().to_owned()) {
            return;
        }
        if let Some(selection) = location.selection(self.tabs.current()) {
            self.reveal_selection(selection);
        } else {
            self.message = "Posición de definición inválida".into();
        }
    }

    fn accept(&mut self, index: usize) {
        let (Some(menu), Some(client)) = (self.menu.take(), &self.client) else {
            return;
        };
        if let Some((replace, text)) = menu.items.choose(index, client, &self.tabs)
            && self.reveal_selection(replace)
        {
            self.execute(Command::Insert(text));
        }
    }
    pub fn completion_ui(&mut self, ctx: &Context) {
        let Some(menu) = &mut self.menu else {
            return;
        };
        let mut chosen = None;
        let mut cancelled = false;
        let modal = egui::Modal::new("completion".into()).show(ctx, |ui| {
            ui.set_width(370.);
            ui.heading("Completar");
            let update = crate::input::list_input(
                ui,
                &mut menu.selection,
                ListKind::Completion,
                menu.items.labels().len(),
                false,
            );
            chosen = update.chosen();
            cancelled = update.cancelled();
            egui::ScrollArea::vertical()
                .max_height(300.)
                .show(ui, |ui| {
                    for (i, item) in menu.items.labels().enumerate() {
                        let selected = i == menu.selection.index();
                        let response = ui.selectable_label(selected, item);
                        if response.clicked() {
                            chosen = Some(i);
                        }
                        if selected && update.reveal() {
                            response.scroll_to_me(None);
                        }
                    }
                });
        });
        if let Some(i) = chosen {
            self.accept(i);
        } else if cancelled || modal.should_close() {
            self.menu = None;
        }
    }
}

#[cfg(test)]
pub(super) fn exercise(app: &mut App, ctx: &Context) {
    use super::tests::wait;
    use crate::Target;
    use egui::Key;
    use unicode_segmentation::UnicodeSegmentation;
    use vrs_editor::Position;
    let prefix = "fn llamada(){ let _ = \"🌍\"; salu";
    app.execute(Command::Insert(format!("{prefix}(); }}\n")));
    let at = Position(prefix.graphemes(true).count());
    app.execute(Command::Move {
        target: Target::At(at),
        extend: false,
    });
    app.key(ctx, Key::Space, egui::Modifiers::CTRL);
    wait(app, ctx, |a| {
        a.client.as_ref().is_some_and(|c| !c.pending())
    });
    let menu = app
        .menu
        .as_ref()
        .unwrap_or_else(|| panic!("Sin menú: {}", app.message));
    // La vista nueva hereda documento, revisión y selección. La solicitud
    // permanece ligada a la vista original.
    let current = |app: &App| {
        app.client
            .as_ref()
            .is_some_and(|client| menu.items.current(client, &app.tabs))
    };
    assert!(current(app));
    app.tabs.split();
    assert!(!current(app));
    app.tabs.close_confirmed();
    assert!(current(app));
    let i = menu
        .items
        .labels()
        .position(|item| item.starts_with("saludo"))
        .unwrap();
    for key in std::iter::repeat_n(Key::ArrowDown, i).chain([Key::Enter]) {
        let event = egui::Event::Key {
            key,
            physical_key: None,
            pressed: true,
            repeat: false,
            modifiers: egui::Modifiers::NONE,
        };
        let _frame = ctx.run(
            egui::RawInput {
                events: vec![event],
                ..Default::default()
            },
            |ctx| {
                app.input(ctx);
                app.completion_ui(ctx);
            },
        );
    }
    assert!(app.menu.is_none());
    assert!(
        app.tabs
            .current()
            .document()
            .text()
            .contains("🌍\"; saludo")
    );
    app.execute(Command::Move {
        target: Target::At(at),
        extend: false,
    });
    app.key(ctx, Key::F12, egui::Modifiers::NONE);
    wait(app, ctx, |a| {
        a.client.as_ref().is_some_and(|c| !c.pending())
    });
    let selected = app.tabs.current().selected().unwrap();
    assert_eq!(
        selected, "saludo",
        "F12 seleccionó {selected:?}, estado del editor: {:?}",
        app.message
    );
    assert_eq!(app.tabs.current().cursor().unwrap().0, 1);
    app.execute(Command::Undo);
    assert!(app.tabs.current().document().text().contains("salu();"));
    app.key(ctx, Key::Space, egui::Modifiers::CTRL);
    app.execute(Command::Insert("xyz".into()));
    app.language(ctx);
    assert!(!app.client.as_ref().unwrap().pending());
    assert!(app.menu.is_none());
}
