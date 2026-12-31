//! Los índices de Qt solo identifican filas de una consulta concreta.
//! El servicio conserva las rutas nativas y valida las posiciones al navegar.
use super::{Error, Session, ffi};
use std::{borrow::Cow, path::Path};
use vrs_app::Opened;
use vrs_commands::{Focus, Resolution};
use vrs_services::search::{Search, Source, Status};
use vrs_workspace::OpenMode;

#[derive(Default)]
pub(super) struct Finder {
    service: Search,
    generation: u64,
    pub(super) open: bool,
}

fn relative<'a>(path: &'a Path, root: Option<&Path>) -> Cow<'a, str> {
    root.and_then(|dir| path.strip_prefix(dir).ok())
        .unwrap_or(path)
        .to_string_lossy()
}

impl Session {
    pub(super) fn search_key(&mut self, input: ffi::Input) -> Result<ffi::Directive, Error> {
        self.ready()?;
        match self.resolver.press(
            Focus::SearchField,
            input.stroke(),
            std::time::Instant::now(),
            1,
        ) {
            Resolution::Dispatch(action) => self.dispatch(action),
            Resolution::CloseSearch => Ok(ffi::Task::CloseSearch.into()),
            _ => Ok(ffi::Task::Ignored.into()),
        }
    }

    pub(super) fn stop_search(&mut self, close: bool) {
        if close {
            self.finder.service.clear();
            self.finder.open = false;
            self.finder.generation += 1;
        } else {
            self.finder.service.cancel();
        }
    }

    pub(super) fn search(&mut self, query: &str, project: bool) -> Result<u64, Error> {
        self.ready()?;
        self.stop_search(true);
        self.finder.open = true;
        if !query.is_empty() {
            let dir = if project {
                Some(self.navigation.root().ok_or(Error::NoProject)?)
            } else {
                None
            };
            self.finder.service.start(query, dir, &self.tabs)?;
        }
        Ok(self.finder.generation)
    }

    pub(super) fn search_update(
        &mut self,
        generation: u64,
        first: usize,
    ) -> Result<ffi::SearchUpdate, Error> {
        let service = &mut self.finder.service;
        if generation != self.finder.generation || first > service.hits().len() {
            return Err(vrs_app::Error::Stale.into());
        }
        service.poll();
        let service = &self.finder.service;
        let status = match service.status() {
            Status::Idle => String::new(),
            Status::Running => "Buscando…".into(),
            Status::Cancelled => "Cancelada".into(),
            Status::Limit => "Límite alcanzado".into(),
            Status::Finished { skipped: 0 } => "Completada".into(),
            Status::Finished { skipped } => format!("{skipped} omitidos"),
            Status::Interrupted => "Búsqueda interrumpida".into(),
        };
        let root = self.navigation.root();
        let rows = service
            .hits()
            .iter()
            .skip(first)
            .map(|hit| {
                let label = match hit.source() {
                    Source::File(path) => relative(path, root),
                    Source::Tab(id, _) => self
                        .tabs
                        .editor(*id)
                        .and_then(|e| e.path())
                        .map(|p| relative(p, root))
                        .unwrap_or_else(|| self.untitled(*id).into()),
                };
                format!("{label} · {}    {}", hit.row() + 1, hit.preview())
            })
            .collect();
        Ok(ffi::SearchUpdate {
            rows,
            status,
            pending: service.running(),
        })
    }

    pub(super) fn search_hit(
        &mut self,
        generation: u64,
        row: usize,
    ) -> Result<ffi::Directive, Error> {
        self.ready()?;
        if generation != self.finder.generation {
            return Err(vrs_app::Error::Stale.into());
        }
        let service = &self.finder.service;
        let hit = service.hits().get(row).ok_or(vrs_app::Error::Stale)?;
        match hit.source() {
            Source::Tab(id, revision) => {
                if !self
                    .tabs
                    .editor(*id)
                    .is_some_and(|e| e.revision() == *revision)
                {
                    return Err(Error::StaleHit);
                }
                if self.tabs.active().document() != *id {
                    self.tabs.show_document(*id, OpenMode::Permanent)?;
                }
            }
            Source::File(path) => {
                if !matches!(
                    self.documents
                        .open(&mut self.tabs, path.to_path_buf(), OpenMode::Permanent)?,
                    Opened::File(_)
                ) {
                    return Err(Error::Folder);
                }
            }
        }
        self.tabs
            .select(service.selection(row, &self.tabs).ok_or(Error::StaleHit)?)?;
        Ok(ffi::Task::Reveal.into())
    }
}
