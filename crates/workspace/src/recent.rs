//! Historial de rutas de la ventana. No retiene documentos ni sus búferes.
use std::path::{Path, PathBuf};

#[derive(Default)]
pub(super) struct RecentFiles {
    entries: Vec<(usize, PathBuf)>,
    next: usize,
}

impl RecentFiles {
    pub(super) fn visit(&mut self, path: Option<&Path>) {
        const LIMIT: usize = 100;
        let Some(path) = path else { return };
        if let Some(index) = self.entries.iter().position(|(_, entry)| entry == path) {
            self.entries[..=index].rotate_right(1);
        } else {
            self.entries.truncate(LIMIT - 1);
            self.entries.insert(0, (self.next, path.to_owned()));
            self.next += 1;
        }
    }

    pub(super) fn forget(&mut self, path: &Path) -> bool {
        let before = self.entries.len();
        self.entries.retain(|(_, entry)| entry != path);
        before != self.entries.len()
    }

    pub(super) fn paths(&self) -> impl ExactSizeIterator<Item = (usize, &Path)> {
        self.entries.iter().map(|(id, path)| (*id, path.as_path()))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn revisiting_the_oldest_path_preserves_it_on_eviction() {
        let mut files = RecentFiles::default();
        for i in 0..100 {
            files.visit(Some(Path::new(&format!("{i}.txt"))));
        }
        files.visit(Some(Path::new("0.txt")));
        files.visit(None);
        files.visit(Some(Path::new("nuevo.txt")));
        assert_eq!(files.paths().len(), 100);
        assert_eq!(files.paths().nth(1), Some((0, Path::new("0.txt"))));
        assert!(!files.paths().any(|(_, p)| p == Path::new("1.txt")));
    }
}
