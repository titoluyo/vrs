use super::*;

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Query {
    Complete,
    Definition,
}

pub enum Response {
    Completion(Completions),
    Definition(Definition),
    Message(String),
}

pub struct Definition {
    path: PathBuf,
    range: Value,
}

impl Definition {
    fn parse(mut result: Value) -> Option<Self> {
        let location = if let Some(array) = result.as_array_mut() {
            array.first_mut()?
        } else {
            &mut result
        };
        let (uri_key, range_key) = if location["targetUri"].is_null() {
            ("uri", "range")
        } else {
            ("targetUri", "targetSelectionRange")
        };
        let path = file_path(&location[uri_key])?;
        let range = location.get_mut(range_key)?.take();
        Some(Self { path, range })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    pub fn selection(&self, editor: &Editor) -> Option<Selection> {
        range(editor, &self.range)
    }
}

pub(super) struct Request {
    pub id: u64,
    action: Query,
    view: vrs_workspace::ViewId,
    selection: Selection,
    version: u64,
    started: Instant,
    retries: u8,
}
impl Request {
    pub(super) fn remaining(&self) -> Duration {
        Duration::from_secs(10).saturating_sub(self.started.elapsed())
    }
    fn retryable(&self, msg: &Value) -> bool {
        // ContentModified también puede significar que se actualizó una
        // dependencia mientras el servidor analizaba un documento estable.
        msg["error"]["code"].as_i64() == Some(-32801)
            && self.retries < 2
            && !self.remaining().is_zero()
    }

