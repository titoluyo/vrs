use super::{Error, Value, field};
use std::collections::BTreeMap;
pub type Rgb = [u8; 3];

#[derive(Debug)]
pub struct Theme {
    pub name: String,
    pub colors: BTreeMap<String, Rgb>,
}
const KEYS: &[&str] = &[
    "editor.background",
    "editor.foreground",
    "editor.selectionBackground",
    "editor.selectionForeground",
    "editor.inactiveSelectionBackground",
    "editorLineNumber.activeForeground",
    "editor.lineHighlightBorder",
    "editor.lineHighlightBackground",
    "editorCursor.foreground",
    "editorLineNumber.foreground",
];

fn rgb(v: &Value) -> Option<Rgb> {
    let hex = v.as_str()?.strip_prefix('#')?;
    if !hex.bytes().all(|c| c.is_ascii_hexdigit()) {
        return None;
    }
    let mut digits = hex.chars().map(|c| c.to_digit(16).map(|d| d as u8));
    let mut channel = || {
        let first = digits.next()??;
        match hex.len() {
            3 => Some(first * 17),
            6 => Some(first * 16 + digits.next()??),
            _ => None,
        }
    };
    Some([channel()?, channel()?, channel()?])
}
pub(super) fn parse(
    item: &Value,
    data: &Value,
    warnings: &mut Vec<String>,
) -> Result<Theme, Error> {
    let label = field(item, "label")
        .ok()
        .filter(|s| !s.starts_with('%'))
        .or_else(|| field(item, "id").ok())
        .or_else(|| field(data, "name").ok())
        .unwrap_or(field(item, "path")?);
    let mut colors = BTreeMap::new();
    let mut partial = data.get("include").is_some() || data.get("semanticTokenColors").is_some();
    if let Some(map) = data.get("colors") {
        for (key, value) in map.as_object().ok_or(Error::Field("colors"))? {
            if KEYS.contains(&key.as_str())
                && let Some(color) = rgb(value)
            {
                colors.insert(key.to_owned(), color);
            } else {
                partial = true;
            }
        }
    }
    if let Some(rules) = data.get("tokenColors") {
        if let Some(rules) = rules.as_array() {
            for rule in rules {
                let Some(color) = rgb(&rule["settings"]["foreground"]) else {
                    partial = true;
                    continue;
                };
                let scopes = &rule["scope"];
                for value in scopes
                    .as_array()
                    .map(Vec::as_slice)
                    .unwrap_or(std::slice::from_ref(scopes))
                {
                    for scope in value.as_str().unwrap_or_default().split(',').map(str::trim) {
                        if matches!(scope, "comment" | "keyword" | "string" | "constant.numeric") {
                            colors.insert(scope.into(), color);
                        } else {
                            partial = true;
                        }
                    }
                }
            }
        } else {
            partial = true;
        }
    }
    if colors.is_empty() {
        return Err(Error::Field("colors/tokenColors"));
    }
    if partial {
        warnings.push(format!(
            "{label}: se omitieron colores o reglas no compatibles"
        ));
    }
    Ok(Theme {
        name: label.to_owned(),
        colors,
    })
}
