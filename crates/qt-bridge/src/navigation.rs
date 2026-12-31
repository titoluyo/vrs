//! Identidad de filas y proyecciones para los controles de navegación de Qt.
use super::{Error, Session, ffi};
use std::path::{Path, PathBuf};
use vrs_app::{Intent, Opened, project::Project};
use vrs_workspace::{DocumentId, Error::Closed, Group, OpenMode, ViewId};

#[derive(Default, Clone, Copy)]
enum Cycle {
    #[default]
    Hidden,
    // Tras cerrar una fila no se debe abrir otra al soltar Control.
    Unselected,
    Highlight(ViewId),
}

#[derive(Default)]
pub(super) struct Navigation {
    project: Project,
    current: Option<PathBuf>,
    row: Option<usize>,
    generation: u64,
    cycle: Cycle,
}

impl Navigation {
    pub(super) fn root(&self) -> Option<&Path> {
        self.project.root()
    }
    fn replace(&mut self, project: Project) {
        self.project = project;
        self.current = None;
        self.row = None;
        self.generation += 1;
        self.cycle = Cycle::Hidden;
    }

    fn locate(&mut self) {
        self.row = self.current.as_ref().and_then(|path| {
            self.project
                .rows()
                .iter()
                .position(|(_, entry)| entry.path() == path)
        });
    }

    fn tree_changed(&mut self) {
        self.generation += 1;
        self.locate();
    }

    pub(super) fn cycling(&self) -> bool {
        !matches!(self.cycle, Cycle::Hidden)
    }

    pub(super) fn step(&mut self, group: &Group, forward: bool) {
        let delta = if forward { 1 } else { -1 };
        let next = match self.cycle {
            Cycle::Hidden => group.cycle(None, delta),
            Cycle::Highlight(view) => group.cycle(Some(view), delta),
            Cycle::Unselected if forward => group.current(),
            Cycle::Unselected => group.cycle(None, -1),
        };
        self.cycle = Cycle::Highlight(next);
    }
}

fn name(path: &Path) -> String {
    path.file_name()
        .unwrap_or(path.as_os_str())
        .to_string_lossy()
        .into_owned()
}

impl Session {
    pub(super) fn drop_paths(
        &mut self,
        token: usize,
        paths: Vec<String>,
    ) -> Result<ffi::DropResult, Error> {
        if self.picker.mode_active() || self.navigation.cycling() {
            return Err(vrs_app::Error::Busy.into());
        }
        let target = self.view(token).ok_or(Closed)?;
        let opened = self.documents.open_dropped(
            &mut self.tabs,
            target,
            paths.into_iter().map(Into::into),
        )?;
        let project = opened.project.is_some();
        if let Some(root) = opened.project {
            self.replace_project(root);
        } else if opened.files {
            self.cancel_input();
        }
        Ok(ffi::DropResult {
            files: opened.files,
            project,
            errors: opened.errors.into_iter().map(|e| e.to_string()).collect(),
        })
    }

    pub(super) fn open_project(&mut self, path: &str) -> Result<(), Error> {
        self.ready()?;
        self.replace_project(Project::open(Path::new(path))?);
        Ok(())
    }

    pub(super) fn replace_project(&mut self, project: Project) {
        self.language.stop();
        self.stop_search(true);
        self.cancel_input();
        self.navigation.replace(project);
    }

    pub(super) fn reload(&mut self) -> Result<(), Error> {
        self.ready()?;
        self.navigation.project.refresh()?;
        self.navigation.tree_changed();
        Ok(())
    }

    /// Una edición o un repintado no debe reabrir una carpeta plegada a mano.
    pub(super) fn tree_focus(&mut self) -> Result<ffi::TreeFocus, Error> {
        let nav = &mut self.navigation;
        let path = self
            .tabs
            .current()
            .path()
            .filter(|path| nav.root().is_some_and(|root| path.starts_with(root)));
        if nav.current.as_deref() != path {
            nav.current = path.map(Path::to_owned);
            nav.row = None;
            if let Some(path) = path {
                if nav.project.reveal(path)? {
                    nav.generation += 1;
                }
                nav.locate();
            }
        }
        Ok(ffi::TreeFocus {
            generation: nav.generation,
            selected: nav.row.is_some(),
            row: nav.row.unwrap_or_default(),
        })
    }

    pub(super) fn tree(&self) -> ffi::Tree {
        let project = &self.navigation.project;
        ffi::Tree {
            root: project.root().map(name).unwrap_or_default(),
            generation: self.navigation.generation,
            nodes: project
                .rows()
                .into_iter()
                .map(|(depth, entry)| ffi::Node {
                    depth,
                    name: name(entry.path()),
                    directory: entry.is_dir(),
                    expanded: project.expanded(entry.path()),
                })
                .collect(),
        }
    }

