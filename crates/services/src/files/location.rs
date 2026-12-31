//! El sufijo describe una posición. Nunca se usa para reconstruir la ruta.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Location {
    pub line: usize,
    pub column: Option<usize>,
}

fn decimal(value: &str) -> Option<usize> {
    if value.is_empty() || !value.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    Some(value.parse().unwrap_or(usize::MAX))
}

/// Leer desde la derecha para conservar los dos puntos de la unidad de Windows.
pub fn split_location(query: &str) -> (&str, Option<Location>) {
    let Some((prefix, last)) = query.rsplit_once([':', ',']) else {
        return (query, None);
    };
    let (name, line, column) = if let Some((name, line)) = prefix.rsplit_once(':')
        && let Some(line) = decimal(line)
    {
        let column = decimal(last);
        if !last.is_empty() && column.is_none() {
            return (query, None);
        }
        (name, line, column)
    } else if query
        .strip_suffix(last)
        .is_some_and(|head| head.ends_with(':'))
        && let Some(line) = decimal(last)
    {
        (prefix, line, None)
    } else if last.is_empty() && query.ends_with(':') {
        return (prefix, None);
    } else {
        return (query, None);
    };
    if name.is_empty() {
        return (query, None);
    }
    (name, Some(Location { line, column }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn suffix_keeps_drive_and_unicode_and_handles_partial_input() {
        let name = r"C:\café 東京\🌍.rs";
        for (suffix, column) in [
            (":12", None),
            (":12:", None),
            (":12:3", Some(3)),
            (":12,3", Some(3)),
        ] {
            assert_eq!(
                split_location(&format!("{name}{suffix}")),
                (name, Some(Location { line: 12, column }))
            );
        }
        assert_eq!(split_location("lib.rs:"), ("lib.rs", None));
        for text in [
            name,
            "lib,12",
            "vrs:nota",
            "vrs:12:abc",
            "nota:-3",
            ":2",
            "",
        ] {
            assert_eq!(split_location(text), (text, None));
        }
    }
}
