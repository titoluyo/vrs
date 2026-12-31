//! La barra de estado muestra un único aviso. Mantener el último de la
//! mayor gravedad hasta entregarlo sin interferir con respuestas LSP.
use serde_json::Value;
use unicode_segmentation::UnicodeSegmentation;

#[derive(Default)]
pub(super) struct Pending(Option<(u64, String)>);

impl Pending {
    pub fn record(&mut self, params: &Value) {
        let (Some(kind), Some(message)) = (params["type"].as_u64(), params["message"].as_str())
        else {
            return;
        };
        let level = match kind {
            1 => "Error",
            2 => "Aviso",
            3 => "Información",
            _ => return,
        };
        if self
            .0
            .as_ref()
            .is_some_and(|(priority, _)| *priority < kind)
        {
            return;
        }
        let line = summary(message);
        if !line.is_empty() {
            self.0 = Some((kind, format!("rust-analyzer · {level} · {line}")));
        }
    }

    pub fn take(&mut self) -> Option<String> {
        self.0.take().map(|(_, text)| text)
    }

    pub fn pending(&self) -> bool {
        self.0.is_some()
    }
}

fn summary(message: &str) -> String {
    let mut text = String::new();
    let mut space = false;
    for part in message.graphemes(true) {
        if part.chars().any(|c| c.is_whitespace() || c.is_control()) {
            space = !text.is_empty();
            continue;
        }
        if text.len() + usize::from(space) + part.len() > 1024 {
            text.push('…');
            break;
        }
        if space {
            text.push(' ');
            space = false;
        }
        text.push_str(part);
    }
    text
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn status_text_fits_one_line_without_splitting_a_grapheme() {
        assert_eq!(summary(" \r\nproyecto\0\t東京\n "), "proyecto 東京");
        let prefix = "a".repeat(1020);
        assert_eq!(summary(&format!("{prefix}👩🏽‍💻")), format!("{prefix}…"));
    }
}