    pub(super) fn explore(
        &mut self,
        generation: u64,
        row: usize,
        permanent: bool,
    ) -> Result<ffi::Directive, Error> {
        self.ready()?;
        if self.navigation.generation != generation {
            return Err(vrs_app::Error::Stale.into());
        }
        // Solo el rótulo se convierte en texto. Para la apertura conservamos la ruta nativa.
        let project = &mut self.navigation.project;
        let (_, entry) = project
            .rows()
            .get(row)
            .copied()
            .ok_or(vrs_app::Error::Stale)?;
        let path = entry.path().to_owned();
        self.resolver.cancel();
        self.navigation.cycle = Cycle::Hidden;
        if entry.is_dir() {
            project.toggle(path)?;
            self.navigation.tree_changed();
            return Ok(ffi::Task::Project.into());
        }
        let mode = if permanent {
            OpenMode::Permanent
        } else {
            OpenMode::Preview
        };
        match self.documents.open(&mut self.tabs, path, mode)? {
            Opened::File(_) => Ok(ffi::Task::Refresh.into()),
            Opened::Folder(_) => Err(Error::Folder),
        }
    }

    pub(super) fn untitled(&self, id: DocumentId) -> String {
        self.tabs
            .untitled_number(id)
            .map(|number| format!("Untitled-{number}"))
            .unwrap_or_else(|| "Closed editor".into())
    }

    fn describe(&self, group: &Group, view: ViewId, selected: bool) -> Result<ffi::Tab, Error> {
        let editor = self.tabs.editor(view.document()).ok_or(Closed)?;
        let root = self.navigation.project.root();
        Ok(ffi::Tab {
            token: view.token(),
            detail: String::new(),
            name: editor
                .path()
                .map(name)
                .unwrap_or_else(|| self.untitled(view.document())),
            path: editor
                .path()
                .map(|p| {
                    root.and_then(|r| p.strip_prefix(r).ok())
                        .unwrap_or(p)
                        .to_string_lossy()
                        .into_owned()
                })
                .unwrap_or_default(),
            preview: group.preview() == Some(view),
            dirty: editor.dirty(),
            selected,
        })
    }

    pub(super) fn group_tabs(&self, group: usize) -> Result<Vec<ffi::Tab>, Error> {
        let g = self
            .tabs
            .groups()
            .iter()
            .find(|g| g.id().token() == group)
            .ok_or(Closed)?;
        let mut tabs = g
            .order()
            .iter()
            .map(|&v| self.describe(g, v, g.current() == v))
            .collect::<Result<Vec<_>, _>>()?;
        super::tab_labels::distinguish(&mut tabs);
        Ok(tabs)
    }

    pub(super) fn recent(&self) -> Result<Vec<ffi::Tab>, Error> {
        let candidate = match self.navigation.cycle {
            Cycle::Hidden => return Ok(Vec::new()),
            Cycle::Unselected => None,
            Cycle::Highlight(view) => Some(view),
        };
        let g = self.tabs.group();
        g.recent()
            .iter()
            .map(|&v| self.describe(g, v, candidate == Some(v)))
            .collect()
    }

    pub(super) fn tab(
        &mut self,
        token: usize,
        action: ffi::TabAction,
    ) -> Result<ffi::Directive, Error> {
        self.ready()?;
        let view = self
            .tabs
            .groups()
            .iter()
            .flat_map(|g| g.order())
            .copied()
            .find(|v| v.token() == token)
            .ok_or(Closed)?;
        if matches!(action, ffi::TabAction::CloseRecent) {
            let group = self.tabs.group();
            if !self.navigation.cycling() || !group.order().contains(&view) {
                return Err(vrs_app::Error::Stale.into());
            }
            let more = group.order().len() > 1;
            self.navigation.cycle = Cycle::Hidden;
            let result = self.request(Intent::CloseTab(view))?;
            if more && result.task == ffi::Task::Refresh {
                self.navigation.cycle = Cycle::Unselected;
            }
            return Ok(result);
        }
        self.navigation.cycle = Cycle::Hidden;
        self.resolver.cancel();
        match action {
            ffi::TabAction::Close => return self.request(Intent::CloseTab(view)),
            ffi::TabAction::Pin => self.tabs.pin(view),
            ffi::TabAction::Focus | ffi::TabAction::Split => {}
            _ => return Err(vrs_app::Error::InvalidReply.into()),
        }
        if !self.tabs.focus(view) {
            return Err(Closed.into());
        }
        if action == ffi::TabAction::Split {
            return self.dispatch(vrs_commands::Action::Split);
        }
        Ok(ffi::Task::Refresh.into())
    }

    pub(super) fn finish_cycle(&mut self, commit: bool) -> Result<bool, Error> {
        let cycle = self.navigation.cycle;
        if matches!(cycle, Cycle::Hidden) || (commit && matches!(cycle, Cycle::Unselected)) {
            return Ok(false);
        }
        self.navigation.cycle = Cycle::Hidden;
        if commit && let Cycle::Highlight(candidate) = cycle {
            self.ready()?;
            if !self.tabs.focus(candidate) {
                return Err(Closed.into());
            }
        }
        Ok(true)
    }
}
