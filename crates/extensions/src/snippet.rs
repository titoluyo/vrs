use serde_json::Value;
use std::ops::Range;

#[derive(Debug)]
pub struct Snippet {
    pub name: String,
    pub prefixes: Vec<String>,
    pub languages: Vec<String>,
    pub text: String,
    /// Intervalo UTF-8 calculado sobre el texto expandido.
    pub selection: Range<usize>,
}

fn strings(v: &Value) -> Option<Vec<&str>> {
    if let Some(s) = v.as_str() {
        Some(vec![s])
    } else {
        v.as_array()?.iter().map(Value::as_str).collect()
    }
}

impl Snippet {
    pub(super) fn parse(name: &str, v: &Value, language: Option<&str>) -> Option<Self> {
        if v.get("include").is_some() || v.get("exclude").is_some() {
            return None;
        }
        let prefixes = strings(&v["prefix"])?;
        if prefixes.is_empty() || prefixes.len() > 32 || prefixes.iter().any(|p| p.is_empty()) {
            return None;
        }
        let languages = if let Some(id) = language {
            vec![id.to_owned()]
        } else if let Some(scope) = v.get("scope") {
            scope
                .as_str()?
                .split(',')
                .map(str::trim)
                .filter(|s| !s.is_empty())
                .map(str::to_owned)
                .collect()
        } else {
            Vec::new()
        };
        let body = strings(&v["body"])?
            .join("\n")
            .replace("\r\n", "\n")
            .replace('\r', "\n");
        if body.is_empty() || body.len() > 65536 {
            return None;
        }
        let (text, selection) = expand(&body)?;
        Some(Self {
            name: name.into(),
            prefixes: prefixes.into_iter().map(str::to_owned).collect(),
            languages,
            text,
            selection,
        })
    }
}

// Un solo campo activo. Rechazar espejos, variables y transformaciones en vez
// de insertar por accidente instrucciones del formato de VS Code como texto.
fn expand(body: &str) -> Option<(String, Range<usize>)> {
    let mut input = body.chars().peekable();
    let mut text = String::new();
    let mut first = None;
    let mut seen = std::collections::HashSet::new();
    while let Some(c) = input.next() {
        if c == '\\'
            && let Some(next) = input.next_if(|c| matches!(c, '$' | '\\' | '}'))
        {
            text.push(next);
            continue;
        }
        if c != '$' {
            text.push(c);
            continue;
        }
        let braced = input.next_if_eq(&'{').is_some();
        let mut digits = String::new();
        while let Some(ch) = input.next_if(char::is_ascii_digit) {
            digits.push(ch);
        }
        let index = digits.parse::<u16>().ok()?;
        if !seen.insert(index) {
            return None;
        }
        let start = text.len();
        if braced {
            if input.next_if_eq(&':').is_some() {
                while let Some(ch) = input.next_if(|ch| *ch != '}') {
                    match ch {
                        '$' | '{' => return None,
                        '\\' => text.push(input.next_if(|c| matches!(c, '$' | '\\' | '}'))?),
                        _ => text.push(ch),
                    }
                }
            }
            input.next_if_eq(&'}')?;
        }
        let rank = if index == 0 {
            u32::MAX
        } else {
            u32::from(index)
        };
        if first.as_ref().is_none_or(|(n, _)| rank < *n) {
            first = Some((rank, start..text.len()));
        }
    }
    let selected = first.map_or(text.len()..text.len(), |(_, r)| r);
    Some((text, selected))
}
