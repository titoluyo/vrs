//! Cada consulta tiene un canal acotado propio. Al soltar el receptor también
//! se desbloquea un productor detenido por contrapresión.
use std::{
    collections::HashSet,
    fs::{self, File},
    io::{self, Read},
    path::{Path, PathBuf},
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
        mpsc::{self, Receiver, SyncSender, TryRecvError},
    },
    thread,
};
use vrs_editor::{Position, Selection};
use vrs_workspace::{DocumentId, Workspace};

const MAX_RESULTS: usize = 2000;
const MAX_FILE: usize = 32 * 1024 * 1024;

#[derive(Debug, Clone, PartialEq)]
pub enum Source {
    Tab(DocumentId, u64),
    // Una sola ruta inmutable para todas las coincidencias del archivo.
    File(Arc<Path>),
}

struct Snapshot {
    source: Source,
    text: String,
}
struct Job {
    query: String,
    root: Option<PathBuf>,
    snapshots: Vec<Snapshot>,
    // Los documentos modificados se consultan una sola vez con su texto actual.
    skip: HashSet<PathBuf>,
}

impl Job {
    fn capture(query: &str, root: Option<&Path>, tabs: &Workspace) -> Self {
        let mut snapshots = Vec::new();
        let mut skip = HashSet::new();
        for (id, editor) in tabs.documents() {
            if let Some(dir) = root {
                let Some(path) = editor.path() else {
                    continue;
                };
                if !path.starts_with(dir) || !editor.dirty() {
                    continue;
                }
                skip.insert(path.to_owned());
            } else if id != tabs.active().document() {
                continue;
            }
            // Copia inmutable para no bloquear la edición mientras trabaja el hilo.
            snapshots.push(Snapshot {
                source: Source::Tab(id, editor.revision()),
                text: editor.document().text().to_owned(),
            });
        }
        Self {
            query: query.to_owned(),
            root: root.map(Path::to_owned),
            snapshots,
            skip,
        }
    }
}

pub struct Hit {
    source: Source,
    row: usize,
    byte: usize,
    preview: String,
}

enum Update {
    Found(Hit),
    Finished(usize),
}

struct Worker {
    stop: Arc<AtomicBool>,
    sender: SyncSender<Update>,
    count: usize,
    skipped: usize,
}

impl Worker {
    fn done(&self) -> bool {
        self.count >= MAX_RESULTS || self.stop.load(Ordering::Relaxed)
    }

    fn scan(&mut self, source: Source, text: &str, query: &str) {
        let mut offset = 0;
        let mut rest = text;
        let mut row = 0;
        while !rest.is_empty() && !self.done() {
            let Some(line) = rest.split(['\r', '\n']).next() else {
                break;
            };
            for (column, _) in line.match_indices(query) {
                if self.done() {
                    return;
                }
                let start = line
                    .get(..column)
                    .and_then(|prefix| prefix.char_indices().rev().nth(19))
                    .map_or(0, |(i, _)| i);
                let Some(tail) = line.get(start..) else {
                    break;
                };
                let preview = tail.chars().take(90).collect();
                let hit = Hit {
                    source: source.clone(),
                    row,
                    byte: offset + column,
                    preview,
                };
                if self.sender.send(Update::Found(hit)).is_err() {
                    self.stop.store(true, Ordering::Relaxed);
                    return;
                }
                self.count += 1;
            }
            let Some(end) = rest.get(line.len()..) else {
                break;
            };
            let Some(next) = end
                .strip_prefix("\r\n")
                .or_else(|| end.strip_prefix(['\r', '\n']))
            else {
                break;
            };
            rest = next;
            offset = text.len() - rest.len();
            row += 1;
        }
    }

    fn file(&mut self, path: PathBuf, query: &str) -> io::Result<()> {
        let mut file = File::open(&path)?;
        if file.metadata()?.len() > MAX_FILE as u64 {
            self.skipped += 1;
            return Ok(());
        }
        let mut data = Vec::new();
        let mut chunk = [0; 32768];
        while !self.done() {
            let n = file.read(&mut chunk)?;
            if n == 0 {
                break;
            }
            if data.len() + n > MAX_FILE || chunk[..n].contains(&0) {
                self.skipped += 1;
                return Ok(());
            }
            data.extend_from_slice(&chunk[..n]);
        }
        if self.done() {
            return Ok(());
        }
        match std::str::from_utf8(&data) {
            Ok(text) => self.scan(Source::File(path.into()), text, query),
            Err(_) => self.skipped += 1,
        }
        Ok(())
    }

