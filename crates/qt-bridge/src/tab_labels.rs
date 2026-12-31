//! Etiquetas de un grupo. Las rutas de presentación nunca identifican una vista.
use super::ffi::Tab;
use std::{
    collections::HashMap,
    path::{Component, MAIN_SEPARATOR, Path},
};

pub(super) fn distinguish(tabs: &mut [Tab]) {
    if tabs.len() < 2 {
        return;
    }
    // Ordenar referencias, sin mover las pestañas ni copiar rutas.
    let mut ordered: Vec<_> = tabs.iter_mut().collect();
    ordered.sort_unstable_by(|a, b| a.name.cmp(&b.name));
    for group in ordered.chunk_by_mut(|a, b| a.name == b.name) {
        if group.len() > 1 {
            describe(group);
        }
    }
}

fn describe(group: &mut [&mut Tab]) {
    let mut counts = HashMap::new();
    let mut folders = Vec::with_capacity(group.len());
    for tab in group.iter_mut() {
        let Some(parent) = Path::new(&tab.path).parent() else {
            // Un documento sin ruta conserva su nombre numerado.
            continue;
        };
        for part in parent.components() {
            *counts.entry(part).or_insert(0usize) += 1;
        }
        folders.push((parent, &mut tab.detail));
    }
    for (parent, detail) in folders {
        // Preferir el componente distintivo más cercano al archivo.
        for (depth, part) in parent.components().rev().enumerate() {
            if let Component::Normal(name) = part
                && counts.get(&part) == Some(&1)
            {
                detail.push_str(&name.to_string_lossy());
                if depth != 0 {
                    detail.push(MAIN_SEPARATOR);
                    detail.push('…');
                }
                break;
            }
        }
        if detail.is_empty() {
            if parent.as_os_str().is_empty() {
                detail.push('.');
            } else {
                detail.push_str(&parent.to_string_lossy());
            }
        }
    }
}
