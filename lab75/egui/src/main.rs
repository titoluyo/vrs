#![forbid(unsafe_code)]
use eframe::egui::{self, Align2, Color32, FontId, Key, Rect, pos2, vec2};
use lab_common::Scene;

struct View(Scene);

fn rgb(color: u32) -> Color32 {
    let [_, r, g, b] = color.to_be_bytes();
    Color32::from_rgb(r, g, b)
}

impl eframe::App for View {
    fn update(&mut self, ctx: &egui::Context, _: &mut eframe::Frame) {
        for (key, command) in [(Key::X, "x"), (Key::B, "b"), (Key::J, "j"), (Key::Z, "z")] {
            if ctx.input(|i| i.key_pressed(key))
                && let Err(error) = self.0.key(command)
            {
                eprintln!("{error}");
                ctx.send_viewport_cmd(egui::ViewportCommand::Close);
            }
        }
        let painter = ctx.layer_painter(egui::LayerId::background());
        for part in self.0.parts() {
            let [x, y, w, h] = part.bounds.map(|v| v as f32);
            painter.rect_filled(
                Rect::from_min_size(pos2(x, y), vec2(w, h)),
                0.,
                rgb(part.bg),
            );
            if !part.text.is_empty() {
                painter.text(
                    pos2(x, y + h / 2.),
                    Align2::LEFT_CENTER,
                    part.text,
                    if part.mono {
                        FontId::monospace(14.)
                    } else {
                        FontId::proportional(13.)
                    },
                    rgb(part.fg),
                );
            }
        }
    }
}

fn main() -> eframe::Result {
    eframe::run_native(
        "lab-egui",
        eframe::NativeOptions {
            viewport: egui::ViewportBuilder::default().with_inner_size([1280., 800.]),
            ..Default::default()
        },
        Box::new(|_| Ok(Box::new(View(Scene::open()?)))),
    )
}
