//! Solo se proyectan colores RGB y rangos UTF-16 de las líneas visibles.
use super::{Session, ffi};
use vrs_editor::syntax::{self, Token};
use vrs_services::extensions::Theme;

fn swatch(theme: Option<&Theme>, key: &str) -> Option<u32> {
    theme
        .and_then(|t| t.colors.get(key))
        .map(|&[r, g, b]| u32::from_be_bytes([0, r, g, b]))
}

fn color(theme: Option<&Theme>, key: &str, fallback: u32) -> u32 {
    swatch(theme, key).unwrap_or(fallback)
}

impl Session {
    pub(super) fn colors(&self) -> ffi::Colors {
        let theme = self.extensions.catalog.theme();
        let background = color(theme, "editor.background", 0x1f1f1f);
        let line = swatch(theme, "editor.lineHighlightBackground");
        let selected_text = swatch(theme, "editor.selectionForeground");
        ffi::Colors {
            version: self.extensions.version,
            background,
            foreground: color(theme, "editor.foreground", 0xcccccc),
            gutter: color(theme, "editorLineNumber.foreground", 0x708090),
            active_gutter: color(theme, "editorLineNumber.activeForeground", 0xc6c6c6),
            line_background: line.unwrap_or(background),
            line_border: color(
                theme,
                "editor.lineHighlightBorder",
                line.unwrap_or(0x282828),
            ),
            cursor: color(theme, "editorCursor.foreground", 0xcccccc),
            selection: color(theme, "editor.selectionBackground", 0x264f78),
            inactive_selection: color(theme, "editor.inactiveSelectionBackground", 0x3a3d41),
            selection_foreground: selected_text.unwrap_or_default(),
            override_selection_foreground: selected_text.is_some(),
        }
    }

    pub(super) fn highlights(
        &mut self,
        token: usize,
        first: usize,
        count: usize,
    ) -> ffi::Highlights {
        let mut result = ffi::Highlights {
            pending: false,
            spans: Vec::new(),
        };
        let Some(view) = self.view(token) else {
            return result;
        };
        let Some(mut pane) = self.tabs.view(view) else {
            return result;
        };
        let end = first.saturating_add(count).min(pane.indexed_lines());
        if end <= first {
            return result;
        }
        result.pending = pane.prepare_syntax(end - 1);
        if result.pending {
            return result;
        }
        let theme = self.extensions.catalog.theme();
        for (row, text) in pane.visible_text(first..end) {
            let mut start = 0;
            for (part, token) in syntax::spans(text, pane.syntax(row)) {
                let length = part.encode_utf16().count();
                let rgb = match token {
                    Token::Keyword => color(theme, "keyword", 0x569cd6),
                    Token::Comment => color(theme, "comment", 0x6a9955),
                    Token::String => color(theme, "string", 0xce9178),
                    Token::Number => color(theme, "constant.numeric", 0xb5cea8),
                    Token::Type => 0x4ec9b0,
                    Token::Plain => {
                        start += length;
                        continue;
                    }
                };
                result.spans.push(ffi::Span {
                    row,
                    start,
                    length,
                    rgb,
                });
                start += length;
            }
        }
        result
    }
}
