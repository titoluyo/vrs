use eframe::egui::{
    self, Align2, Color32, FontId, Rect, Sense, Stroke, Ui, Vec2, pos2, text::CCursor, vec2,
};
use unicode_segmentation::UnicodeSegmentation;
use vrs_editor::{Command, Position, Selection, Target};

pub const BG: Color32 = Color32::from_gray(31);
pub const PANEL: Color32 = Color32::from_gray(24);
pub const ACCENT: Color32 = Color32::from_rgb(75, 163, 255);
const ROW: f32 = 19.;
const GUTTER: f32 = 76.;

#[derive(Default)]
pub struct View {
    pub reveal: bool,
    pub colors: crate::colors::Colors,
    pub page: usize,
    viewport: Viewport,
    shaper: crate::shaping::Shaper,
}
#[derive(Default, Clone)]
struct Viewport {
    top: usize,
    width: f32,
    dragging: bool,
}

// egui coloca el cursor en escalares Unicode. Las operaciones públicas de vrs
// solo usan grafemas. El vector guarda los límites de una única línea visible.
fn boundaries(text: &str) -> Vec<usize> {
    let mut chars = 0;
    std::iter::once(0)
        .chain(text.graphemes(true).map(|g| {
            chars += g.chars().count();
            chars
        }))
        .collect()
}

