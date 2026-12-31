//! Búsqueda por nombre para el acceso rápido. No se siguen enlaces.
mod location;
mod ranking;
pub use location::{Location, split_location};
pub use ranking::highlights;
use std::{
    borrow::Cow,
    io,
    path::{Path, PathBuf},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
        mpsc::{self, Receiver, TryRecvError},
    },
    thread,
};
use vrs_workspace::Workspace;

/// El identificador permanece estable entre lotes del mismo inventario,
/// incluso si dos rutas nativas producen la misma etiqueta UTF-8.
pub struct FileMatch<'a> {
    pub id: usize,
    pub path: &'a Path,
    pub label: Cow<'a, str>,
}

fn label<'a>(path: &'a Path, root: Option<&Path>) -> Cow<'a, str> {
    root.and_then(|dir| path.strip_prefix(dir).ok())
        .unwrap_or(path)
        .to_string_lossy()
}

/// La consulta vacía con historial no necesita iniciar un recorrido del disco.
pub fn recent<'a>(root: Option<&Path>, tabs: &'a Workspace) -> Vec<FileMatch<'a>> {
    tabs.recent_files()
        .map(|(id, path)| FileMatch {
            id,
            path,
            label: label(path, root),
        })
        .collect()
}

pub struct Files {
    // Prefijo ordenado de documentos abiertos seguido del recorrido del disco.
    // Los índices del filtro son estables mientras viva el selector.
    paths: Vec<PathBuf>,
    opened: usize,
    filter: ranking::Filter,
    root: Option<PathBuf>,
    incoming: Receiver<PathBuf>,
    stop: Arc<AtomicBool>,
}

impl Files {
    pub fn start(root: Option<&Path>, tabs: &Workspace) -> io::Result<Self> {
        let (tx, incoming) = mpsc::sync_channel(128);
        // El receptor desbloquea envíos pendientes. La señal permite salir incluso
        // al recorrer directorios que no contienen archivos.
        let stop = Arc::new(AtomicBool::new(false));
        if let Some(root) = root {
            let mut dirs = vec![root.to_owned()];
            let cancelled = Arc::clone(&stop);
            thread::Builder::new()
                .name("vrs-files".into())
                .spawn(move || {
                    while let Some(dir) = dirs.pop() {
                        if cancelled.load(Ordering::Relaxed) {
                            return;
                        }
                        let Ok(entries) = dir.read_dir() else {
                            continue;
                        };
                        for entry in entries {
                            if cancelled.load(Ordering::Relaxed) {
                                return;
                            }
                            let Ok(entry) = entry else {
                                continue;
                            };
                            let Ok(kind) = entry.file_type() else {
                                continue;
                            };
                            if kind.is_dir() && entry.file_name() != ".git" {
                                dirs.push(entry.path());
                            } else if kind.is_file() && tx.send(entry.path()).is_err() {
                                return;
                            }
                        }
                    }
                })?;
        }
        let mut paths: Vec<_> = tabs
            .documents()
            .filter_map(|(_, editor)| editor.path().map(Path::to_owned))
            .collect();
        paths.sort_unstable();
        paths.dedup();
        Ok(Self {
            opened: paths.len(),
            filter: ranking::Filter::default(),
            paths,
            root: root.map(Path::to_owned),
            incoming,
            stop,
        })
    }

    /// Devuelve true si pueden quedar más lotes.
    pub fn poll(&mut self) -> bool {
        let mut pending = true;
        for _ in 0..512 {
            match self.incoming.try_recv() {
                Ok(path) => {
                    // El recorrido sin enlaces visita cada ruta una vez. Solo
                    // puede repetir rutas que ya estaban abiertas al iniciarlo.
                    if self.paths[..self.opened].binary_search(&path).is_err() {
                        self.paths.push(path);
                    }
                }
                Err(TryRecvError::Disconnected) => {
                    pending = false;
                    break;
                }
                Err(TryRecvError::Empty) => break,
            }
        }
        pending
    }

