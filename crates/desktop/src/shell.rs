//! Composición de la ventana y rutas comunes a menú, paleta y teclado.
use crate::{
    Action, App,
    view::{ACCENT, PANEL},
};
use eframe::egui::{
    self, Align, Color32, Context, Frame, Layout, Rect, RichText, Stroke, StrokeKind, Ui, vec2,
};

pub fn style(ctx: &Context) {
    ctx.set_visuals(egui::Visuals::dark());
    ctx.style_mut(|s| {
        s.visuals.panel_fill = PANEL;
        s.visuals.window_fill = Color32::from_gray(37);
        s.visuals.widgets.inactive.bg_fill = Color32::from_gray(43);
        s.visuals.widgets.inactive.weak_bg_fill = Color32::TRANSPARENT;
        s.visuals.widgets.inactive.fg_stroke.color = Color32::from_gray(204);
        s.visuals.widgets.noninteractive.bg_stroke.color = Color32::from_gray(43);
        s.visuals.selection.bg_fill = Color32::from_rgb(4, 57, 94);
        s.spacing.button_padding = vec2(6., 3.);
    });
}

pub fn picker(name: &'static str) -> egui::Modal {
    egui::Modal::new(name.into())
        .area(
            egui::Modal::default_area(name.into()).anchor(egui::Align2::CENTER_TOP, vec2(0., 36.)),
        )
        .backdrop_color(Color32::TRANSPARENT)
}

fn activity(ui: &mut Ui, action: Action, selected: bool) -> bool {
    let response = ui.add_sized([48., 48.], egui::Button::new("").frame(false));
    let title = action.hint();
    response.widget_info(|| {
        egui::WidgetInfo::labeled(egui::WidgetType::Button, ui.is_enabled(), &title)
    });
    let r = response.rect;
    let p = ui.painter();
    let c = r.center();
    let stroke = Stroke::new(
        1.6_f32,
        Color32::from_gray(if selected || response.hovered() {
            235
        } else {
            145
        }),
    );
    if selected {
        p.rect_filled(Rect::from_min_size(r.min, vec2(2., r.height())), 0., ACCENT);
    }
    let outline = |x, y, w, h| {
        p.rect_stroke(
            Rect::from_center_size(c + vec2(x, y), vec2(w, h)),
            1.,
            stroke,
            StrokeKind::Inside,
        )
    };
    match action {
        Action::Panel => {
            outline(-2., -2., 15., 19.);
            p.line_segment([c + vec2(10., -7.), c + vec2(10., 11.)], stroke);
            p.line_segment([c + vec2(-5., 11.), c + vec2(10., 11.)], stroke);
        }
        Action::Extensions => {
            for (x, y) in [(-5., -5.), (6., -6.), (-5., 5.), (5., 5.)] {
                outline(x, y, 9., 9.);
            }
        }
        _ => {
            p.circle_stroke(c + vec2(2., -2.), 8., stroke);
            p.line_segment([c + vec2(-4., 4.), c + vec2(-11., 11.)], stroke);
        }
    }
    response.on_hover_text(title).clicked()
}

impl App {
    pub fn title_bar(&mut self, ctx: &Context) {
        use Action::*;
        egui::TopBottomPanel::top("title")
            .exact_height(35.)
            .frame(Frame::new().fill(PANEL).inner_margin(5))
            .show(ctx, |ui| {
                ui.add_enabled_ui(!self.blocked(), |ui| {
                    ui.horizontal_centered(|ui| {
                        ui.spacing_mut().item_spacing.x = 2.;
                        ui.colored_label(ACCENT, RichText::new("vrs").strong());
                        for (label, actions) in [
                            ("Archivo", &[New, Open, Folder, Save, SaveAs, Close][..]),
                            ("Editar", &[Undo, Redo, All, SearchFile, SearchProject]),
                            (
                                "Ver",
                                &[
                                    Palette,
                                    Panel,
                                    Bottom,
                                    Split,
                                    Extensions,
                                    ImportExtension,
                                    Server,
                                ],
                            ),
                            (
                                "Ir",
                                &[
                                    QuickOpen, GoLine, Definition, GroupOne, GroupTwo, Next,
                                    Previous,
                                ],
                            ),
                        ] {
                            ui.menu_button(label, |ui| {
                                for &action in actions {
                                    if ui.button(action.hint()).clicked() {
                                        ui.close_menu();
                                        self.dispatch(ctx, action);
                                    }
                                }
                            });
                        }
                        let width = (ui.available_width() - 112.).clamp(80., 500.);
                        ui.add_space(
                            (ui.available_width() - width - ui.cursor().left()).max(0.) / 2.,
                        );
                        let project = self
                            .tree
                            .project
                            .root()
                            .and_then(|p| p.file_name())
                            .and_then(|n| n.to_str())
                            .unwrap_or("Buscar archivos");
                        if ui
                            .add_sized(
                                [width, 23.],
                                egui::Button::new(project)
                                    .truncate()
                                    .fill(Color32::from_gray(38))
                                    .stroke(Stroke::new(1_f32, Color32::from_gray(65))),
                            )
                            .on_hover_text(QuickOpen.hint())
                            .clicked()
                        {
                            self.dispatch(ctx, QuickOpen);
                        }
                        ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                            if ui.button("Dividir").on_hover_text(Split.hint()).clicked() {
                                self.dispatch(ctx, Split);
                            }
                            if ui.button("Panel").on_hover_text(Bottom.hint()).clicked() {
                                self.dispatch(ctx, Bottom);
                            }
                        });
                    });
                });
            });
    }
    pub fn activity_bar(&mut self, ctx: &Context) {
        egui::SidePanel::left("activity")
            .resizable(false)
            .exact_width(48.)
            .frame(Frame::new().fill(PANEL))
            .show(ctx, |ui| {
                ui.add_enabled_ui(!self.blocked(), |ui| {
                    ui.spacing_mut().item_spacing.y = 0.;
                    for (action, selected) in [
                        (Action::Panel, self.tree.visible && !self.search.visible),
                        (Action::SearchProject, self.search.visible),
                        (Action::Extensions, self.extensions.visible),
                    ] {
                        if activity(ui, action, selected) {
                            self.dispatch(ctx, action);
                        }
                    }
                });
            });
    }
    pub fn bottom_panel(&mut self, ctx: &Context) {
        if !self.bottom {
            return;
        }
        egui::TopBottomPanel::bottom("output")
            .resizable(true)
            .default_height(240.)
            .frame(Frame::new().fill(PANEL).inner_margin(8))
            .show(ctx, |ui| {
                ui.add_enabled_ui(!self.blocked(), |ui| {
                    ui.horizontal(|ui| {
                        ui.label(RichText::new("SALIDA").underline().small());
                        if ui
                            .button(self.server_label())
                            .on_hover_text(Action::Server.hint())
                            .clicked()
                        {
                            self.dispatch(ctx, Action::Server);
                        }
                        ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
                            if ui.button("×").clicked() {
                                self.bottom = false;
                            }
                        });
                    });
                    ui.separator();
                    if !self.message.is_empty() {
                        ui.monospace(&self.message);
                    }
                    if let Some(path) = self.tabs.current().path() {
                        ui.monospace(path.display().to_string());
                    }
                });
            });
    }
}