    fn current(&self, client: &Client, tabs: &Workspace) -> bool {
        let editor = tabs.current();
        self.view == tabs.active()
            && self.selection == editor.selection()
            && client.files.get(&self.view.document()).is_some_and(|file| {
                file.version == self.version
                    && file.revision == editor.revision()
                    && editor.path() == Some(&file.path)
            })
    }
}
struct Suggestion {
    label: String,
    text: String,
    replace: Selection,
}
pub struct Completions {
    request: Request,
    items: Vec<Suggestion>,
}

impl Completions {
    pub fn labels(&self) -> impl ExactSizeIterator<Item = &str> {
        self.items.iter().map(|item| item.label.as_str())
    }
    pub fn current(&self, client: &Client, tabs: &Workspace) -> bool {
        self.request.id == client.sequence && self.request.current(client, tabs)
    }
    /// Revalidar también al elegir una sugerencia de una lista ya entregada.
    pub fn choose(
        mut self,
        index: usize,
        client: &Client,
        tabs: &Workspace,
    ) -> Option<(Selection, String)> {
        if index >= self.items.len() || !self.current(client, tabs) {
            return None;
        }
        let item = self.items.swap_remove(index);
        Some((item.replace, item.text))
    }
}

fn suggestions(editor: &Editor, result: &Value) -> Vec<Suggestion> {
    let Some(items) = result.as_array().or_else(|| result["items"].as_array()) else {
        return Vec::new();
    };
    let head = editor.selection().head;
    let Ok(end) = editor.document().byte_offset(head) else {
        return Vec::new();
    };
    let Some(before) = editor.document().text().get(..end) else {
        return Vec::new();
    };
    let prefix = before
        .rsplit(|c: char| !c.is_alphanumeric() && c != '_')
        .next()
        .unwrap_or_default();
    let lower = prefix.to_lowercase();
    let fallback = Selection {
        anchor: Position(head.0.saturating_sub(prefix.graphemes(true).count())),
        head,
    };
    let mut choices = Vec::new();
    for item in items {
        if item["insertTextFormat"] == 2
            || item["additionalTextEdits"]
                .as_array()
                .is_some_and(|a| !a.is_empty())
        {
            continue;
        }
        let Some(label) = item["label"].as_str() else {
            continue;
        };
        let filter = item["filterText"].as_str().unwrap_or(label);
        if !filter.to_lowercase().starts_with(&lower) {
            continue;
        }
        let edit = &item["textEdit"];
        let (replace, text) = if edit.is_null() {
            (fallback, item["insertText"].as_str().unwrap_or(label))
        } else {
            let r = if edit["range"].is_null() {
                &edit["replace"]
            } else {
                &edit["range"]
            };
            let (Some(selection), Some(text)) = (range(editor, r), edit["newText"].as_str()) else {
                continue;
            };
            if selection.anchor > head || selection.head < head {
                continue;
            }
            (selection, text)
        };
        choices.push(Suggestion {
            label: label.into(),
            text: text.into(),
            replace,
        });
        if choices.len() == 100 {
            break;
        }
    }
    choices
}

impl Client {
    pub fn request(&mut self, tabs: &Workspace, action: Query) -> io::Result<()> {
        self.sync(tabs)?;
        let editor = tabs.current();
        let file = self.files.get(&tabs.active().document()).ok_or_else(|| {
            io::Error::other("Espera al servidor y activa un archivo .rs de la carpeta")
        })?;
        let selection = editor.selection();
        let pos = editor
            .document()
            .utf16_position(selection.head)
            .map_err(io::Error::other)?;
        let method = if action == Query::Complete {
            "textDocument/completion"
        } else {
            "textDocument/definition"
        };
        self.sequence += 1;
        let id = self.sequence;
        self.pipe.send(json!({"jsonrpc":"2.0","id":id,"method":method,"params":{
            "textDocument":{"uri":file.uri},"position":{"line":pos.line,"character":pos.character}
        }}))?;
        self.request = Some(Request {
            id,
            action,
            view: tabs.active(),
            version: file.version,
            selection,
            started: Instant::now(),
            retries: 0,
        });
        self.response = None;
        Ok(())
    }
}

impl Client {
    pub(super) fn resolve(&mut self, tabs: &Workspace, blocked: bool) -> Option<Response> {
        let request = self.request.take()?;
        let response = self.response.take();
        if blocked || !request.current(self, tabs) {
            return None;
        }
        if request.remaining().is_zero() {
            return Some(Response::Message("Tiempo de espera LSP agotado".into()));
        }
        let Some(mut msg) = response else {
            self.request = Some(request);
            return None;
        };
        if request.retryable(&msg) {
            if let Err(e) = self.request(tabs, request.action) {
                return Some(Response::Message(e.to_string()));
            }
            if let Some(next) = &mut self.request {
                next.started = request.started;
                next.retries = request.retries + 1;
            }
            return None;
        }
        if let Some(error) = msg["error"]["message"].as_str() {
            return Some(Response::Message(error.to_owned()));
        }
        let result = msg.get_mut("result").map(Value::take).unwrap_or_default();
        Some(match request.action {
            Query::Complete => {
                let items = suggestions(tabs.current(), &result);
                if items.is_empty() {
                    Response::Message("Sin sugerencias".into())
                } else {
                    Response::Completion(Completions { items, request })
                }
            }
            Query::Definition => match Definition::parse(result) {
                Some(definition) => Response::Definition(definition),
                None => Response::Message("Sin definición local".into()),
            },
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use vrs_editor::Command;
    #[test]
    fn only_retry_content_modified_within_budget() {
        let mut request = Request {
            id: 1,
            action: Query::Definition,
            view: Workspace::default().active(),
            selection: Editor::default().selection(),
            version: 1,
            started: Instant::now(),
            retries: 0,
        };
        let transient = json!({"error":{"code":-32801}});
        assert!(request.retryable(&transient));
        assert!(!request.retryable(&json!({"error":{"code":-32800}})));
        request.retries = 2;
        assert!(!request.retryable(&transient));
    }
    #[test]
    fn filter_edits_and_surrogates() {
        let mut e = Editor::default();
        e.execute(Command::Insert("🌍sa".into())).unwrap();
        let edit = |start| json!({"label":"saludo","textEdit":{"newText":"saludo","range":{"start":{"line":0,"character":start},"end":{"line":0,"character":4}}}});
        let items = suggestions(
            &e,
            &json!({"items":[edit(1),edit(2),{"label":"otro"},{"label":"salta","insertTextFormat":2}]}),
        );
        assert_eq!(items.len(), 1);
        assert_eq!(items[0].replace.anchor, Position(1));
        assert_eq!(items[0].replace.head, Position(3));
    }
    #[test]
    fn location_link() {
        let f = tempfile::NamedTempFile::new().unwrap();
        std::fs::write(f.path(), "🌍abc").unwrap();

        let def = Definition::parse(json!([{"targetUri":uri(f.path()).unwrap(),"targetSelectionRange":{"start":{"line":0,"character":2},"end":{"line":0,"character":5}}}])).unwrap();
        let mut tabs = Workspace::default();
        tabs.open(def.path(), vrs_workspace::OpenMode::Permanent)
            .unwrap();
        tabs.select(def.selection(tabs.current()).unwrap()).unwrap();
        assert_eq!(tabs.current().selected().unwrap(), "abc");
    }
}
