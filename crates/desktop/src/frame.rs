//! Presentación y traducción de los eventos de la ventana.
use crate::{
    App, Command,
    project::{self, TreeAction},
    view::{ACCENT, PANEL},
};
use eframe::egui::{self, Color32, Context, Event, ImeEvent, RichText, ViewportCommand, vec2};
use std::time::Duration;
impl App {
    pub(super) fn name(&self) -> String {
        project::title(
            &self.tabs,
            self.tabs.active().document(),
            self.tabs.current(),
        )
    }

    pub(super) fn switched(&mut self) {
        self.resolver.cancel();
        self.message.clear();
        self.preedit.clear();
        self.view.switch();
        self.reveal_tab = true;
    }

    fn project_ui(&mut self, ctx: &Context) {
        let enabled = !self.blocked();
        if self.extensions.visible {
            self.extensions_ui(ctx);
        } else if self.search.visible {
            self.search_ui(ctx);
        } else if self.tree.visible {
            egui::SidePanel::left("tree")
                .default_width(300.)
                .frame(
                    egui::Frame::new()
                        .fill(PANEL)
                        .inner_margin(egui::Margin::symmetric(8, 0)),
                )
                .min_width(190.)
                .show(ctx, |ui| {
                    let action = ui
                        .add_enabled_ui(enabled, |ui| {
                            self.tree.show(ui, self.tabs.current().path())
                        })
                        .inner;
                    match action {
                        Some(TreeAction::Folder) => self.dispatch(ctx, crate::Action::Folder),
                        Some(TreeAction::Refresh) => {
                            if let Err(e) = self.tree.project.refresh() {
                                self.message = e.to_string();
                            }
                        }
                        Some(TreeAction::Toggle(path)) => {
                            if let Err(e) = self.tree.project.toggle(path) {
                                self.message = e.to_string();
                            }
                        }
                        Some(TreeAction::Open(path, preview)) => {
                            self.open_mode(path, preview);
                        }
                        None => {}
                    }
                });
        }
    }
    fn editors(&mut self, ctx: &Context, ui: &mut egui::Ui) {
        let enabled = !self.blocked();
        let mut action = None;
        let mut command = None;
        let mut clicked = None;
        ui.columns(self.tabs.groups().len(), |columns| {
            for (g, ui) in columns.iter_mut().enumerate() {
                let group = &self.tabs.groups()[g];
                let id = group.id();
                let focused = self.tabs.group().id() == id;
                let view = group.current();
                if enabled
                    && ui.input(|input| {
                        input.pointer.primary_pressed()
                            && input
                                .pointer
                                .press_origin()
                                .is_some_and(|p| ui.max_rect().contains(p))
                    })
                {
                    clicked = Some(view);
                }
                ui.push_id(id, |ui| {
                    if let Some(a) = ui
                        .add_enabled_ui(enabled, |ui| {
                            project::bar(ui, &self.tabs, &self.tabs.groups()[g], self.reveal_tab)
                        })
                        .inner
                    {
                        action = Some((view, a));
                    }
                    let Some(mut resource) = self.tabs.view(view) else {
                        return;
                    };
                    if let Some(path) = resource.path() {
                        let label = self
                            .tree
                            .project
                            .root()
                            .and_then(|root| path.strip_prefix(root).ok())
                            .unwrap_or(path);
                        ui.add(
                            egui::Label::new(RichText::new(label.display().to_string()).weak())
                                .truncate(),
                        );
                    }
                    if let Some(cmd) = ui
                        .push_id(view, |ui| {
                            self.view
                                .show(ui, &mut resource, &self.preedit, enabled, focused)
                        })
                        .inner
                    {
                        command = Some((view, cmd));
                    }
                });
            }
        });
        self.reveal_tab = false;
        if let Some((view, a)) = action
            && self.tabs.focus(view)
        {
            self.tab(ctx, a);
        } else if let Some((view, cmd)) = command
            && self.tabs.focus(view)
        {
            ctx.memory_mut(|m| m.stop_text_input());
            self.execute(cmd);
        } else if let Some(view) = clicked
            && view != self.tabs.active()
            && self.tabs.focus(view)
        {
            self.switched();
        }
    }

    pub(super) fn reveal_selection(&mut self, selection: vrs_editor::Selection) -> bool {
        match self.tabs.select(selection) {
            Ok(()) => {
                self.view.reveal = true;
                true
            }
            Err(e) => {
                self.message = e.to_string();
                false
            }
        }
    }

    pub(super) fn execute(&mut self, cmd: Command) {
        self.message.clear();
        match self.tabs.execute(cmd) {
            Ok(()) => self.view.reveal = true,
            Err(e) => self.message = e.to_string(),
        }
    }

