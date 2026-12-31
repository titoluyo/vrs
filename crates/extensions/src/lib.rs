#![forbid(unsafe_code)]
//! Importación local sin activar código de la extensión.
mod snippet;
mod theme;
use serde_json::Value;
pub use snippet::Snippet;
use std::{
    fs::{self, File},
    io::{self, Read},
    path::{Component, Path},
};
pub use theme::{Rgb, Theme};

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("ruta de extensión no permitida: {0}")]
    Path(String),
    #[error("límite de importación superado")]
    Limit,
    #[error("campo ausente o inválido: {0}")]
    Field(&'static str),
    #[error("no se pudo leer {file}: {source}")]
    Read { file: String, source: io::Error },
    #[error("JSON inválido en {file}: {source}")]
    Json {
        file: String,
        source: serde_json::Error,
    },
}

#[derive(Debug, Default)]
pub struct Extension {
    pub id: String,
    pub themes: Vec<Theme>,
    pub snippets: Vec<Snippet>,
    pub commands: Vec<String>,
    pub executable: bool,
    pub warnings: Vec<String>,
}

struct Reader<'a> {
    root: &'a Path,
    remaining: u64,
}
impl Reader<'_> {
    fn read(&mut self, file: &str) -> Result<Value, Error> {
        let bad = || Error::Path(file.to_owned());
        if file.contains(['\\', ':', '\0'])
            || file
                .split('/')
                .any(|s| s == ".." || s.ends_with(' ') || (s.ends_with('.') && s != "."))
        {
            return Err(bad());
        }
        let mut path = self.root.to_owned();
        let read_error = |source| Error::Read {
            file: file.to_owned(),
            source,
        };
        for part in Path::new(file).components() {
            match part {
                Component::Normal(name) => path.push(name),
                Component::CurDir => continue,
                _ => return Err(bad()),
            }
            let metadata = fs::symlink_metadata(&path).map_err(read_error)?;
            if metadata.is_symlink() {
                return Err(bad());
            }
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                if metadata.file_attributes() & 0x400 != 0 {
                    return Err(bad());
                }
            }
        }
        let path = path.canonicalize().map_err(read_error)?;
        if !path.starts_with(self.root) || !path.is_file() {
            return Err(bad());
        }
        let limit = self.remaining.min(2 * 1024 * 1024);
        let mut data = Vec::new();
        let size = File::open(path)
            .map_err(read_error)?
            .take(limit + 1)
            .read_to_end(&mut data)
            .map_err(read_error)? as u64;
        if size > limit {
            return Err(Error::Limit);
        }
        self.remaining -= size;
        let bytes = data.strip_prefix(&[0xef, 0xbb, 0xbf]).unwrap_or(&data);
        let start = data.len() - bytes.len();
        let body = &mut data[start..];
        json_strip_comments::strip_slice(body).map_err(read_error)?;
        serde_json::from_slice(body).map_err(|source| Error::Json {
            file: file.into(),
            source,
        })
    }
}

fn field<'a>(v: &'a Value, key: &'static str) -> Result<&'a str, Error> {
    v[key]
        .as_str()
        .filter(|s| !s.trim().is_empty() && s.len() <= 512)
        .ok_or(Error::Field(key))
}
fn list<'a>(v: &'a Value, key: &'static str) -> Result<&'a [Value], Error> {
    match v.get(key) {
        None => Ok(&[]),
        Some(Value::Array(items)) if items.len() <= 256 => Ok(items),
        _ => Err(Error::Field(key)),
    }
}

pub fn import(dir: &Path) -> Result<Extension, Error> {
    let root = dir.canonicalize().map_err(|source| Error::Read {
        file: dir.display().to_string(),
        source,
    })?;
    let mut reader = Reader {
        root: &root,
        remaining: 8 * 1024 * 1024,
    };
    let manifest = reader.read("package.json")?;
    let mut result = Extension {
        id: format!(
            "{}.{}",
            field(&manifest, "publisher")?,
            field(&manifest, "name")?
        ),
        executable: ["main", "browser", "scripts", "activationEvents"]
            .iter()
            .any(|key| manifest.get(key).is_some()),
        ..Extension::default()
    };
    let c = &manifest["contributes"];
    if !c.is_null() && !c.is_object() {
        return Err(Error::Field("contributes"));
    }
    if let Some(entries) = c.as_object() {
        for key in entries
            .keys()
            .filter(|k| !matches!(k.as_str(), "themes" | "snippets" | "commands"))
            .take(32)
        {
            result.warnings.push(format!("Contribución omitida: {key}"));
        }
    }
    for command in list(c, "commands")? {
        result.commands.push(field(command, "command")?.into());
    }
    for item in list(c, "themes")? {
        let data = reader.read(field(item, "path")?)?;
        result
            .themes
            .push(theme::parse(item, &data, &mut result.warnings)?);
    }
    for item in list(c, "snippets")? {
        let data = reader.read(field(item, "path")?)?;
        let language = if item.get("language").is_some() {
            Some(field(item, "language")?)
        } else {
            None
        };
        let entries = data.as_object().ok_or(Error::Field("snippets"))?;
        for (name, entry) in entries {
            if result.snippets.len() + result.warnings.len() >= 2048 {
                return Err(Error::Limit);
            }
            match Snippet::parse(name, entry, language) {
                Some(snippet) => result.snippets.push(snippet),
                None => result.warnings.push(format!("Fragmento omitido: {name}")),
            }
        }
    }
    Ok(result)
}
