//! Cliente LSP de la sesión. La interfaz aporta una señal de disponibilidad
//! y consulta lotes acotados. Los mensajes JSON permanecen en este módulo.
mod actions;
mod notice;
mod transport;
pub use actions::{Completions, Definition, Query, Response};
use serde_json::{Value, json};
use std::{
    collections::HashMap,
    io,
    path::{Path, PathBuf},
    time::{Duration, Instant},
};
use transport::Transport;
use unicode_segmentation::UnicodeSegmentation;
use url::Url;
use vrs_editor::{Editor, Position, Selection};
use vrs_workspace::{DocumentId, Workspace};

fn uri(path: &Path) -> io::Result<String> {
    Url::from_file_path(path)
        .map(String::from)
        .map_err(|()| io::Error::other("Ruta LSP inválida"))
}
fn file_path(value: &Value) -> Option<PathBuf> {
    let url = Url::parse(value.as_str()?).ok()?;
    if url.scheme() != "file" {
        return None;
    }
    url.to_file_path().ok()
}
fn number(v: &Value) -> Option<usize> {
    usize::try_from(v.as_u64()?).ok()
}

// Rechazar una coordenada dentro de un par sustituto o un grafema.
// Nunca recortar texto para acomodar una respuesta inválida del servidor.
fn position(editor: &Editor, p: &Value) -> Option<Position> {
    let line = editor.line(number(&p["line"])?)?;
    line.at_utf16(number(&p["character"])?)
}
fn range(editor: &Editor, r: &Value) -> Option<Selection> {
    let anchor = position(editor, &r["start"])?;
    let head = position(editor, &r["end"])?;
    (anchor <= head).then_some(Selection { anchor, head })
}

struct Open {
    uri: String,
    path: PathBuf,
    revision: u64,
    version: u64,
    diagnostics: Vec<Diagnostic>,
    epoch: u64,
}
pub struct Client {
    epoch: u64,
    sequence: u64,
    request: Option<actions::Request>,
    response: Option<Value>,
    notice: notice::Pending,
    pipe: Transport,
    root: PathBuf,
    ready: bool,
    started: Instant,
    version: u64,
    files: HashMap<DocumentId, Open>,
}
impl Client {
    /// La señal se ejecuta en los hilos de E/S. Debe ser breve y segura entre hilos.
    pub fn start(root: &Path, wake: impl Fn() + Clone + Send + 'static) -> io::Result<Self> {
        Self::connect(root, Transport::start(wake)?)
    }

    fn connect(root: &Path, pipe: Transport) -> io::Result<Self> {
        let url = uri(root)?;
        pipe.send(json!({"jsonrpc":"2.0","id":1,"method":"initialize","params":{
            "processId":std::process::id(),"rootUri":url,"clientInfo":{"name":"vrs"},
            "capabilities":{"general":{"positionEncodings":["utf-16"]},
                "textDocument":{"definition":{"linkSupport":true},"completion":{"completionItem":{"snippetSupport":false}},"publishDiagnostics":{"versionSupport":true}}},
            "initializationOptions":{"checkOnSave":false,"cargo":{"buildScripts":{"enable":false}},"procMacro":{"enable":false}}
        }}))?;
        Ok(Self {
            epoch: 0,
            sequence: 1,
            request: None,
            response: None,
            notice: notice::Pending::default(),
            pipe,
            root: root.to_owned(),
            ready: false,
            started: Instant::now(),
            version: 0,
            files: HashMap::new(),
        })
    }
    fn notify(&self, method: &str, params: Value) -> io::Result<()> {
        self.pipe
            .send(json!({"jsonrpc":"2.0","method":method,"params":params}))
    }
    fn sync(&mut self, tabs: &Workspace) -> io::Result<()> {
        if !self.ready {
            return Ok(());
        }
        let mut closed = Vec::new();
        for (&id, file) in &self.files {
            if tabs.editor(id).and_then(Editor::path) != Some(file.path.as_path()) {
                self.notify(
                    "textDocument/didClose",
                    json!({"textDocument":{"uri":file.uri}}),
                )?;
                closed.push(id);
            }
        }
        for id in closed {
            self.files.remove(&id);
        }
        for (id, editor) in tabs.documents() {
            let Some(path) = editor
                .path()
                .filter(|p| editor.rust() && p.starts_with(&self.root))
            else {
                continue;
            };
            let current = self.files.get(&id);
            if current.is_some_and(|f| f.revision == editor.revision()) {
                continue;
            }
            self.version += 1;
            self.epoch += 1;
            let uri = uri(path)?;
            if current.is_some() {
                self.notify("textDocument/didChange",json!({"textDocument":{"uri":uri,"version":self.version},"contentChanges":[{"text":editor.document().text()}]}))?;
            } else {
                self.notify("textDocument/didOpen",json!({"textDocument":{"uri":uri,"languageId":"rust","version":self.version,"text":editor.document().text()}}))?;
            }
            self.files.insert(
                id,
                Open {
                    path: path.to_owned(),
                    uri,
                    version: self.version,
                    revision: editor.revision(),
                    diagnostics: Vec::new(),
                    epoch: self.epoch,
                },
            );
        }
        Ok(())
    }

