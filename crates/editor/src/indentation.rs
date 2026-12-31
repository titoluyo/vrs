//! Preferencia detectada al abrir y modificable mediante comandos explícitos.
use crate::TabSize;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Indentation {
    pub size: TabSize,
    pub spaces: bool,
}

impl Indentation {
    pub(super) fn detect(text: &str) -> Self {
        // El muestreo no pide líneas al índice. También se limita una primera línea enorme.
        let limit = text.floor_char_boundary(text.len().min(64 * 1024));
        let sample = text.get(..limit).unwrap_or_default();
        let mut tabs = 0;
        let mut spaces = 0;
        let mut previous = 0usize;
        let mut votes = [0usize; 9];
        for line in sample
            .split_terminator(['\r', '\n'])
            .filter(|s| !s.is_empty())
            .take(1000)
        {
            let rest = line.trim_start_matches([' ', '\t']);
            if rest.is_empty() {
                continue;
            }
            let depth = line.len() - rest.len();
            if line.starts_with('\t') {
                tabs += 1;
                previous = 0;
            } else {
                if depth >= 2 {
                    spaces += 1;
                }
                if let Some(vote) = votes.get_mut(previous.abs_diff(depth)) {
                    *vote += 1;
                }
                previous = depth;
            }
        }
        let spaces = tabs <= spaces;
        let size = if spaces {
            // En un empate preferir el ancho habitual de cuatro.
            [TabSize::Eight, TabSize::Two, TabSize::Four]
                .into_iter()
                .max_by_key(|size| votes[size.width()])
                .unwrap_or_default()
        } else {
            TabSize::Four
        };
        Self { size, spaces }
    }

    pub(super) fn append_prefix(self, text: &mut String, column: usize) {
        let width = self.size.width();
        let tabs = if self.spaces { 0 } else { column / width };
        text.extend(std::iter::repeat_n('\t', tabs));
        text.extend(std::iter::repeat_n(' ', column - tabs * width));
    }

    pub(super) fn next_stop(self, column: usize) -> &'static str {
        if !self.spaces {
            return "\t";
        }
        let width = self.size.width();
        const SPACES: [&str; 8] = [
            " ", "  ", "   ", "    ", "     ", "      ", "       ", "        ",
        ];
        SPACES[width - column % width - 1]
    }
}