impl View {
    pub fn theme(&mut self, theme: Option<&vrs_services::extensions::Theme>) {
        self.colors = theme
            .map(crate::colors::Colors::from_theme)
            .unwrap_or_default();
        self.shaper.invalidate_colors();
    }
    pub fn switch(&mut self) {
        self.reveal = false;
    }
    pub fn show(
        &mut self,
        ui: &mut Ui,
        view: &mut vrs_workspace::View<'_>,
        preedit: &str,
        active: bool,
        focused: bool,
    ) -> Option<Command> {
        let Selection { anchor, head } = view.selection();
        let row = view.row().ok()?;
        let mut command = None;
        let id = ui.id().with("viewport");
        self.viewport = ui
            .data_mut(|d| d.remove_temp::<Viewport>(id))
            .unwrap_or_default();
        let first_frame = self.viewport.width == 0.;
        self.page = (ui.available_height() / ROW).floor().max(1.) as usize;
        let mut scroll = egui::ScrollArea::both()
            .auto_shrink([false, false])
            .drag_to_scroll(false);
        if first_frame {
            scroll = scroll.scroll_offset(Vec2::ZERO);
        }
        if focused
            && self.reveal
            && (row < self.viewport.top || row >= self.viewport.top + self.page)
        {
            scroll = scroll.vertical_scroll_offset(row.saturating_sub(self.page / 2) as f32 * ROW);
        }
        let count = view.indexed_lines();
        ui.spacing_mut().item_spacing = Vec2::ZERO;
        let font = FontId::monospace(14.);
        let mut caret = None;
        self.shaper.begin(ui.ctx().pixels_per_point());
        let output = scroll.show_rows(ui, ROW, count, |ui, rows| {
            if view.prepare_syntax(rows.end.min(count).saturating_sub(1)) {
                ui.ctx().request_repaint();
            }
            self.viewport.top = rows.start;
            let clip = ui.clip_rect();
            let pointer = ui.input(|i| {
                if i.pointer.primary_pressed() {
                    i.pointer.press_origin().or(i.pointer.interact_pos())
                } else {
                    i.pointer.interact_pos()
                }
            });
            if !ui.input(|i| i.pointer.primary_down() || i.pointer.primary_released()) {
                self.viewport.dragging = false;
            }
            let pressed = ui.input(|i| i.pointer.primary_pressed());
            let shift = ui.input(|i| i.modifiers.shift);
            let mut widest = ui.available_width();
            for (n, line) in view.visible_lines(rows) {
                let state = view.syntax(n);
                let shaped = self.shaper.layout(ui.ctx(), line.text, state, &self.colors);
                let fallback = shaped.is_none().then(|| {
                    let mut job = egui::text::LayoutJob::default();
                    for (part, token) in vrs_editor::syntax::spans(line.text, state) {
                        let [r, g, b] = self.colors.token(token);
                        job.append(
                            part,
                            0.,
                            egui::TextFormat::simple(font.clone(), Color32::from_rgb(r, g, b)),
                        );
                    }
                    ui.painter().layout_job(job)
                });
                let (size, positions) = if let Some(shaped) = shaped {
                    (
                        shaped.size,
                        std::borrow::Cow::Borrowed(shaped.stops.as_slice()),
                    )
                } else if let Some(galley) = &fallback {
                    let stops: Vec<_> = boundaries(line.text)
                        .into_iter()
                        .map(|c| galley.pos_from_ccursor(CCursor::new(c)).left())
                        .collect();
                    (galley.size(), std::borrow::Cow::Owned(stops))
                } else {
                    continue;
                };
                let len = positions.len() - 1;
                widest = widest.max(GUTTER + size.x + 32.);
                let (rect, response) = ui.allocate_exact_size(
                    vec2(widest.max(self.viewport.width), ROW),
                    Sense::click_and_drag(),
                );
                let origin = pos2(rect.left() + GUTTER, rect.center().y - size.y / 2.);
                let x = |column: usize| origin.x + positions[column.min(len)];
                let col = |p: Position| p.0.saturating_sub(line.start.0).min(len);
                let painter = ui.painter();
                if row == n {
                    painter.rect_filled(rect, 0., self.colors.line);
                    response
                        .widget_info(|| egui::WidgetInfo::text_edit(active, line.text, line.text));
                    painter.rect_filled(
                        Rect::from_min_size(rect.min, vec2(3., ROW)),
                        0.,
                        self.colors.cursor,
                    );
                }
                painter.text(
                    pos2(rect.left() + GUTTER - 20., rect.center().y),
                    Align2::RIGHT_CENTER,
                    n + 1,
                    FontId::monospace(13.),
                    if n == row {
                        self.colors.cursor
                    } else {
                        self.colors.gutter
                    },
                );
                let lo = anchor.min(head);
                let hi = anchor.max(head);
                if lo != hi && lo.0 <= line.start.0 + len && hi > line.start {
                    let extra = if hi.0 > line.start.0 + len { 9. } else { 0. };
                    painter.rect_filled(
                        Rect::from_two_pos(
                            pos2(x(col(lo)), rect.top()),
                            pos2(x(col(hi)) + extra, rect.bottom()),
                        ),
                        0.,
                        self.colors.selection,
                    );
                }
                if active && response.hovered() {
                    ui.ctx().set_cursor_icon(egui::CursorIcon::Text);
                }
                if active
                    && let Some(p) = pointer
                    && rect.contains(p)
                    && clip.contains(p)
                    && ((pressed && response.contains_pointer()) || self.viewport.dragging)
                {
                    let i = (0..=len)
                        .min_by(|&a, &b| (x(a) - p.x).abs().total_cmp(&(x(b) - p.x).abs()))
                        .unwrap_or(0);
                    command = Some(Command::Move {
                        target: Target::At(Position(line.start.0 + i)),
                        extend: shift || !pressed,
                    });
                    self.viewport.dragging = true;
                }
                if n == row && active && focused {
                    let r = Rect::from_min_size(
                        pos2(x(col(head)), rect.top() + 2.),
                        vec2(1.6, ROW - 4.),
                    );
                    if self.reveal {
                        ui.scroll_to_rect(r.expand(4.), None);
                    }
                    caret = Some(r);
                }
                if let Some(line) = shaped {
                    painter.image(
                        line.image.id(),
                        Rect::from_min_size(origin, size),
                        Rect::from_min_max(pos2(0., 0.), pos2(1., 1.)),
                        Color32::WHITE,
                    );
                } else if let Some(galley) = fallback {
                    painter.galley(origin, galley, Color32::WHITE);
                }
            }
            self.viewport.width = widest;
        });
        ui.data_mut(|d| d.insert_temp(id, std::mem::take(&mut self.viewport)));
        if focused {
            self.reveal = false;
        }
        if let Some(r) = caret
            && output.inner_rect.intersects(r)
        {
            let painter = ui.painter().with_clip_rect(output.inner_rect);
            painter.rect_filled(r, 0., self.colors.cursor);
            ui.output_mut(|o| {
                o.ime = Some(egui::output::IMEOutput {
                    rect: output.inner_rect,
                    cursor_rect: r,
                })
            });
            if !preedit.is_empty() {
                let galley = painter.layout_no_wrap(preedit.to_owned(), font, self.colors.cursor);
                let area = Rect::from_min_size(r.min, galley.size());
                painter.rect_filled(area, 0., self.colors.line);
                painter.galley(r.min, galley, self.colors.cursor);
                painter.line_segment(
                    [area.left_bottom(), area.right_bottom()],
                    Stroke::new(1.0_f32, self.colors.cursor),
                );
            }
        }
        command
    }
}
