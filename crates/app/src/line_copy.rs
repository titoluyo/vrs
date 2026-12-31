//! Reconocer la última línea copiada aun si el sistema solo entrega texto.
//! La huella local no autoriza borrados ni conserva el contenido copiado.
use std::hash::{BuildHasher, RandomState};

#[derive(Default)]
pub struct LineCopy {
    hasher: RandomState,
    last: Option<u64>,
}

impl LineCopy {
    fn fingerprint(&self, text: &str) -> Option<u64> {
        let body = text
            .strip_suffix("\r\n")
            .or_else(|| text.strip_suffix(['\r', '\n']))?;
        (!body.contains(['\r', '\n'])).then(|| self.hasher.hash_one(body))
    }

    pub fn copied(&mut self, text: &str, whole_line: bool) {
        self.last = if whole_line {
            self.fingerprint(text)
        } else {
            None
        };
    }

    pub fn pasted(&mut self, text: &str, marker: Option<bool>) -> bool {
        let current = self.fingerprint(text);
        if marker == Some(false) || (marker.is_none() && current != self.last) {
            self.last = None;
        } else if marker == Some(true) {
            self.last = current;
        }
        self.last.is_some()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn external_text_invalidates_the_hint_even_if_the_old_value_returns() {
        let mut state = LineCopy::default();
        state.copied("uno\r\n", true);
        assert!(state.pasted("uno\n", None));
        assert!(!state.pasted("dos\n", None));
        assert!(!state.pasted("uno\r\n", None));
        assert!(state.pasted("uno\r\n", Some(true)));
        assert!(!state.pasted("uno\r\n", Some(false)));
        assert!(!state.pasted("a\nb\n", Some(true)));
        assert!(!state.pasted("a", Some(true)));
        assert!(state.pasted("\n", Some(true)));
        state.copied("\n", false);
        assert!(!state.pasted("\n", None));
    }
}
