//! Clasificación léxica incremental de Rust sin colores ni fuentes.
use crate::Editor;

#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
pub enum State {
    #[default]
    Code,
    Block(usize),
    String,
    Raw(usize),
}
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Token {
    Plain,
    Keyword,
    Comment,
    String,
    Number,
    Type,
}

fn keyword(word: &str) -> bool {
    matches!(
        word,
        "as" | "async"
            | "await"
            | "break"
            | "const"
            | "continue"
            | "crate"
            | "dyn"
            | "else"
            | "enum"
            | "extern"
            | "false"
            | "fn"
            | "for"
            | "if"
            | "impl"
            | "in"
            | "let"
            | "loop"
            | "match"
            | "mod"
            | "move"
            | "mut"
            | "pub"
            | "ref"
            | "return"
            | "self"
            | "Self"
            | "static"
            | "struct"
            | "super"
            | "trait"
            | "true"
            | "type"
            | "unsafe"
            | "use"
            | "where"
            | "while"
    )
}

fn scan<'a>(text: &'a str, mut state: State, mut emit: impl FnMut(&'a str, Token)) -> State {
    let mut chars = text.char_indices().peekable();
    while let Some((start, c)) = chars.next() {
        let kind = match state {
            State::Code if c == '/' && chars.next_if(|v| v.1 == '/').is_some() => {
                if let Some(rest) = text.get(start..) {
                    emit(rest, Token::Comment);
                }
                break;
            }
            State::Code if c == '/' && chars.next_if(|v| v.1 == '*').is_some() => {
                state = State::Block(1);
                Token::Comment
            }
            State::Block(mut level) => {
                if c == '/' && text.get(start..).is_some_and(|s| s.starts_with("/*")) {
                    chars.next();
                    level += 1;
                } else if c == '*' && text.get(start..).is_some_and(|s| s.starts_with("*/")) {
                    chars.next();
                    level -= 1;
                }
                state = if level == 0 {
                    State::Code
                } else {
                    State::Block(level)
                };
                Token::Comment
            }
            State::Code if c == '"' => {
                state = State::String;
                Token::String
            }
            State::String => {
                if c == '\\' {
                    chars.next();
                } else if c == '"' {
                    state = State::Code;
                }
                Token::String
            }
            State::Raw(n) => {
                if c == '"' && chars.clone().take(n).filter(|v| v.1 == '#').count() == n {
                    for _ in 0..n {
                        chars.next();
                    }
                    state = State::Code;
                }
                Token::String
            }
            State::Code if c == '\'' => {
                let mut probe = chars.clone();
                if probe.next().is_some_and(|v| v.1 == '\\') {
                    probe.next();
                }
                if probe.next().is_some_and(|v| v.1 == '\'') {
                    chars = probe;
                    Token::String
                } else {
                    Token::Plain
                }
            }
            State::Code if c.is_alphanumeric() || c == '_' => {
                while chars
                    .next_if(|v| v.1.is_alphanumeric() || v.1 == '_')
                    .is_some()
                {}
                let end = chars.peek().map_or(text.len(), |v| v.0);
                let word = text.get(start..end).unwrap_or_default();
                let mut probe = chars.clone();
                let hashes = probe.by_ref().take_while(|v| v.1 == '#').count();
                if matches!(word, "r" | "br" | "cr")
                    && text.get(end + hashes..).is_some_and(|s| s.starts_with('"'))
                {
                    chars = probe;
                    state = State::Raw(hashes);
                    Token::String
                } else if keyword(word) {
                    Token::Keyword
                } else if c.is_numeric() {
                    Token::Number
                } else if c.is_uppercase() {
                    Token::Type
                } else {
                    Token::Plain
                }
            }
            State::Code => Token::Plain,
        };
        let end = chars.peek().map_or(text.len(), |v| v.0);
        if let Some(token) = text.get(start..end) {
            emit(token, kind);
        }
    }
    state
}

pub fn spans(text: &str, state: Option<State>) -> Vec<(&str, Token)> {
    let Some(state) = state else {
        return vec![(text, Token::Plain)];
    };
    let mut parts = Vec::new();
    let mut start = 0;
    let mut end = 0;
    let mut previous = Token::Plain;
    scan(text, state, |token, kind| {
        if kind != previous {
            if start < end
                && let Some(s) = text.get(start..end)
            {
                parts.push((s, previous));
            }
            previous = kind;
            start = end;
        }
        end += token.len();
    });
    if let Some(s) = text.get(start..).filter(|s| !s.is_empty()) {
        parts.push((s, previous));
    }
    parts
}

impl Editor {
    pub fn rust(&self) -> bool {
        self.path()
            .and_then(|p| p.extension())
            .is_some_and(|ext| ext == "rs")
    }
    pub fn syntax(&self, row: usize) -> Option<State> {
        if !self.rust() {
            None
        } else if row == 0 {
            Some(State::Code)
        } else {
            self.states.get(row - 1).copied()
        }
    }
    /// Amplía por bloques el estado léxico hasta el inicio de la fila.
    /// Devuelve true si hace falta otro bloque para alcanzar esa fila.
    pub fn prepare_syntax(&mut self, row: usize) -> bool {
        if !self.rust() || self.states.len() >= row {
            return false;
        }
        let start = self.states.len();
        let mut state = self.states.last().copied().unwrap_or_default();
        let mut next = Vec::new();
        let mut bytes = 0;
        for (_, text) in self.visible_text(start..row.min(start + 512)) {
            state = scan(text, state, |_, _| {});
            next.push(state);
            bytes += text.len();
            if bytes >= 65536 {
                break;
            }
        }
        let progressed = !next.is_empty();
        self.states.extend(next);
        progressed && self.states.len() < row
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Command, Target};
    use vrs_core::{Document, Position};
    #[test]
    fn incremental_comments() -> Result<(), crate::Error> {
        let mut e = Editor::new(Document::new(
            "fn f() {}\r\n/* 🌍 /* */\nlet x = 1;\n*/".into(),
        ));
        let dir = tempfile::tempdir()?;
        e.save(&dir.path().join("test.rs"))?;
        assert!(!e.prepare_syntax(3));
        assert_eq!(e.syntax(2), Some(State::Block(1)));
        e.execute(Command::Move {
            target: Target::At(Position(10)),
            extend: false,
        })?;
        e.execute(Command::Insert("///".into()))?;
        assert_eq!(e.states.len(), 1);
        assert_eq!(e.revision(), 1);
        e.prepare_syntax(3);
        assert_eq!(e.syntax(2), Some(State::Code));
        e.execute(Command::Undo)?;
        e.prepare_syntax(3);
        assert_eq!(e.syntax(2), Some(State::Block(1)));
        Ok(())
    }
    #[test]
    fn preserves_unicode_and_multiline_raw_strings() {
        let text = "let s = r##\"🌍\"# //";
        assert_eq!(scan(text, State::Code, |_, _| {}), State::Raw(2));
        let pieces = spans("\"##; fn é() {}", Some(State::Raw(2)));
        assert!(pieces.contains(&("fn", Token::Keyword)));
        assert_eq!(
            pieces.iter().map(|p| p.0).collect::<String>(),
            "\"##; fn é() {}"
        );
        assert_eq!(scan("/* /* */ */", State::Code, |_, _| {}), State::Code);
    }
}
