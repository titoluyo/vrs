//! Acceso rápido. La búsqueda nunca ejecuta código del proyecto ni sigue enlaces.
use crate::{App, Command, Target, commands};
use eframe::egui::{self, Context};
use vrs_commands::{ListKind, ListSelection};
use vrs_services::files::Files;

pub enum Mode {
    Files(Files),
    Line,
    Keyboard,
}
pub struct Quick {
    mode: Mode,
    query: String,
    selection: ListSelection,
}

impl Quick {
    pub fn new(mode: Mode) -> Self {
        Self {
            mode,
            query: String::new(),
            selection: ListSelection::default(),
        }
    }
}

impl App {
    pub fn quick_ui(&mut self, ctx: &Context) {
        let Some(quick) = &mut self.quick else { return };
        let mut path = None;
        let mut cancelled = false;
        let mut position = None;
        let modal = crate::shell::picker("quick").show(ctx, |ui| {
            ui.set_width(590_f32.min(ctx.screen_rect().width() - 32.));
            if matches!(quick.mode, Mode::Keyboard) {
                commands::keyboard(ui);
                return;
            }
            let input = ui.add(
                egui::TextEdit::singleline(&mut quick.query)
                    .desired_width(f32::INFINITY)
                    .hint_text(if matches!(quick.mode, Mode::Line) {
                        "Ir a la línea…"
                    } else {
                        "Buscar por nombre…"
                    }),
            );
            input.request_focus();

            if let Mode::Files(files) = &mut quick.mode {
                if files.poll() {
                    ctx.request_repaint_after(std::time::Duration::from_millis(40));
                }
                let options = files.matches(&quick.query);
                let update = crate::input::list_input(
                    ui,
                    &mut quick.selection,
                    ListKind::Picker,
                    options.len(),
                    input.changed(),
                );
                cancelled = update.cancelled();
                if options.is_empty() {
                    ui.label("Sin resultados");
                    return;
                }
                egui::ScrollArea::vertical()
                    .max_height(310.)
                    .show(ui, |ui| {
                        for (i, file) in options.into_iter().enumerate() {
                            let selected = i == quick.selection.index();
                            let row = ui.selectable_label(selected, file.label.as_ref());
                            if selected && update.reveal() {
                                row.scroll_to_me(None);
                            }
                            if row.clicked() || update.chosen() == Some(i) {
                                path = Some(file.path.to_owned());
                            }
                        }
                    });
            } else if crate::input::list_input(
                ui,
                &mut quick.selection,
                ListKind::Picker,
                1,
                input.changed(),
            )
            .chosen()
            .is_some()
                && let Ok(line) = quick.query.parse::<usize>()
                && let Some(row) = line.checked_sub(1)
            {
                position = self
                    .tabs
                    .current()
                    .document()
                    .line_start(row)
                    .map(|(pos, _)| pos);
            }
        });
        if cancelled || modal.should_close() || path.is_some() || position.is_some() {
            self.quick = None;
            ctx.memory_mut(|m| m.stop_text_input());
            if let Some(path) = path {
                self.open(path);
            }
            if let Some(pos) = position {
                self.execute(Command::Move {
                    target: Target::At(pos),
                    extend: false,
                });
            }
        }
    }
}
