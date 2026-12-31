//! Recursos declarativos de una sesión. El código de los paquetes queda inactivo.
use std::path::Path;
use vrs_editor::{Command, Editor, Error, Position, Selection};
pub use vrs_extensions::{Error as ImportError, Extension, Rgb, Snippet, Theme};
use vrs_workspace::Workspace;

#[derive(Default)]
pub struct Catalog {
    packages: Vec<Extension>,
    active: Option<(usize, usize)>,
}

pub fn language(editor: &Editor) -> &str {
    match editor
        .path()
        .and_then(Path::extension)
        .and_then(|s| s.to_str())
        .unwrap_or_default()
    {
        "rs" => "rust",
        "js" | "mjs" | "cjs" => "javascript",
        "jsx" => "javascriptreact",
        "ts" | "mts" | "cts" => "typescript",
        "tsx" => "typescriptreact",
        "md" => "markdown",
        "py" => "python",
        "sh" => "shellscript",
        "yml" => "yaml",
        "htm" => "html",
        "txt" | "" => "plaintext",
        other => other,
    }
}
pub fn available(snippet: &Snippet, id: &str) -> bool {
    snippet.languages.is_empty() || snippet.languages.iter().any(|l| l == id)
}

fn insert(
    tabs: &mut vrs_workspace::Workspace,
    snippet: &Snippet,
    start: Position,
) -> Result<(), vrs_workspace::Error> {
    let editor = tabs.current();
    let offset = editor.document().byte_offset(start)?;
    let eol = editor.eol();
    // La selección del importador usa LF y bytes UTF-8. Ajustar los dos
    // límites antes de volver a las posiciones de grafema del documento.
    let adjusted = |end| {
        snippet
            .text
            .get(..end)
            .map(|s| offset + s.len() + (eol.len() - 1) * s.matches('\n').count())
            .ok_or(Error::InvalidPosition(start))
    };
    let anchor = adjusted(snippet.selection.start)?;
    let head = adjusted(snippet.selection.end)?;
    let last = editor.selection().head.max(editor.selection().anchor);
    tabs.select(Selection {
        anchor: start,
        head: last,
    })?;
    tabs.execute(Command::Insert(snippet.text.replace('\n', eol)))?;
    let editor = tabs.current();
    if let (Some(anchor), Some(head)) = (
        editor.document().position_after(anchor),
        editor.document().position_after(head),
    ) {
        tabs.select(Selection { anchor, head })?;
    }
    Ok(())
}

impl Catalog {
    pub fn packages(&self) -> &[Extension] {
        &self.packages
    }
    pub fn active(&self) -> Option<(usize, usize)> {
        self.active
    }
    pub fn theme(&self) -> Option<&Theme> {
        let (package, theme) = self.active?;
        self.packages.get(package)?.themes.get(theme)
    }
    pub fn select_theme(&mut self, selection: Option<(usize, usize)>) {
        if let Some((p, i)) = selection
            && self
                .packages
                .get(p)
                .and_then(|ext| ext.themes.get(i))
                .is_none()
        {
            return;
        }
        self.active = selection;
    }

    /// Interpretar el paquete completo antes de sustituir la versión anterior.
    pub fn import(&mut self, path: &Path) -> Result<&Extension, vrs_extensions::Error> {
        let ext = vrs_extensions::import(path)?;
        let packages = &mut self.packages;
        let index = if let Some(i) = packages.iter().position(|p| p.id == ext.id) {
            packages[i] = ext;
            i
        } else {
            packages.push(ext);
            packages.len() - 1
        };

        if !packages[index].themes.is_empty() {
            self.active = Some((index, 0));
        } else if self.active.is_some_and(|(i, _)| i == index) {
            self.active = None;
        }
        Ok(&packages[index])
    }

    pub fn insert_snippet(
        &self,
        tabs: &mut Workspace,
        package: usize,
        item: usize,
    ) -> Result<bool, vrs_workspace::Error> {
        let Some(snippet) = self
            .packages
            .get(package)
            .and_then(|ext| ext.snippets.get(item))
        else {
            return Ok(false);
        };
        let editor = tabs.current();
        if !available(snippet, language(editor)) {
            return Ok(false);
        }
        let selection = editor.selection();
        insert(tabs, snippet, selection.anchor.min(selection.head))?;
        Ok(true)
    }

    pub fn expand_prefix(&self, tabs: &mut Workspace) -> Result<bool, vrs_workspace::Error> {
        let editor = tabs.current();
        if self.packages.is_empty() || editor.selection().head != editor.selection().anchor {
            return Ok(false);
        }

        let end = editor.document().byte_offset(editor.selection().head)?;
        let Some(before) = editor.document().text().get(..end) else {
            return Ok(false);
        };
        let id = language(editor);
        let mut best = None;
        for package in &self.packages {
            for snippet in &package.snippets {
                if !available(snippet, id) {
                    continue;
                }
                for prefix in &snippet.prefixes {
                    if let Some(left) = before.strip_suffix(prefix)
                        && !left.ends_with(|c: char| c == '_' || c.is_alphanumeric())
                        && best.is_none_or(|(_, byte)| left.len() <= byte)
                    {
                        best = Some((snippet, left.len()));
                    }
                }
            }
        }
        let Some((snippet, byte)) = best else {
            return Ok(false);
        };
        let Some(start) = editor.document().position_after(byte) else {
            return Ok(false);
        };

        if editor.document().byte_offset(start)? != byte {
            return Ok(false);
        }
        insert(tabs, snippet, start)?;
        Ok(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn import_is_declarative_and_failed_reimport_preserves_theme()
    -> Result<(), Box<dyn std::error::Error>> {
        let mut catalog = Catalog::default();
        let aurora = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../examples/aurora");
        catalog.import(&aurora)?;
        catalog.import(&aurora)?;
        assert_eq!(catalog.packages().len(), 1);
        assert!(catalog.import(&aurora.join("themes")).is_err());
        assert!(catalog.theme().is_some());
        let dir = tempfile::tempdir()?;
        fs::write(
            dir.path().join("package.json"),
            r#"{"publisher":"vrs","name":"aurora","main":"missing.js","contributes":{"commands":[{"command":"example","title":"Test"}]}}"#,
        )?;
        let ext = catalog.import(dir.path())?;
        assert!(ext.executable);
        assert_eq!(ext.commands.len(), 1);
        assert_eq!(catalog.packages().len(), 1);
        assert!(catalog.theme().is_none());
        Ok(())
    }

    #[test]
    fn snippets_validate_language_and_preserve_crlf_and_undo()
    -> Result<(), Box<dyn std::error::Error>> {
        let mut catalog = Catalog::default();
        catalog.import(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../examples/aurora"))?;
        let mut tabs = Workspace::default();
        assert!(!catalog.insert_snippet(&mut tabs, 0, 0)?);
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("prueba.rs");
        fs::write(&path, "// 🌍\r\nprueba")?;
        tabs.open(&path, vrs_workspace::OpenMode::Permanent)?;
        tabs.execute(Command::Move {
            target: vrs_editor::Target::Last,
            extend: false,
        })?;
        assert!(catalog.expand_prefix(&mut tabs)?);
        assert_eq!(tabs.current().selected()?, "nombre");
        assert!(
            tabs.current()
                .document()
                .text()
                .contains("#[test]\r\nfn nombre")
        );
        tabs.execute(Command::Undo)?;
        assert_eq!(tabs.current().document().text(), "// 🌍\r\nprueba");
        Ok(())
    }
}
