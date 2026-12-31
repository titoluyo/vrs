//! Composición de líneas Unicode con las fuentes del sistema. Solo conservamos
//! texturas de líneas visibles en los últimos dos fotogramas.
use cosmic_text::{Attrs, Buffer, Color, Family, FontSystem, Metrics, Shaping, SwashCache, Wrap};
use eframe::egui::{self, Color32, ColorImage, Context, TextureHandle, TextureOptions};
use std::collections::HashMap;
use unicode_segmentation::UnicodeSegmentation;

pub struct Shaped {
    pub image: TextureHandle,
    pub stops: Vec<f32>,
    pub size: egui::Vec2,
    used: bool,
    state: Option<vrs_editor::syntax::State>,
}

pub struct Shaper {
    fonts: Option<FontSystem>,
    glyphs: SwashCache,
    lines: HashMap<String, Shaped>,
    scale: f32,
    pixels: usize,
}

impl Default for Shaper {
    fn default() -> Self {
        Self {
            fonts: None,
            glyphs: SwashCache::new(),
            lines: HashMap::new(),
            scale: 1.,
            pixels: 0,
        }
    }
}

impl Shaper {
    pub fn begin(&mut self, scale: f32) {
        if self.scale != scale {
            self.lines.clear();
            self.scale = scale;
        }
        self.pixels = 0;
        self.lines.retain(|_, line| {
            let used = std::mem::take(&mut line.used);
            if used {
                self.pixels += line.image.size()[0] * line.image.size()[1];
            }
            used
        });
        if self.glyphs.image_cache.len() > 4096 {
            self.glyphs.image_cache.clear();
        }
    }

    pub fn invalidate_colors(&mut self) {
        self.lines.clear();
    }

    pub fn layout(
        &mut self,
        ctx: &Context,
        text: &str,
        state: Option<vrs_editor::syntax::State>,
        colors: &crate::colors::Colors,
    ) -> Option<&Shaped> {
        if text.is_empty() || text.len() > 8192 {
            return None;
        }
        if self.lines.get(text).is_none_or(|l| l.state != state) {
            let scale = self.scale;
            let fonts = self.fonts.get_or_insert_with(FontSystem::new);
            // Sin fuentes del sistema, cosmic-text no puede elegir una
            // fuente inicial. La vista usa las fuentes integradas de egui.
            fonts.db().faces().next()?;
            let mut buffer = Buffer::new(fonts, Metrics::new(14. * scale, 19. * scale));
            buffer.set_wrap(fonts, Wrap::None);
            buffer.set_rich_text(
                fonts,
                vrs_editor::syntax::spans(text, state)
                    .into_iter()
                    .map(|(s, token)| {
                        let [r, g, b] = colors.token(token);
                        (
                            s,
                            Attrs::new()
                                .family(Family::Monospace)
                                .color(Color::rgb(r, g, b)),
                        )
                    }),
                Attrs::new().family(Family::Monospace),
                Shaping::Advanced,
            );
            let run = buffer.layout_runs().next()?;
            let w = run.line_w.ceil() as usize + 2;
            let h = run.line_height.ceil() as usize;
            if w > ctx.input(|i| i.max_texture_side) || self.pixels + w * h > 4_000_000 {
                return None;
            }
            let mut starts: Vec<_> = text.grapheme_indices(true).map(|(i, _)| i).collect();
            starts.push(text.len());
            let mut stops = vec![0.; starts.len()];
            for glyph in run.glyphs {
                let lo = starts
                    .partition_point(|&b| b <= glyph.start)
                    .saturating_sub(1);
                let hi = starts.partition_point(|&b| b < glyph.end);
                if lo >= hi || hi >= stops.len() {
                    continue;
                }
                let (left, right) = if glyph.level.is_rtl() {
                    (glyph.x + glyph.w, glyph.x)
                } else {
                    (glyph.x, glyph.x + glyph.w)
                };
                // Repartir el avance de una ligadura entre sus grafemas.
                for (j, x) in stops[lo..=hi].iter_mut().enumerate() {
                    *x = (left + (right - left) * j as f32 / (hi - lo) as f32) / scale;
                }
            }
            let mut image = ColorImage::new([w, h], Color32::TRANSPARENT);
            buffer.draw(
                fonts,
                &mut self.glyphs,
                Color::rgb(221, 229, 244),
                |x, y, _, _, c| {
                    if x >= 0 && y >= 0 && (x as usize) < w && (y as usize) < h {
                        let (r, g, b, a) = c.as_rgba_tuple();
                        if a != 0 {
                            image[(x as usize, y as usize)] =
                                Color32::from_rgba_unmultiplied(r, g, b, a);
                        }
                    }
                },
            );
            self.pixels += w * h;
            let image = ctx.load_texture("línea", image, TextureOptions::LINEAR);
            self.lines.insert(
                text.to_owned(),
                Shaped {
                    image,
                    stops,
                    size: egui::vec2(w as f32, h as f32) / scale,
                    used: true,
                    state,
                },
            );
        }
        let line = self.lines.get_mut(text)?;
        line.used = true;
        Some(line)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use cosmic_text::fontdb::Database;

    #[test]
    fn empty_system_font_database_uses_the_view_fallback() {
        let mut shaper = Shaper {
            fonts: Some(FontSystem::new_with_locale_and_db(
                "es".into(),
                Database::new(),
            )),
            ..Shaper::default()
        };
        let ctx = Context::default();
        let colors = crate::colors::Colors::default();
        for text in ["café", "👩🏽‍💻a", "אבג. 🌍"] {
            assert!(shaper.layout(&ctx, text, None, &colors).is_none());
        }
        assert!(shaper.lines.is_empty());
    }
}
