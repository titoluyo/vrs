use crate::{Action, App, TabAction};
use eframe::egui::{self, Context, RichText};
use vrs_app::{Dispatch, Intent};
use vrs_commands::{Action::*, BINDINGS, ListKind, ListSelection, filtered};

#[derive(Default)]
pub(crate) struct Picker {
    query: String,
    selection: ListSelection,
}

impl App {
    pub fn cycle_tabs(&mut self, ctx: &Context, delta: isize, held: bool) {
        let next = self.tabs.group().cycle(self.cycle, delta);
        if held {
            self.cycle = Some(next);
        } else {
            self.cycle = None;
            self.tab(ctx, TabAction::Select(next));
        }
    }

    pub fn dispatch(&mut self, ctx: &Context, action: Action) {
        self.run_action(ctx, action, false);
    }

    pub(super) fn dispatch_key(&mut self, ctx: &Context, action: Action) {
        // Aplazar Ctrl+Tab hasta procesar Escape y la liberación de Ctrl en el mismo lote.
        self.run_action(ctx, action, true);
    }

    fn run_action(&mut self, ctx: &Context, action: Action, defer_cycle: bool) {
        let action = match self.documents.action(&mut self.tabs, action) {
            Ok(Dispatch::Document(result)) => return self.apply(ctx, Ok(result)),
            Ok(Dispatch::Edited) => {
                self.message.clear();
                self.view.reveal = true;
                return;
            }
            Ok(Dispatch::Group { reveal }) => {
                self.switched();
                if reveal {
                    self.view.reveal = true;
                }
                return;
            }
            Ok(Dispatch::Interface(action)) => action,
            Err(error) => return self.apply(ctx, Err(error)),
        };
        match action {
            Complete | Definition => self.query(ctx, action),
            ShowExplorer => {
                self.search.close();
                self.tree.visible = true;
            }
            Extensions => self.extensions.visible = true,
            ImportExtension => self.request(ctx, Intent::Import),
            Server => self.toggle_server(ctx),
            QuickOpen => {
                match vrs_services::files::Files::start(self.tree.project.root(), &self.tabs) {
                    Ok(files) => {
                        self.quick =
                            Some(crate::quick::Quick::new(crate::quick::Mode::Files(files)))
                    }
                    Err(error) => self.message = error.to_string(),
                }
            }
            Keyboard => self.quick = Some(crate::quick::Quick::new(crate::quick::Mode::Keyboard)),
            GoLine => self.quick = Some(crate::quick::Quick::new(crate::quick::Mode::Line)),
            Palette => self.palette = Some(Picker::default()),
            Next | Previous => {
                self.cycle_tabs(ctx, if action == Next { 1 } else { -1 }, defer_cycle)
            }
            SearchFile | SearchProject => self.search.open(action == SearchProject),
            Bottom => self.bottom = !self.bottom,
            Panel => {
                if self.search.visible {
                    self.search.close();
                    self.tree.visible = true;
                } else {
                    self.tree.visible = !self.tree.visible;
                }
            }
            _ => {}
        }
    }

    pub fn palette_ui(&mut self, ctx: &Context) {
        let Some(picker) = self.palette.as_mut() else {
            return;
        };
        let mut chosen = None;
        let mut cancelled = false;
        let modal = crate::shell::picker("commands").show(ctx, |ui| {
            ui.set_width(590_f32.min(ctx.screen_rect().width() - 32.));
            ui.label(RichText::new("COMANDOS").small().color(crate::view::ACCENT));
            let input = ui.add(
                egui::TextEdit::singleline(&mut picker.query)
                    .desired_width(f32::INFINITY)
                    .hint_text("Escribe para filtrar…"),
            );
            input.request_focus();
            let mut options = filtered(&picker.query);
            // El adaptador de recuperación no gestiona el foco de las barras de Qt.
            options.retain(|binding| !matches!(binding.action(), Secondary | FocusSide));
            let selection = crate::input::list_input(
                ui,
                &mut picker.selection,
                ListKind::Picker,
                options.len(),
                input.changed(),
            );
            cancelled = selection.cancelled();
            chosen = selection
                .chosen()
                .and_then(|index| options.get(index))
                .map(|b| (b.action(), true));
            if options.is_empty() {
                ui.label("Sin resultados");
                return;
            }
            egui::ScrollArea::vertical()
                .max_height(310.)
                .show(ui, |ui| {
                    for (i, b) in options.iter().enumerate() {
                        let selected = i == picker.selection.index();
                        let response = ui.selectable_label(selected, b.hint());
                        if selected && selection.reveal() {
                            response.scroll_to_me(None);
                        }
                        if response.clicked() {
                            chosen = Some((b.action(), false));
                        }
                    }
                });
        });
        if cancelled || modal.should_close() || chosen.is_some() {
            self.palette = None;
            ctx.memory_mut(|m| m.stop_text_input());
        }
        if let Some((action, keyboard)) = chosen {
            let revision = self.tabs.current().revision();
            self.dispatch(ctx, action);
            if keyboard
                && action.edit_command().is_some()
                && self.tabs.current().revision() != revision
                && !self.blocked()
                && crate::input::save_after_enter(ctx)
            {
                self.dispatch(ctx, Save);
            }
        }
    }
}

pub fn keyboard(ui: &mut egui::Ui) {
    ui.heading("Métodos abreviados de teclado");
    egui::ScrollArea::vertical()
        .max_height(350.)
        .show(ui, |ui| {
            for binding in BINDINGS
                .iter()
                .filter(|b| !matches!(b.action(), Secondary | FocusSide))
            {
                ui.label(binding.hint())
                    .on_hover_text(binding.action().id());
            }
        });
}
#[cfg(test)]
mod tests {
    use super::*;
    use egui::{Key, Modifiers};
    #[test]
    fn wraps_tabs_and_blocks_editor_under_palette() {
        let ctx = Context::default();
        let mut app = App::default();
        app.key(&ctx, Key::N, Modifiers::COMMAND);
        let first = app.tabs.active();
        app.key(&ctx, Key::N, Modifiers::COMMAND);
        let second = app.tabs.active();
        app.key(&ctx, Key::Tab, Modifiers::CTRL);
        assert_eq!(app.tabs.active(), first);
        app.key(&ctx, Key::Tab, Modifiers::CTRL | Modifiers::SHIFT);
        assert_eq!(app.tabs.active(), second);
        app.key(&ctx, Key::F1, Modifiers::NONE);
        assert!(app.blocked() && app.palette.is_some());
    }
}