    fn receive(&mut self, mut msg: Value) -> io::Result<()> {
        if let Some(method) = msg["method"].as_str() {
            let params = &msg["params"];
            if !msg["id"].is_null() {
                let reply = match method {
                    "window/workDoneProgress/create" | "client/registerCapability" => {
                        json!({"result":null})
                    }
                    "workspace/configuration" => {
                        json!({"result":vec![Value::Null;params["items"].as_array().map_or(0,Vec::len)]})
                    }
                    _ => json!({"error":{"code":-32601,"message":"Método no admitido"}}),
                };
                let mut response = reply;
                response["jsonrpc"] = json!("2.0");
                response["id"] = msg["id"].take();
                self.pipe.send(response)?;
            } else if method == "window/showMessage" {
                self.notice.record(params);
            } else if method == "textDocument/publishDiagnostics"
                && let Some(path) = file_path(&params["uri"])
                && let Ok(normalized) = uri(&path)
                && let Some(file) = self.files.values_mut().find(|f| f.uri == normalized)
                && (params["version"].is_null() || params["version"] == file.version)
                && let Value::Array(list) = msg["params"]["diagnostics"].take()
            {
                let diagnostics: Vec<_> = list.into_iter().take(500).map(Diagnostic).collect();
                if file.diagnostics != diagnostics {
                    self.epoch += 1;
                    file.epoch = self.epoch;
                    file.diagnostics = diagnostics;
                }
            }
        } else if msg["id"] == 1 {
            if !msg["result"]["capabilities"].is_object() {
                return Err(io::Error::other(format!(
                    "Inicialización LSP: {}",
                    msg["error"]
                )));
            }
            if msg["result"]["capabilities"]["positionEncoding"]
                .as_str()
                .is_some_and(|enc| enc != "utf-16")
            {
                return Err(io::Error::other("Se requiere UTF-16"));
            }
            self.notify("initialized", json!({}))?;
            self.ready = true;
        } else if self.request.as_ref().is_some_and(|r| msg["id"] == r.id) {
            self.response = Some(msg);
        }
        Ok(())
    }

    pub fn ready(&self) -> bool {
        self.ready
    }

    pub fn pending(&self) -> bool {
        self.request.is_some()
    }

    pub fn terminate(&mut self) -> io::Result<()> {
        self.pipe.terminate()
    }

    fn active_file(&self, tabs: &Workspace) -> Option<&Open> {
        let editor = tabs.current();
        self.files
            .get(&tabs.active().document())
            .filter(|file| file.revision == editor.revision() && editor.path() == Some(&file.path))
    }

    /// Una publicación repetida o de otro archivo conserva las filas activas.
    /// El cero identifica un documento sin versión sincronizada.
    pub fn diagnostics_epoch(&self, tabs: &Workspace) -> u64 {
        self.active_file(tabs).map_or(0, |file| file.epoch)
    }

    pub fn diagnostics(&self, tabs: &Workspace) -> &[Diagnostic] {
        self.active_file(tabs)
            .map_or(&[], |file| file.diagnostics.as_slice())
    }

    /// El foco puede impedir la entrega de una consulta sin detener la sincronización.
    pub fn poll(&mut self, tabs: &Workspace, blocked: bool) -> io::Result<Update> {
        if !self.ready && self.started.elapsed() >= Duration::from_secs(30) {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "Inicio de rust-analyzer",
            ));
        }
        let mut more = true;
        for _ in 0..64 {
            let Some(msg) = self.pipe.next()? else {
                more = false;
                break;
            };
            self.receive(msg)?;
        }
        self.sync(tabs)?;
        // Una respuesta puede abrir un menú o cambiar de documento. Entregar
        // el aviso en la siguiente consulta si coinciden en el mismo lote.
        let response = self
            .resolve(tabs, blocked)
            .or_else(|| self.notice.take().map(Response::Message));
        let next_poll = if more || self.notice.pending() {
            Some(Duration::ZERO)
        } else if !self.ready {
            Some(Duration::from_secs(30).saturating_sub(self.started.elapsed()))
        } else {
            self.request.as_ref().map(actions::Request::remaining)
        };
        Ok(Update {
            response,
            next_poll,
        })
    }
}

pub struct Update {
    pub response: Option<Response>,
    /// Plazo máximo hasta la próxima consulta si no llegan mensajes.
    pub next_poll: Option<Duration>,
}

#[derive(Debug, PartialEq, Eq)]
pub struct Diagnostic(Value);

#[derive(Debug, PartialEq, Eq)]
pub enum Severity {
    Error,
    Warning,
    Info,
}

impl Diagnostic {
    pub fn severity(&self) -> Severity {
        match self.0["severity"].as_u64() {
            Some(1) => Severity::Error,
            Some(2) => Severity::Warning,
            _ => Severity::Info,
        }
    }

    pub fn message(&self) -> &str {
        self.0["message"].as_str().unwrap_or_default()
    }

    /// Fila y columna UTF-16 en base cero.
    pub fn start(&self) -> (usize, usize) {
        let start = &self.0["range"]["start"];
        (
            number(&start["line"]).unwrap_or_default(),
            number(&start["character"]).unwrap_or_default(),
        )
    }

    pub fn selection(&self, editor: &Editor) -> Option<Selection> {
        range(editor, &self.0["range"])
    }
}

#[cfg(test)]
mod tests;
