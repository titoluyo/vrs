//! Filtrado y prioridad de los comandos, independientes del orden de los atajos.
use super::{FileMark, Item, keyboard};
use crate::ffi::Keybinding;
use vrs_commands::{Action, Platform};

// Los títulos del perfil son ASCII. Los desplazamientos para Qt cuentan unidades UTF-16.
pub(super) fn title_marks(title: &str, query: &str) -> Vec<FileMark> {
    if query.is_empty() {
        return Vec::new();
    }
    if let Some((prefix, _)) = title.to_ascii_lowercase().split_once(query) {
        return vec![FileMark {
            start: prefix.encode_utf16().count(),
            length: query.encode_utf16().count(),
        }];
    }
    if query.len() < 2 || !query.chars().all(|ch| ch.is_ascii_alphabetic()) {
        return Vec::new();
    }
    let mut marks = Vec::new();
    let mut wanted = query.chars().peekable();
    let mut initial = true;
    let mut offset = 0;
    for ch in title.chars() {
        if initial && wanted.next_if_eq(&ch.to_ascii_lowercase()).is_some() {
            marks.push(FileMark {
                start: offset,
                length: ch.len_utf16(),
            });
            if wanted.peek().is_none() {
                return marks;
            }
        }
        initial = ch.is_whitespace();
        offset += ch.len_utf16();
    }
    Vec::new()
}

// Ordenar sugerencias por palabras compartidas y, en caso de empate,
// por el término final que concreta la operación. No se resaltan como aciertos.
fn related(title: &str, words: &[&str]) -> Option<(usize, bool)> {
    if words.len() < 3 {
        return None;
    }
    let name = title.split_once(": ").map_or(title, |(_, name)| name);
    let lower = name.to_ascii_lowercase();
    let mut common = 0;
    let mut count = 0;
    for word in lower.split_whitespace() {
        count += 1;
        if words.contains(&word) {
            common += 1;
        }
    }
    (common >= 3 && common * 5 >= words.len().max(count) * 3).then(|| {
        (
            common,
            lower.split_whitespace().next_back() == words.last().copied(),
        )
    })
}

pub(super) fn commands(
    items: &mut Vec<Item>,
    recent: &[Action],
    query: &str,
    primary_visible: bool,
) -> Vec<Keybinding> {
    let query = query.trim_start_matches('>').trim().to_lowercase();
    let mut found = Vec::new();
    let mut suggestions = Vec::new();
    let words: Vec<_> = query.split_whitespace().collect();
    for (action, mut entry, name, shortcut) in keyboard::entries(Platform::current()) {
        if matches!(action, Action::Next | Action::Previous)
            || (action == Action::CloseSide && !primary_visible)
        {
            continue;
        }
        entry.marks = title_marks(&entry.title, &query);
        if entry.marks.is_empty() && !query.is_empty() {
            let terms = format!(
                "{} {name} {} {} {shortcut}",
                entry.title, entry.id, entry.keys
            )
            .to_lowercase();
            if !words.iter().all(|part| terms.contains(part)) {
                if let Some(score) = related(&entry.title, &words) {
                    entry.similar = true;
                    suggestions.push((score, action, entry));
                }
                continue;
            }
        }
        let exact = entry.title.eq_ignore_ascii_case(&query)
            || entry.id.eq_ignore_ascii_case(&query)
            || entry
                .title
                .split_once(": ")
                .is_some_and(|(_, name)| name.eq_ignore_ascii_case(&query));
        let rank = recent.iter().position(|a| *a == action);
        entry.recent = rank.is_some();
        found.push(((!exact, rank.unwrap_or(usize::MAX)), action, entry));
    }
    found.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.2.title.cmp(&b.2.title)));
    // Una sugerencia nunca debe ser la acción predeterminada al pulsar Intro.
    if found.is_empty() {
        return Vec::new();
    }
    suggestions.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| a.2.title.cmp(&b.2.title)));
    found
        .into_iter()
        .map(|(_, action, entry)| (action, entry))
        .chain(
            suggestions
                .into_iter()
                .take(5)
                .map(|(_, action, entry)| (action, entry)),
        )
        .map(|(action, entry)| {
            items.push(Item::Command(action));
            entry
        })
        .collect()
}
