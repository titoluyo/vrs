//! Orden del acceso rápido. La etiqueta se usa solo para comparar.
use super::{FileMatch, label};
use std::{
    collections::BinaryHeap,
    path::{MAIN_SEPARATOR, Path, PathBuf},
};

#[derive(PartialEq, Eq, PartialOrd, Ord)]
enum Rank {
    Exact,
    Prefix,
    Contains,
    Name,
    Path,
}

fn ordered(text: &str, query: &str) -> bool {
    let mut rest = text.chars();
    query.chars().all(|c| rest.any(|next| next == c))
}

fn fold_query(query: &str) -> String {
    let folded = query.to_lowercase();
    #[cfg(windows)]
    let folded = folded.replace('/', std::path::MAIN_SEPARATOR_STR);
    folded
}

// El segundo elemento indica la parte de la etiqueta que decidió el orden.
fn classify<'a>(label: &'a str, query: &str) -> Option<(Rank, &'a str)> {
    let name = label.rsplit_once(MAIN_SEPARATOR).map_or(label, |(_, s)| s);
    if label == query {
        Some((Rank::Exact, label))
    } else if name == query {
        Some((Rank::Exact, name))
    } else if name.starts_with(query) {
        Some((Rank::Prefix, name))
    } else if name.contains(query) {
        Some((Rank::Contains, name))
    } else if ordered(name, query) {
        Some((Rank::Name, name))
    } else if name != label
        && (label.contains(query)
            || ((query.contains(MAIN_SEPARATOR) || Path::new(label).is_relative())
                && ordered(label, query)))
    {
        Some((Rank::Path, label))
    } else {
        None
    }
}

fn rank(label: &str, query: &str) -> Option<Rank> {
    // Evitar una reserva por archivo en el caso habitual de ASCII en minúsculas.
    let folded;
    let label = if label.is_ascii() && !label.bytes().any(|b| b.is_ascii_uppercase()) {
        label
    } else {
        folded = label.to_lowercase();
        &folded
    };
    classify(label, query).map(|(rank, _)| rank)
}

/// Rangos UTF-16 de la etiqueta original. Se calculan solo para las filas visibles.
/// Una minúscula puede ocupar varios escalares, por ejemplo İ se vuelve i + punto.
pub fn highlights(label: &str, query: &str) -> Vec<std::ops::Range<usize>> {
    if query.is_empty() {
        return Vec::new();
    }
    let query = fold_query(query);
    let folded = label.to_lowercase();
    let Some((_, target)) = classify(&folded, &query) else {
        return Vec::new();
    };
    let prefix = folded.strip_suffix(target).unwrap_or_default();
    let mut skip = prefix.chars().count()
        + target
            .split_once(&query)
            .map_or(0, |(before, _)| before.chars().count());
    let mut wanted = query.chars().peekable();
    let mut lower = folded.chars();
    let mut offset = 0;
    let mut ranges: Vec<std::ops::Range<usize>> = Vec::new();
    for ch in label.chars() {
        let end = offset + ch.len_utf16();
        let mut hit = false;
        for _ in ch.to_lowercase() {
            let Some(current) = lower.next() else {
                return ranges;
            };
            if skip > 0 {
                skip -= 1;
            } else if wanted.next_if_eq(&current).is_some() {
                hit = true;
            }
        }
        if hit {
            if let Some(previous) = ranges.last_mut()
                && previous.end == offset
            {
                previous.end = end;
            } else {
                ranges.push(offset..end);
            }
            if wanted.peek().is_none() {
                break;
            }
        }
        offset = end;
    }
    ranges
}

#[derive(Default)]
pub(super) struct Filter {
    query: String,
    processed: usize,
    best: Vec<(Rank, usize)>,
}

impl Filter {
    /// El inventario solo crece. Una consulta nueva invalida todos los índices.
    pub(super) fn matches<'a>(
        &mut self,
        paths: &'a [PathBuf],
        root: Option<&Path>,
        query: &str,
    ) -> Vec<FileMatch<'a>> {
        const LIMIT: usize = 100;
        let query = fold_query(query);
        if self.query != query {
            self.query = query;
            self.processed = 0;
            self.best.clear();
        }
        if self.processed < paths.len() {
            // Los candidatos descartados en lotes anteriores ya tienen cien
            // mejores por delante. Solo hace falta comparar los recién llegados.
            let mut best = BinaryHeap::with_capacity(LIMIT);
            for (rank, index) in self.best.drain(..) {
                best.push((rank, &paths[index], index));
            }
            for (index, path) in paths.iter().enumerate().skip(self.processed) {
                let rank = if self.query.is_empty() {
                    Rank::Exact
                } else if let Some(rank) = rank(&label(path, root), &self.query) {
                    rank
                } else {
                    continue;
                };
                let candidate = (rank, path, index);
                if best.len() < LIMIT {
                    best.push(candidate);
                } else if let Some(mut worst) = best.peek_mut()
                    && candidate < *worst
                {
                    *worst = candidate;
                }
            }
            self.best.extend(
                best.into_sorted_vec()
                    .into_iter()
                    .map(|(rank, _, i)| (rank, i)),
            );
            self.processed = paths.len();
        }
        self.best
            .iter()
            .map(|&(_, id)| FileMatch {
                id,
                path: &paths[id],
                label: label(&paths[id], root),
            })
            .collect()
    }
}
