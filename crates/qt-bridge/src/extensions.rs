//! Proyección del catálogo local. Los comandos declarados nunca se despachan.
use super::{
    Error, Session,
    ffi::{Directive, Resource, ResourceKind, Resources, Task},
};
use std::path::Path;
use vrs_services::extensions::{Catalog, ImportError, available, language};

#[derive(Default)]
pub(super) struct Extensions {
    pub(super) catalog: Catalog,
    pub(super) version: u64,
}

impl Extensions {
    pub(super) fn import(&mut self, path: &Path) -> Result<(), ImportError> {
        self.catalog.import(path)?;
        self.version += 1;
        Ok(())
    }
}

impl Session {
    pub(super) fn resources(&self) -> Resources {
        let catalog = &self.extensions.catalog;
        let lang = language(self.tabs.current());
        let mut entries = Vec::new();
        for (package, ext) in catalog.packages().iter().enumerate() {
            let mut notice = |label| {
                entries.push(Resource {
                    kind: ResourceKind::Notice,
                    label,
                    package,
                    index: 0,
                    selected: false,
                })
            };
            notice(ext.id.to_owned());
            if ext.executable {
                notice("Código de extensión desactivado".into());
            }
            for command in &ext.commands {
                notice(format!("Inactivo · {command}"));
            }
            for warning in &ext.warnings {
                notice(format!("Aviso · {warning}"));
            }
            for (index, theme) in ext.themes.iter().enumerate() {
                entries.push(Resource {
                    kind: ResourceKind::Theme,
                    label: format!("Tema · {}", theme.name),
                    package,
                    index,
                    selected: catalog.active() == Some((package, index)),
                });
            }
            for (index, snippet) in ext.snippets.iter().enumerate() {
                if available(snippet, lang) {
                    entries.push(Resource {
                        kind: ResourceKind::Snippet,
                        label: format!("{} · {}", snippet.prefixes.join(", "), snippet.name),
                        package,
                        index,
                        selected: false,
                    });
                }
            }
        }
        if catalog.active().is_some() {
            entries.push(Resource {
                kind: ResourceKind::DefaultTheme,
                label: "Restaurar tema de VRS".into(),
                package: 0,
                index: 0,
                selected: false,
            });
        }
        Resources {
            version: self.extensions.version,
            entries,
        }
    }

    pub(super) fn resource(
        &mut self,
        version: u64,
        kind: ResourceKind,
        package: usize,
        index: usize,
    ) -> Result<Directive, Error> {
        self.ready()?;
        if version != self.extensions.version {
            return Err(vrs_app::Error::Stale.into());
        }
        let catalog = &mut self.extensions.catalog;
        match kind {
            ResourceKind::Theme
                if catalog
                    .packages()
                    .get(package)
                    .and_then(|p| p.themes.get(index))
                    .is_some() =>
            {
                catalog.select_theme(Some((package, index)))
            }
            ResourceKind::DefaultTheme => catalog.select_theme(None),
            ResourceKind::Snippet if catalog.insert_snippet(&mut self.tabs, package, index)? => {
                return Ok(Task::Reveal.into());
            }
            _ => return Err(vrs_app::Error::InvalidReply.into()),
        }
        self.extensions.version += 1;
        Ok(Task::Refresh.into())
    }
}