    pub fn matches(&mut self, query: &str) -> Vec<FileMatch<'_>> {
        self.filter
            .matches(&self.paths, self.root.as_deref(), query)
    }
}

impl Drop for Files {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs,
        time::{Duration, Instant},
    };
    #[test]
    fn open_files_and_disk_paths_are_deduplicated() -> Result<(), Box<dyn std::error::Error>> {
        let dir = tempfile::tempdir()?;
        let root = dir.path().canonicalize()?;
        fs::create_dir(root.join(".git"))?;
        fs::write(root.join(".git/arbol🌍.txt"), "")?;
        let mut tabs = Workspace::default();
        tabs.save(&root.join("arbol🌍.txt"))?;
        let mut files = Files::start(Some(&root), &tabs)?;
        let start = Instant::now();
        while files.poll() {
            assert!(start.elapsed() < Duration::from_secs(5));
            thread::yield_now();
        }
        let hits = files.matches("ARBOL");
        assert_eq!(hits.len(), 1);
        assert_eq!(hits[0].label, "arbol🌍.txt");
        Ok(())
    }

    #[test]
    fn exact_name_in_last_batch_displaces_the_worst_match() -> io::Result<()> {
        let mut files = Files::start(None, &Workspace::default())?;
        files.paths = (0..150)
            .map(|i| PathBuf::from(format!("aa-{i:03}-scope.rs")))
            .collect();
        files.paths.push(PathBuf::from("scope.rs.bak"));
        let early = files.matches("scope.rs");
        assert_eq!(early[0].label, "scope.rs.bak");
        files.paths.push(PathBuf::from("tools").join("scope.rs"));
        let hits = files.matches("scope.rs");
        assert_eq!(hits.len(), 100);
        assert_eq!(hits[0].path, Path::new("tools").join("scope.rs"));
        let all = files.matches("");
        assert_eq!(all.len(), 100);
        assert_eq!(all[99].label, "aa-099-scope.rs");
        let hits = files.matches("SCOPE.RS");
        assert_eq!(hits.len(), 100);
        assert_eq!(hits[0].path, Path::new("tools").join("scope.rs"));
        assert_eq!(hits[1].label, "scope.rs.bak");
        assert_eq!(hits[99].label, "aa-097-scope.rs");
        Ok(())
    }

    #[test]
    fn abbreviations_consume_distinct_characters_and_return_native_paths() -> io::Result<()> {
        let mut files = Files::start(None, &Workspace::default())?;
        let src = Path::new("src");
        files.paths = vec![src.join("quick_open.rs"), src.join("cafe\u{301}-loader.rs")];
        for query in ["QOPRS", "src/qo", "sq", "scope.rs"] {
            let hits = files.matches(query);
            assert_eq!(hits.len(), 1);
            assert_eq!(hits[0].path, src.join("quick_open.rs"));
        }
        assert_eq!(
            files.matches("cldr")[0].path,
            src.join("cafe\u{301}-loader.rs")
        );
        for query in ["qq", "oq", "café"] {
            assert!(files.matches(query).is_empty());
        }
        Ok(())
    }

    #[test]
    fn marks_use_original_utf16_offsets_and_prefer_the_filename() {
        let path = |name: &str| Path::new("src").join(name).to_string_lossy().into_owned();
        assert_eq!(
            highlights(&path("quick_open.rs"), "scope.rs"),
            [0..1, 2..3, 10..13, 14..17]
        );
        assert_eq!(highlights(&path("scope.rs"), "scope.rs"), vec![4..12]);
        assert_eq!(highlights("🌍İd.txt", "id"), vec![2..4]);
        assert_eq!(highlights("a😀b", "😀b"), vec![1..4]);
        assert!(highlights("🌍", "qq").is_empty());
        assert!(highlights("test", "").is_empty());
    }
}
