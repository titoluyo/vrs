//! Orden visible, historial de activación y vista previa de un solo grupo.
use crate::{DocumentId, GroupId, ViewId};

pub struct Group {
    id: GroupId,
    order: Vec<ViewId>,
    recent: Vec<ViewId>,
    preview: Option<ViewId>,
}

impl Group {
    pub(super) fn new(first: ViewId) -> Self {
        Self {
            id: first.group,
            order: vec![first],
            recent: vec![first],
            preview: None,
        }
    }

    pub fn id(&self) -> GroupId {
        self.id
    }
    pub fn order(&self) -> &[ViewId] {
        &self.order
    }
    pub fn recent(&self) -> &[ViewId] {
        &self.recent
    }
    pub fn preview(&self) -> Option<ViewId> {
        self.preview
    }

    /// El registro retira el grupo al cerrar su última vista.
    pub fn current(&self) -> ViewId {
        self.recent[0]
    }

    pub fn find(&self, doc: DocumentId) -> Option<ViewId> {
        self.order.iter().copied().find(|v| v.document == doc)
    }

    /// Recorrer el selector no modifica los recientes. Solo se confirma al enfocar.
    pub fn cycle(&self, from: Option<ViewId>, delta: isize) -> ViewId {
        let start = from
            .and_then(|v| self.recent.iter().position(|&item| item == v))
            .unwrap_or_default();
        let offset = delta.rem_euclid(self.recent.len() as isize) as usize;
        self.recent[(start + offset) % self.recent.len()]
    }

    pub(super) fn activate(&mut self, view: ViewId) {
        self.recent.retain(|&item| item != view);
        self.recent.insert(0, view);
    }

    pub(super) fn insert(&mut self, view: ViewId, preview: bool) -> Option<ViewId> {
        // Insertar a la derecha antes de retirar la vista previa. Así, si
        // estaba activa, la nueva ocupa su lugar. Si estaba a la izquierda,
        // las dos pestañas vecinas se desplazan juntas al retirarla.
        let active = self.current();
        let next = self
            .order
            .iter()
            .rposition(|&item| item == active)
            .map_or(self.order.len(), |i| i + 1);
        self.order.insert(next, view);
        let replaced = self.preview.filter(|_| preview);
        if let Some(old) = replaced {
            self.remove(old);
        }
        if preview {
            self.preview = Some(view);
        }
        self.activate(view);
        replaced
    }

    pub(super) fn pin(&mut self, view: ViewId) {
        if self.preview == Some(view) {
            self.preview = None;
        }
    }

    pub(super) fn remove(&mut self, view: ViewId) {
        self.order.retain(|&item| item != view);
        self.recent.retain(|&item| item != view);
        self.pin(view);
    }
}
