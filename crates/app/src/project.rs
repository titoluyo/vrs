//! Exploración por demanda. Al cambiar de proyecto solo se sustituye el
//! árbol anterior después de haber leído la nueva raíz.
use std::{
    collections::BTreeMap,
    fs, io,
    path::{Component, Path, PathBuf},
};

#[derive(Debug, PartialEq, Eq)]
pub struct Entry {
    path: PathBuf,
    dir: bool,
}

impl Entry {
    pub fn path(&self) -> &Path {
        &self.path
    }
    pub fn is_dir(&self) -> bool {
        self.dir
    }
}

fn entries(path: &Path) -> io::Result<Vec<Entry>> {
    let mut items = Vec::new();
    for entry in fs::read_dir(path)? {
        let entry = entry?;
        let ty = entry.file_type()?;
        if ty.is_file() || ty.is_dir() {
            items.push(Entry {
                path: entry.path(),
                dir: ty.is_dir(),
            });
        }
    }
    items.sort_by(|a, b| b.dir.cmp(&a.dir).then(a.path.cmp(&b.path)));
    Ok(items)
}

#[derive(Debug, PartialEq, Eq, Default)]
pub struct Project {
    root: Option<PathBuf>,
    expanded: BTreeMap<PathBuf, Vec<Entry>>,
}

impl Project {
    pub fn open(path: &Path) -> io::Result<Self> {
        let root = path.canonicalize()?;
        let list = entries(&root)?;
        let expanded = BTreeMap::from([(root.to_owned(), list)]);
        Ok(Self {
            root: Some(root),
            expanded,
        })
    }

    pub fn root(&self) -> Option<&Path> {
        self.root.as_deref()
    }

    pub fn expanded(&self, path: &Path) -> bool {
        self.expanded.contains_key(path)
    }

    pub fn toggle(&mut self, path: PathBuf) -> io::Result<()> {
        if self.expanded.remove(&path).is_none() {
            let list = entries(&path)?;
            self.expanded.insert(path, list);
        }
        Ok(())
    }

    /// Muestra un archivo del editor bajo la raíz. Solo abre sus antecesores
    /// y publica las listas nuevas si llega hasta el archivo.
    pub fn reveal(&mut self, file: &Path) -> io::Result<bool> {
        let Some(root) = self.root() else {
            return Ok(false);
        };
        let Ok(relative) = file.strip_prefix(root) else {
            return Ok(false);
        };
        let mut pending = BTreeMap::new();
        let mut dir = root.to_owned();
        for component in relative.components() {
            let Component::Normal(name) = component else {
                return Ok(false);
            };
            let child = dir.join(name);
            let expected_dir = child != file;
            let matches = |entry: &Entry| entry.path == child && entry.dir == expected_dir;
            if !self
                .expanded
                .get(&dir)
                .is_some_and(|list| list.iter().any(matches))
            {
                // Un directorio de la instantánea anterior pudo convertirse en enlace.
                if dir.canonicalize()? != dir {
                    return Ok(false);
                }
                let items = entries(&dir)?;
                if !items.iter().any(matches) {
                    return Ok(false);
                }
                pending.insert(dir.to_owned(), items);
            }
            dir = child;
        }
        let changed = !pending.is_empty();
        self.expanded.extend(pending);
        Ok(changed)
    }

    pub fn refresh(&mut self) -> io::Result<()> {
        let mut updated = BTreeMap::new();
        for path in self.expanded.keys() {
            if self.root.as_ref() == Some(path) || path.symlink_metadata().is_ok_and(|m| m.is_dir())
            {
                updated.insert(path.to_owned(), entries(path)?);
            }
        }
        self.expanded = updated;
        Ok(())
    }
    pub fn rows(&self) -> Vec<(usize, &Entry)> {
        let Some(root) = self.root() else {
            return vec![];
        };
        let mut rows = Vec::new();
        let mut stack = Vec::new();
        if let Some(list) = self.expanded.get(root) {
            stack.extend(list.iter().rev().map(|item| (0, item)));
        }
        while let Some((depth, item)) = stack.pop() {
            rows.push((depth, item));
            if item.dir
                && let Some(list) = self.expanded.get(&item.path)
            {
                stack.extend(list.iter().rev().map(|child| (depth + 1, child)));
            }
        }
        rows
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn lazy_tree_tracks_expansion_and_refresh() -> io::Result<()> {
        let tmp = tempfile::tempdir()?;
        let root = tmp.path().canonicalize()?;
        let dir = root.join("código");
        fs::create_dir(&dir)?;
        fs::write(root.join("a"), "")?;
        fs::write(dir.join("uno"), "")?;
        let mut tree = Project::open(&root)?;
        assert_eq!(tree.rows().len(), 2);
        assert!(tree.rows()[0].1.dir);
        tree.toggle(dir.to_owned())?;
        assert_eq!(tree.rows().len(), 3);
        fs::write(dir.join("dos"), "")?;
        tree.refresh()?;
        assert_eq!(tree.rows().len(), 4);
        tree.toggle(dir)?;
        assert_eq!(tree.rows().len(), 2);
        Ok(())
    }

    #[test]
    fn reveal_adds_only_complete_branches_and_keeps_siblings() -> io::Result<()> {
        let tmp = tempfile::tempdir()?;
        let root = tmp.path().canonicalize()?;
        let sibling = root.join("other");
        fs::create_dir(&sibling)?;
        let mut tree = Project::open(&root)?;
        tree.toggle(sibling.to_owned())?;
        let branch = root.join("東京/src");
        fs::create_dir_all(&branch)?;
        let file = branch.join("ejemplo.rs");
        fs::write(&file, "fn main() {}")?;
        assert!(!tree.reveal(&branch.join("missing.rs"))?);
        assert!(!tree.reveal(&root.join("../outside"))?);
        let outside = tempfile::tempdir()?;
        assert!(!tree.reveal(outside.path())?);
        assert_eq!(tree.rows().len(), 1);
        assert!(tree.reveal(&file)?);
        assert!(tree.expanded(&sibling) && tree.expanded(&branch));
        assert_eq!(tree.rows().len(), 4);
        assert!(!tree.reveal(&file)?);
        let next = branch.join("nuevo.txt");
        fs::write(&next, "")?;
        assert!(tree.reveal(&next)?);
        assert_eq!(tree.rows().len(), 5);
        Ok(())
    }

    #[cfg(unix)]
    #[test]
    fn reveal_does_not_follow_a_replaced_folder() -> io::Result<()> {
        let tmp = tempfile::tempdir()?;
        let root = tmp.path().canonicalize()?;
        let dir = root.join("src");
        fs::create_dir(&dir)?;
        let mut tree = Project::open(&root)?;
        let outside = tempfile::tempdir()?;
        fs::write(outside.path().join("file"), "")?;
        fs::remove_dir(&dir)?;
        std::os::unix::fs::symlink(outside.path(), &dir)?;
        assert!(!tree.reveal(&dir.join("file"))?);
        assert!(!tree.expanded(&dir));
        Ok(())
    }
}