    pub(super) fn blocked(&self) -> bool {
        self.cycle.is_some()
            || self.quick.is_some()
            || self.extensions.visible
            || self.menu.is_some()
            || self.palette.is_some()
            || self.documents.prompt().is_some()
            || self.documents.closing()
    }
}

impl eframe::App for App {
    fn raw_input_hook(&mut self, _: &Context, raw: &mut egui::RawInput) {
        crate::input::normalize(raw);

        if self.timings
            && raw.events.iter().any(|e| {
                matches!(
                    e,
                    Event::Text(_) | Event::Ime(ImeEvent::Commit(_)) | Event::Paste(_)
                )
            })
        {
            self.input_at = Some(std::time::Instant::now());
        }
    }
    fn update(&mut self, ctx: &Context, _frame: &mut eframe::Frame) {
        self.draw(ctx);
    }
}
impl App {
    pub(super) fn draw(&mut self, ctx: &Context) {
        self.input(ctx);
        self.language(ctx);
        // Trabajo acotado por fotograma. No se vuelve a programar al terminar.
        let bytes = self.tabs.current().document().text().len();
        let ready = self.tabs.current().document().advance_index(8);
        if ready < bytes {
            ctx.request_repaint_after(Duration::from_millis(8));
        }
        let dirty = self.tabs.current().dirty();
        let name = self.name();
        let mark = if dirty { "* " } else { "" };
        ctx.send_viewport_cmd(ViewportCommand::Title(format!("{mark}{name} — vrs")));
        self.title_bar(ctx);
        egui::TopBottomPanel::bottom("status")
            .exact_height(22.)
            .frame(egui::Frame::new().fill(PANEL).inner_margin(2))
            .show(ctx, |ui| {
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if let Ok((row, col)) = self.tabs.current().cursor() {
                        ui.label(
                            RichText::new(format!("Ln {}, Col {}", row + 1, col + 1)).color(ACCENT),
                        );
                    }
                    ui.separator();
                    ui.label("UTF-8");
                    ui.label(match self.tabs.current().eol() {
                        "\r\n" => "CRLF",
                        "\r" => "CR",
                        _ => "LF",
                    });
                    ui.separator();
                    if ready < bytes {
                        ui.label(format!("Indexando {} %", ready * 100 / bytes));
                    } else {
                        ui.label(format!("{bytes} bytes"));
                    }
                    if self.waiting(ctx) {
                        ui.separator();
                        ui.label("Esperando la segunda tecla…");
                    } else if !self.message.is_empty() {
                        ui.separator();
                        ui.colored_label(
                            if self.message == "Guardado" {
                                ACCENT
                            } else {
                                Color32::LIGHT_RED
                            },
                            &self.message,
                        );
                    }
                });
            });
        self.problems(ctx);
        self.activity_bar(ctx);
        self.project_ui(ctx);
        self.bottom_panel(ctx);
        egui::CentralPanel::default()
            .frame(
                egui::Frame::new()
                    .fill(self.view.colors.background)
                    .inner_margin(6),
            )
            .show(ctx, |ui| self.editors(ctx, ui));
        if let Some(selected) = self.cycle {
            egui::Area::new("recent".into())
                .anchor(egui::Align2::CENTER_TOP, vec2(0., 36.))
                .order(egui::Order::Foreground)
                .show(ctx, |ui| {
                    egui::Frame::popup(ui.style()).show(ui, |ui| {
                        ui.set_min_width(330.);
                        for &view in self.tabs.group().recent() {
                            if let Some(editor) = self.tabs.editor(view.document()) {
                                let _row = ui.selectable_label(
                                    view == selected,
                                    project::title(&self.tabs, view.document(), editor),
                                );
                            }
                        }
                    });
                });
        }
        self.completion_ui(ctx);
        self.palette_ui(ctx);
        self.quick_ui(ctx);
        self.dialogs(ctx);
        if self.timings {
            for (label, stamp) in [
                ("inicio", self.startup.take()),
                ("entrada", self.input_at.take()),
            ] {
                if let Some(start) = stamp {
                    // El callback de Glow se ejecuta en la fase de pintura. Nunca se registra el texto.
                    ctx.debug_painter().add(egui::PaintCallback {
                        rect: ctx.screen_rect(),
                        callback: std::sync::Arc::new(eframe::egui_glow::CallbackFn::new(
                            move |_, _| {
                                eprintln!("{label}_us={}", start.elapsed().as_micros());
                            },
                        )),
                    });
                }
            }
        }
    }
}
