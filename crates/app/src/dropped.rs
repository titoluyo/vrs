//! Apertura de una lista de rutas en el grupo que recibe el arrastre.
use super::{Documents, Error, OpenMode, Opened, ViewId, Workspace, project::Project};
use std::path::PathBuf;

#[derive(Default)]
pub struct Dropped {
    pub project: Option<Project>,
    pub files: bool,
    pub errors: Vec<Error>,
}

impl Documents {
    /// Cada entrada conserva su resultado. La primera pestaña abierta queda
    /// activa y la última carpeta válida determina el proyecto de la ventana.
    pub fn open_dropped(
        &self,
        tabs: &mut Workspace,
        target: ViewId,
        paths: impl IntoIterator<Item = PathBuf>,
    ) -> Result<Dropped, Error> {
        self.ready()?;
        let previous = tabs.active();
        if !tabs.focus(target) {
            return Err(Error::Stale);
        }
        let mut first = None;
        let mut result = Dropped::default();
        for path in paths {
            match self.open(tabs, path, OpenMode::Permanent) {
                Ok(Opened::File(view)) => {
                    first.get_or_insert(view);
                }
                Ok(Opened::Folder(project)) => result.project = Some(project),
                Err(error) => result.errors.push(error),
            }
        }
        result.files = first.is_some();
        if !tabs.focus(first.unwrap_or(previous)) {
            return Err(Error::Stale);
        }
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn mixed_drop_opens_in_order_and_reuses_dirty_files() -> Result<(), Box<dyn std::error::Error>>
    {
        let folder = tempfile::tempdir()?;
        let a = folder.path().join("á 東京.txt");
        let b = folder.path().join("b.txt");
        let bad = folder.path().join("bad.txt");
        fs::write(&a, "base")?;
        fs::write(&b, "dos")?;
        fs::write(&bad, [0xff])?;
        let mut tabs = Workspace::default();
        let docs = Documents::default();
        let blank = tabs.active();
        let result = docs.open_dropped(&mut tabs, blank, [bad, a.to_owned(), b])?;
        assert_eq!(result.errors.len(), 1);
        assert!(result.files);
        assert_eq!(tabs.group().order().len(), 2);
        let active = tabs.active();
        assert_eq!(tabs.group().order().first(), Some(&active));
        tabs.execute(vrs_editor::Command::Insert("x".into()))?;
        let result =
            docs.open_dropped(&mut tabs, active, [a.to_owned(), folder.path().to_owned()])?;
        assert!(result.errors.is_empty() && result.project.is_some());
        assert_eq!(tabs.active(), active);
        assert_eq!(tabs.group().order().len(), 2);
        assert_eq!(tabs.current().document().text(), "xbase");
        assert_eq!(fs::read_to_string(a)?, "base");
        assert!(matches!(
            docs.open_dropped(&mut tabs, blank, []),
            Err(Error::Stale)
        ));
        Ok(())
    }
}
