#![forbid(unsafe_code)]
//! Registro de una sesión. Cada ruta canónica tiene un editor compartido.
//! Las identidades solo son válidas en la sesión que las emitió.
mod group;
mod recent;
mod view;
pub use group::Group;
use std::{collections::BTreeMap, path::Path};
pub use view::View;
use vrs_editor::{Command, Editor, Selection};

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq, Ord, PartialOrd)]
pub struct DocumentId(usize);

impl std::fmt::Display for DocumentId {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        self.0.fmt(f)
    }
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct GroupId(usize);

impl GroupId {
    pub fn token(self) -> usize {
        self.0
    }
}

/// Reabrir el mismo documento en el mismo grupo crea una vista distinta.
#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
pub struct ViewId {
    group: GroupId,
    document: DocumentId,
    serial: usize,
}

impl ViewId {
    /// Identidad opaca para adaptadores. Nunca se reutiliza dentro de una sesión.
    pub fn token(self) -> usize {
        self.serial
    }

    pub fn document(self) -> DocumentId {
        self.document
    }
    pub fn group(self) -> GroupId {
        self.group
    }
}

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("Ese archivo ya está abierto en otra pestaña")]
    PathInUse,
    #[error("Documento cerrado")]
    Closed,
    #[error(transparent)]
    Edit(#[from] vrs_editor::Error),
    #[error(transparent)]
    Io(#[from] std::io::Error),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CloseStatus {
    Closed,
    NeedsConfirmation,
    Stale,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OpenMode {
    Permanent,
    Preview,
    /// Fijar en el grupo inmediato a la derecha, creándolo si falta.
    Beside,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TabScope {
    Group,
    Window,
}

pub struct Workspace {
    documents: BTreeMap<DocumentId, Editor>,
    untitled: BTreeMap<DocumentId, usize>,
    placeholder: Option<DocumentId>,
    recent: recent::RecentFiles,
    groups: Vec<Group>,
    focused: usize,
    next: usize,
    next_view: usize,
}

impl Default for Workspace {
    fn default() -> Self {
        let first = ViewId {
            group: GroupId(0),
            document: DocumentId(1),
            serial: 0,
        };
        let mut editor = Editor::default();
        editor.activate(first.serial);
        Self {
            documents: BTreeMap::from([(first.document, editor)]),
            untitled: BTreeMap::from([(first.document, 1)]),
            placeholder: Some(first.document),
            recent: recent::RecentFiles::default(),
            groups: vec![Group::new(first)],
            focused: 0,
            next: 2,
            next_view: 1,
        }
    }
}

impl Workspace {
    pub fn groups(&self) -> &[Group] {
        &self.groups
    }
    pub fn group(&self) -> &Group {
        &self.groups[self.focused]
    }
    pub fn active(&self) -> ViewId {
        self.group().current()
    }
    /// Rutas visitadas en cualquier grupo, incluidas las pestañas cerradas.
    /// El identificador se mantiene al quitar entradas vecinas.
    pub fn recent_files(&self) -> impl ExactSizeIterator<Item = (usize, &Path)> {
        self.recent.paths()
    }
    /// Retirar una ruta no cierra vistas ni toca el archivo.
    pub fn forget_recent(&mut self, path: &Path) -> bool {
        self.recent.forget(path)
    }
    pub fn documents(&self) -> impl ExactSizeIterator<Item = (DocumentId, &Editor)> {
        self.documents.iter().map(|(&id, editor)| (id, editor))
    }
    pub fn editor(&self, id: DocumentId) -> Option<&Editor> {
        self.documents.get(&id)
    }
    pub fn current(&self) -> &Editor {
        &self.documents[&self.active().document]
    }
    fn current_mut(&mut self) -> Result<&mut Editor, Error> {
        self.documents
            .get_mut(&self.active().document)
            .ok_or(Error::Closed)
    }
    pub fn view(&mut self, id: ViewId) -> Option<View<'_>> {
        let editor = self.documents.get_mut(&id.document)?;
        let selection = editor.selection_for(id.serial)?;
        Some(View { editor, selection })
    }

    pub fn select(&mut self, selection: Selection) -> Result<(), Error> {
        Ok(self.current_mut()?.select(selection)?)
    }

    pub fn execute(&mut self, command: Command) -> Result<(), Error> {
        let editor = self.current_mut()?;
        let revision = editor.revision();
        editor.execute(command)?;
        if revision != editor.revision() {
            self.pin_document(self.active().document);
        }
        Ok(())
    }

    fn pin_document(&mut self, doc: DocumentId) {
        for group in &mut self.groups {
            if let Some(view) = group.preview().filter(|v| v.document == doc) {
                group.pin(view);
            }
        }
    }

    pub fn pin(&mut self, view: ViewId) {
        if let Some(group) = self.groups.iter_mut().find(|g| g.id() == view.group) {
            group.pin(view);
        }
    }

    fn group_index(&self, view: ViewId) -> Option<usize> {
        self.groups
            .iter()
            .position(|g| g.id() == view.group && g.order().contains(&view))
    }

    /// Rechaza eventos atrasados sin modificar el foco ni los recientes.
    pub fn focus(&mut self, view: ViewId) -> bool {
        let Some(index) = self.group_index(view) else {
            return false;
        };
        let Some(editor) = self.documents.get_mut(&view.document) else {
            return false;
        };
        self.focused = index;
        self.groups[index].activate(view);
        editor.activate(view.serial);
        self.recent.visit(editor.path());
        true
    }

    /// El recorrido usa el orden visible. Solo activar el destino modifica el historial.
    pub fn next_editor(&mut self, scope: TabScope) {
        let order = self.group().order();
        let index = order.iter().position(|&view| view == self.active());
        let group = match scope {
            TabScope::Group => self.focused,
            TabScope::Window => (self.focused + 1) % self.groups.len(),
        };
        let next = index
            .and_then(|i| order.get(i + 1))
            .or_else(|| self.groups[group].order().first());
        if let Some(&view) = next
            && view != self.active()
        {
            self.focus(view);
        }
    }

    pub fn previous_editor(&mut self, scope: TabScope) {
        let order = self.group().order();
        let index = order.iter().position(|&view| view == self.active());
        let group = match scope {
            TabScope::Group => self.focused,
            TabScope::Window => self.focused.checked_sub(1).unwrap_or(self.groups.len() - 1),
        };
        let previous = index
            .and_then(|i| i.checked_sub(1))
            .and_then(|i| order.get(i))
            .or_else(|| self.groups[group].order().last());
        if let Some(&view) = previous
            && view != self.active()
        {
            self.focus(view);
        }
    }

    pub fn focus_group(&mut self, id: GroupId) -> bool {
        let view = self
            .groups
            .iter()
            .find(|g| g.id() == id)
            .map(Group::current);
        view.is_some_and(|v| self.focus(v))
    }

    /// El orden de apertura permite recorrer una sola vez los documentos
    /// modificados, incluso si tienen vistas en varios grupos.
    pub fn next_dirty(&self, after: Option<DocumentId>) -> Option<ViewId> {
        self.dirty_view(|id, _| after.is_none_or(|a| id > a))
    }

    /// Obtiene una vista por documento pendiente, incluso si se comparte entre grupos.
    pub fn dirty_view(&self, needs: impl Fn(DocumentId, u64) -> bool) -> Option<ViewId> {
        let (id, _) = self
            .documents()
            .find(|(id, e)| e.dirty() && needs(*id, e.revision()))?;
        // Al cancelar el cierre se conserva la vista desde la que se editó.
        let active = self.active();
        if active.document == id {
            return Some(active);
        }
        self.groups.iter().find_map(|group| group.find(id))
    }

    fn find(&self, canonical: &Path) -> Option<DocumentId> {
        self.documents()
            .find(|(_, e)| e.path() == Some(canonical))
            .map(|(id, _)| id)
    }

    /// El primer archivo sustituye solo el documento inicial intacto.
    pub fn initial_blank(&self) -> bool {
        self.groups.len() == 1
            && self.documents.len() == 1
            && self.placeholder == Some(self.active().document)
            && self.current().path().is_none()
            && !self.current().dirty()
            && self.current().document().history_bytes() == 0
    }

    pub fn open(&mut self, path: &Path, mode: OpenMode) -> Result<ViewId, Error> {
        let path = path.canonicalize()?;
        if let Some(id) = self.find(&path) {
            return self.show_document(id, mode);
        }
        if !path.is_file() {
            return Err(vrs_editor::Error::InvalidTarget.into());
        }
        let editor = Editor::open(path)?;
        let blank = mode != OpenMode::Beside && self.initial_blank();
        let old = self.active();
        let view = self.insert(editor, mode);
        if blank {
            self.groups[self.focused].remove(old);
            self.release(old);
        }
        Ok(view)
    }

    pub fn save(&mut self, path: &Path) -> Result<(), Error> {
        let full = vrs_editor::Document::save_path(path)?;
        if let Some(id) = self.find(&full)
            && id != self.active().document
        {
            return Err(Error::PathInUse);
        }
        self.current_mut()?.save(path)?;
        self.recent
            .visit(self.documents[&self.active().document].path());
        self.untitled.remove(&self.active().document);
        self.pin_document(self.active().document);
        Ok(())
    }

    /// El número visible se comparte entre vistas y es independiente de la identidad.
    pub fn untitled_number(&self, id: DocumentId) -> Option<usize> {
        self.untitled.get(&id).copied()
    }

    pub fn new_document(&mut self) -> ViewId {
        if self.initial_blank() {
            self.placeholder = None;
            return self.active();
        }
        // Entre N + 1 números siempre hay uno disponible. Los números altos
        // pueden quedar ocupados después de cerrar pestañas intermedias.
        let mut occupied = vec![false; self.untitled.len()];
        for number in self.untitled.values() {
            if let Some(slot) = occupied.get_mut(number - 1) {
                *slot = true;
            }
        }
        let number = 1 + occupied
            .iter()
            .position(|used| !used)
            .unwrap_or(occupied.len());
        let view = self.insert(Editor::default(), OpenMode::Permanent);
        self.untitled.insert(view.document, number);
        view
    }

    fn insert(&mut self, editor: Editor, mode: OpenMode) -> ViewId {
        let id = DocumentId(self.next);
        self.next += 1;
        self.documents.insert(id, editor);
        self.present(id, mode)
    }

    pub fn show_document(&mut self, id: DocumentId, mode: OpenMode) -> Result<ViewId, Error> {
        if !self.documents.contains_key(&id) {
            return Err(Error::Closed);
        }
        Ok(self.present(id, mode))
    }

    // El documento ya está registrado. Ninguna apertura fallida cambia el foco,
    // crea grupos ni sustituye la vista previa de origen.
    fn present(&mut self, id: DocumentId, mode: OpenMode) -> ViewId {
        if mode == OpenMode::Beside {
            if self.focused + 1 == self.groups.len() {
                return self.split_with(id);
            }
            self.focused += 1;
        }
        if let Some(view) = self.group().find(id) {
            self.focus(view);
            if mode != OpenMode::Preview {
                self.pin(view);
            }
            return view;
        }
        let view = self.allocate_view(id, self.group().id());
        self.attach(view, mode);
        self.focus(view);
        view
    }

    fn allocate_view(&mut self, document: DocumentId, group: GroupId) -> ViewId {
        let serial = self.next_view;
        self.next_view += 1;
        ViewId {
            group,
            document,
            serial,
        }
    }

    fn attach(&mut self, view: ViewId, mode: OpenMode) {
        let preview = mode == OpenMode::Preview && !self.documents[&view.document].dirty();
        if let Some(old) = self.groups[self.focused].insert(view, preview) {
            self.release(old);
        }
    }

    pub fn split(&mut self) -> ViewId {
        self.split_with(self.active().document)
    }

    fn split_with(&mut self, document: DocumentId) -> ViewId {
        let group = GroupId(self.next);
        self.next += 1;
        let view = self.allocate_view(document, group);
        self.groups.insert(self.focused + 1, Group::new(view));
        self.focus(view);
        view
    }

    fn shared(&self, view: ViewId) -> bool {
        self.groups
            .iter()
            .any(|g| g.id() != view.group && g.find(view.document).is_some())
    }

    pub fn needs_confirmation(&self) -> bool {
        self.requires_confirmation(self.active())
    }

    fn requires_confirmation(&self, view: ViewId) -> bool {
        self.documents[&view.document].dirty() && !self.shared(view)
    }

    /// Solo activa la vista de fondo cuando hay que confirmar el descarte.
    pub fn request_close(&mut self, view: ViewId) -> CloseStatus {
        let Some(index) = self.group_index(view) else {
            return CloseStatus::Stale;
        };
        if self.requires_confirmation(view) {
            self.focus(view);
            return CloseStatus::NeedsConfirmation;
        }
        self.remove_view(index, view);
        CloseStatus::Closed
    }

    fn release(&mut self, view: ViewId) {
        if !self.shared(view) {
            self.documents.remove(&view.document);
            self.untitled.remove(&view.document);
            if self.placeholder == Some(view.document) {
                self.placeholder = None;
            }
        } else if let Some(editor) = self.documents.get_mut(&view.document) {
            editor.detach(view.serial);
        }
    }

    /// El llamador ya confirmó el descarte si era la última vista con cambios.
    pub fn close_confirmed(&mut self) {
        self.remove_view(self.focused, self.active());
    }

    fn remove_view(&mut self, index: usize, old: ViewId) {
        let active = self.active();
        if self.groups.len() == 1 && self.group().order().len() == 1 {
            let blank = self.insert(Editor::default(), OpenMode::Permanent);
            self.placeholder = Some(blank.document);
            self.untitled.insert(blank.document, 1);
        }
        self.groups[index].remove(old);
        self.release(old);
        if self.groups[index].order().is_empty() {
            self.groups.remove(index);
            if index < self.focused {
                self.focused -= 1;
            } else {
                self.focused = self.focused.min(self.groups.len() - 1);
            }
        }
        if old == active {
            self.focus(self.active());
        }
    }
}
