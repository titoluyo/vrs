use crate::Key;

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum ListKind {
    Picker,
    Completion,
}

#[derive(Default)]
pub struct ListSelection(usize);

#[derive(Default, Debug, PartialEq, Eq)]
pub struct ListUpdate {
    chosen: Option<usize>,
    cancelled: bool,
    reveal: bool,
}

impl ListUpdate {
    pub fn chosen(&self) -> Option<usize> {
        self.chosen
    }
    pub fn cancelled(&self) -> bool {
        self.cancelled
    }
    pub fn reveal(&self) -> bool {
        self.reveal
    }
}

impl ListSelection {
    pub fn index(&self) -> usize {
        self.0
    }

    /// Aplica las teclas al resultado del filtro actual, incluso si está vacío.
    pub fn update(
        &mut self,
        kind: ListKind,
        count: usize,
        changed: bool,
        keys: impl IntoIterator<Item = Key>,
    ) -> ListUpdate {
        let mut result = ListUpdate::default();
        if changed || self.0 >= count {
            self.0 = 0;
            result.reveal = true;
        }
        for key in keys {
            match key {
                Key::Escape => {
                    result.cancelled = true;
                    break;
                }
                _ if count == 0 => continue,
                Key::ArrowUp => self.0 = self.0.checked_sub(1).unwrap_or(count - 1),
                Key::ArrowDown => self.0 = (self.0 + 1) % count,
                Key::Enter | Key::Tab if key == Key::Enter || kind == ListKind::Completion => {
                    result.chosen = Some(self.0);
                    break;
                }
                _ => continue,
            }
            result.reveal = true;
        }
        result
    }
}