    fn run(mut self, job: Job) {
        for snapshot in job.snapshots {
            if self.done() {
                return;
            }
            self.scan(snapshot.source, &snapshot.text, &job.query);
        }
        let mut pending: Vec<_> = job.root.into_iter().collect();
        while let Some(dir) = pending.pop() {
            if self.done() {
                break;
            }
            let Ok(entries) = fs::read_dir(dir) else {
                self.skipped += 1;
                continue;
            };
            for entry in entries {
                if self.done() {
                    break;
                }
                let Ok(entry) = entry else {
                    self.skipped += 1;
                    continue;
                };
                let Ok(kind) = entry.file_type() else {
                    self.skipped += 1;
                    continue;
                };
                if kind.is_dir() {
                    if ![".git", "target", "node_modules"]
                        .iter()
                        .any(|name| entry.file_name() == *name)
                    {
                        pending.push(entry.path());
                    }
                } else if kind.is_file()
                    && !job.skip.contains(&entry.path())
                    && self.file(entry.path(), &job.query).is_err()
                {
                    self.skipped += 1;
                }
            }
        }
        if !self.done() && self.sender.send(Update::Finished(self.skipped)).is_err() {
            self.stop.store(true, Ordering::Relaxed);
        }
    }
}

struct Running {
    stop: Arc<AtomicBool>,
    receiver: Receiver<Update>,
}
impl Drop for Running {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

impl Hit {
    pub fn source(&self) -> &Source {
        &self.source
    }
    pub fn row(&self) -> usize {
        self.row
    }
    pub fn preview(&self) -> &str {
        &self.preview
    }
}

#[derive(Default, Debug, PartialEq, Eq)]
pub enum Status {
    #[default]
    Idle,
    Running,
    Cancelled,
    Limit,
    Finished {
        skipped: usize,
    },
    Interrupted,
}

#[derive(Default)]
pub struct Search {
    submitted: String,
    running: Option<Running>,
    hits: Vec<Hit>,
    status: Status,
}

impl Search {
    pub fn hits(&self) -> &[Hit] {
        &self.hits
    }
    pub fn status(&self) -> &Status {
        &self.status
    }
    pub fn running(&self) -> bool {
        self.running.is_some()
    }

    pub fn clear(&mut self) {
        self.running = None;
        self.status = Status::Idle;
        self.submitted.clear();
        self.hits.clear();
    }

    pub fn cancel(&mut self) {
        if self.running.take().is_some() {
            self.status = Status::Cancelled;
        }
    }

    /// Sin raíz se consulta el documento activo. Cada inicio reemplaza el canal anterior.
    pub fn start(&mut self, query: &str, root: Option<&Path>, tabs: &Workspace) -> io::Result<()> {
        self.clear();
        if query.is_empty() {
            return Ok(());
        }
        let job = Job::capture(query, root, tabs);
        let stop = Arc::new(AtomicBool::new(false));
        let (sender, receiver) = mpsc::sync_channel(64);
        let worker = Worker {
            sender,
            stop: Arc::clone(&stop),
            count: 0,
            skipped: 0,
        };

        thread::Builder::new()
            .name("vrs-search".into())
            .spawn(move || worker.run(job))?;
        self.submitted.push_str(query);
        self.running = Some(Running { stop, receiver });
        self.status = Status::Running;
        Ok(())
    }

