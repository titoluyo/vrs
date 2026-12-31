//! Conversión de las claves declarativas a la paleta del editor.
use crate::view::{ACCENT, BG};
use eframe::egui::Color32;
use vrs_editor::syntax::Token;
use vrs_services::extensions::{Rgb, Theme};

#[derive(Clone, Copy)]
pub struct Colors {
    pub background: Color32,
    pub line: Color32,
    pub selection: Color32,
    pub cursor: Color32,
    pub gutter: Color32,
    plain_color: Rgb,
    keyword_color: Rgb,
    comment_color: Rgb,
    string_color: Rgb,
    number_color: Rgb,
    type_color: Rgb,
}
impl Default for Colors {
    fn default() -> Self {
        Self {
            background: BG,
            line: Color32::from_gray(35),
            selection: Color32::from_rgb(48, 77, 112),
            cursor: ACCENT,
            gutter: Color32::from_rgb(139, 153, 179),
            plain_color: [204, 204, 204],
            keyword_color: [202, 158, 245],
            comment_color: [131, 173, 139],
            string_color: [241, 188, 135],
            number_color: [112, 210, 207],
            type_color: [112, 210, 207],
        }
    }
}
impl Colors {
    pub fn token(&self, token: Token) -> Rgb {
        match token {
            Token::Plain => self.plain_color,
            Token::Keyword => self.keyword_color,
            Token::Comment => self.comment_color,
            Token::String => self.string_color,
            Token::Number => self.number_color,
            Token::Type => self.type_color,
        }
    }
    pub fn from_theme(theme: &Theme) -> Self {
        let mut colors = Self::default();
        for (key, &[r, g, b]) in &theme.colors {
            let color = Color32::from_rgb(r, g, b);
            match key.as_str() {
                "editor.background" => colors.background = color,
                "editor.lineHighlightBackground" => colors.line = color,
                "editor.selectionBackground" => colors.selection = color,
                "editorCursor.foreground" => colors.cursor = color,
                "editorLineNumber.foreground" => colors.gutter = color,
                "editor.foreground" => colors.plain_color = [r, g, b],
                "keyword" => colors.keyword_color = [r, g, b],
                "string" => colors.string_color = [r, g, b],
                "comment" => colors.comment_color = [r, g, b],
                "constant.numeric" => colors.number_color = [r, g, b],
                _ => {}
            }
        }
        colors
    }
}
