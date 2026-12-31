use super::batch::Batch;
use std::{collections::LinkedList, mem::size_of, sync::Arc};

pub const DEFAULT_HISTORY_LIMIT: usize = 8 * 1024 * 1024;

// Una operación puede unir grafemas. Sus límites UTF-8 siguen siendo reversibles.
pub(super) enum Change {
    Batch(Arc<Batch>),
    Single(Single),
}

pub(super) struct Single {
    pub byte: usize,
    pub direction: std::cmp::Ordering,
    pub removed: Box<str>,
    pub inserted: Box<str>,
}

impl Change {
    fn cost(removed: usize, inserted: usize) -> usize {
        size_of::<Self>() + 2 * size_of::<usize>() + removed + inserted
    }
    fn bytes(&self) -> usize {
        match self {
            Self::Single(c) => Self::cost(c.removed.len(), c.inserted.len()),
            Self::Batch(batch) => Self::cost(0, batch.cost()),
        }
    }
    fn single(&self) -> Option<(usize, &str, &str)> {
        match self {
            Self::Single(c) => Some((c.byte, &c.removed, &c.inserted)),
            Self::Batch(batch) => batch.single(),
        }
    }
}

// Cada expulsión libera el nodo y sus dos fragmentos sin retener capacidad.
pub(super) struct History {
    undo: LinkedList<Change>,
    redo: LinkedList<Change>,
    saved_depth: Option<usize>,
    used: usize,
    last_was_undo: bool,
    limit: usize,
}

impl Default for History {
    fn default() -> Self {
        Self {
            undo: LinkedList::new(),
            redo: LinkedList::new(),
            saved_depth: None,
            used: 0,
            last_was_undo: false,
            limit: DEFAULT_HISTORY_LIMIT,
        }
    }
}

impl History {
    pub fn mark_saved(&mut self) {
        self.saved_depth = Some(self.undo.len());
    }
    pub fn is_modified(&self) -> bool {
        self.saved_depth != Some(self.undo.len())
    }
    pub fn used(&self) -> usize {
        self.used
    }
    pub fn set_limit(&mut self, limit: usize) {
        self.limit = limit;
        self.trim(limit);
    }

    fn trim(&mut self, budget: usize) {
        while self.used > budget {
            if let Some(change) = self.undo.pop_front() {
                self.used -= change.bytes();
                self.saved_depth = self.saved_depth.and_then(|d| d.checked_sub(1));
            } else if let Some(change) = self.redo.pop_front() {
                self.used -= change.bytes();
                self.saved_depth = self.saved_depth.filter(|&d| d <= self.redo.len());
            } else {
                break;
            }
        }
    }

    pub fn record(
        &mut self,
        byte: usize,
        removed: &str,
        inserted: &str,
        direction: std::cmp::Ordering,
    ) {
        let cost = Change::cost(removed.len(), inserted.len());
        if self.reserve(cost) {
            self.undo.push_back(Change::Single(Single {
                byte,
                direction,
                removed: removed.into(),
                inserted: inserted.into(),
            }));
        }
    }
    pub fn push(&mut self, change: Change) {
        if self.reserve(change.bytes()) {
            self.undo.push_back(change);
        }
    }
    fn reserve(&mut self, cost: usize) -> bool {
        self.saved_depth = self.saved_depth.filter(|&d| d <= self.undo.len());
        while let Some(change) = self.redo.pop_back() {
            self.used -= change.bytes();
        }
        let Some(budget) = self.limit.checked_sub(cost) else {
            // Sin esta operación las inversas antiguas ya no serían válidas.
            self.undo.clear();
            self.used = 0;
            self.saved_depth = None;
            return false;
        };
        self.trim(budget);
        self.last_was_undo = false;
        self.used += cost;
        true
    }
    // Cada operación deja la entrada aplicada al final de una de las listas.
    // Al expulsarla se agota esa lista. Nunca se anuncia otra en su lugar.
    pub fn last(&self) -> Option<(usize, &str, &str)> {
        if self.last_was_undo {
            let (byte, removed, inserted) = self.redo.back()?.single()?;
            Some((byte, inserted, removed))
        } else {
            self.undo.back()?.single()
        }
    }

    pub fn undo(&mut self) -> Option<&Change> {
        self.redo.push_back(self.undo.pop_back()?);
        self.last_was_undo = true;
        self.redo.back()
    }
    pub fn redo(&mut self) -> Option<&Change> {
        self.undo.push_back(self.redo.pop_back()?);
        self.last_was_undo = false;
        self.undo.back()
    }
}