    /// Validar el resultado sobre el documento abierto antes de seleccionar el texto.
    pub fn selection(&self, index: usize, tabs: &Workspace) -> Option<Selection> {
        let hit = self.hits.get(index)?;
        let editor = tabs.current();
        match &hit.source {
            Source::Tab(id, revision)
                if *id != tabs.active().document() || *revision != editor.revision() =>
            {
                return None;
            }
            Source::File(path) if editor.path() != Some(path.as_ref()) => return None,
            _ => {}
        }
        let doc = editor.document();
        let end = hit.byte.checked_add(self.submitted.len())?;
        if doc.text().get(hit.byte..end)? != self.submitted {
            return None;
        }
        let mut anchor = doc.position_after(hit.byte)?;
        if doc.byte_offset(anchor).ok()? > hit.byte {
            anchor = Position(anchor.0.saturating_sub(1));
        }
        Some(Selection {
            anchor,
            head: doc.position_after(end)?,
        })
    }
    pub fn poll(&mut self) {
        let Some(run) = &self.running else { return };
        for _ in 0..128 {
            match run.receiver.try_recv() {
                Ok(Update::Found(hit)) => {
                    self.hits.push(hit);
                    if self.hits.len() == MAX_RESULTS {
                        self.status = Status::Limit;
                        self.running = None;
                        break;
                    }
                }
                Ok(Update::Finished(skipped)) => {
                    self.status = Status::Finished { skipped };
                    self.running = None;
                    break;
                }
                Err(TryRecvError::Empty) => break,
                Err(TryRecvError::Disconnected) => {
                    self.status = Status::Interrupted;
                    self.running = None;
                    break;
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{Duration, Instant};
    use vrs_editor::Command;
    use vrs_workspace::OpenMode;
    type Result = std::result::Result<(), Box<dyn std::error::Error>>;

    fn finish(search: &mut Search) {
        let start = Instant::now();
        while search.running() {
            search.poll();
            assert!(start.elapsed() < Duration::from_secs(5));
            thread::yield_now();
        }
    }

    #[test]
    fn cancel_disconnects_the_channel_and_restart_is_isolated() -> Result {
        let mut tabs = Workspace::default();
        tabs.execute(Command::Insert("x".repeat(5000)))?;
        let mut search = Search::default();
        search.start("x", None, &tabs)?;
        let run = search.running.as_ref().ok_or("no se inició")?;
        let stop = Arc::clone(&run.stop);
        let Update::Found(hit) = run.receiver.recv_timeout(Duration::from_secs(3))? else {
            panic!("sin resultados")
        };
        search.hits.push(hit);
        tabs.execute(Command::Insert("fin".into()))?;
        assert!(search.selection(0, &tabs).is_none());
        assert!(!stop.load(Ordering::Relaxed));
        search.cancel();
        assert!(stop.load(Ordering::Relaxed));
        search.poll();
        assert_eq!(search.hits.len(), 1);
        assert_eq!(search.status, Status::Cancelled);
        search.start("x", None, &tabs)?;
        search.start("fin", None, &tabs)?;
        finish(&mut search);
        assert_eq!(search.hits.len(), 1);
        assert_eq!(search.hits[0].byte, 5000);
        Ok(())
    }

    #[test]
    fn results_are_bounded_and_empty_query_clears_them() -> Result {
        let mut tabs = Workspace::default();
        tabs.execute(Command::Insert("x".repeat(MAX_RESULTS + 1)))?;
        let mut search = Search::default();
        search.start("x", None, &tabs)?;
        finish(&mut search);
        assert_eq!(search.hits.len(), MAX_RESULTS);
        assert_eq!(search.status, Status::Limit);
        search.start("", None, &tabs)?;
        assert!(search.hits.is_empty() && !search.running());
        Ok(())
    }

    #[test]
    fn project_prefers_unsaved_text_and_expands_graphemes() -> Result {
        let dir = tempfile::tempdir()?;
        let root = dir.path().canonicalize()?;
        let dirty = root.join("texto.txt");
        fs::write(&dirty, "eee")?;
        let mut tabs = Workspace::default();
        tabs.open(&dirty, OpenMode::Permanent)?;
        tabs.execute(Command::SelectAll)?;
        tabs.execute(Command::Insert("🌍 e\u{301}".into()))?;
        let mut search = Search::default();
        search.start("e", Some(&root), &tabs)?;
        finish(&mut search);
        assert_eq!(search.hits.len(), 1);
        tabs.select(search.selection(0, &tabs).ok_or("sin selección")?)?;
        assert_eq!(tabs.current().selected()?, "e\u{301}");
        tabs.close_confirmed();
        tabs.open(&dirty, OpenMode::Permanent)?;
        assert!(search.selection(0, &tabs).is_none());
        Ok(())
    }
}
