#![forbid(unsafe_code)]
use std::fs;
use unicode_segmentation::UnicodeSegmentation;
use vrs_core::{Document, Error, Position, Selection, Utf16Position};
type Result = std::result::Result<(), Box<dyn std::error::Error>>;
fn range(a: usize, b: usize) -> Selection {
    Selection {
        anchor: Position(a),
        head: Position(b),
    }
}

#[test]
fn utf16_counts_scalars_across_chunk_boundaries() {
    for pad in 0..=128 {
        let sample = format!("{}🌍東京e\u{301}\r\n{}", "a".repeat(pad), "👩🏽‍💻".repeat(8));
        assert_eq!(
            vrs_core::utf16_units(&sample),
            sample.encode_utf16().count()
        );
    }
    assert_eq!(vrs_core::utf16_units(""), 0);
}

#[test]
fn exact_roundtrip_and_redo_after_save() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("doc");
    let original = "\u{feff}a\r\ne\u{301}👩🏽‍💻\nfin\r";
    fs::write(&path, original)?;
    let mut doc = Document::open(&path)?;
    assert!(!doc.is_modified());
    doc.replace(range(5, 3), "texto")?;
    assert!(doc.is_modified());
    assert!(doc.undo());
    assert!(!doc.is_modified());
    doc.save(&path)?;
    assert_eq!(fs::read(&path)?, original.as_bytes());
    assert!(doc.redo());
    doc.save(&path)?;
    assert_eq!(Document::open(&path)?.text(), "\u{feff}a\r\ntexto\nfin\r");
    Ok(())
}

#[test]
fn coordinates_are_distinct() -> Result {
    let d = Document::new("a\r\n😀e\u{301}x".into());
    assert_eq!(d.byte_offset(Position(4))?, 10);
    assert_eq!(
        d.utf16_position(Position(4))?,
        Utf16Position {
            line: 1,
            character: 4
        }
    );
    assert_eq!(d.byte_offset(Position(5))?, 11);
    assert!(d.utf16_position(Position(6)).is_err());
    Ok(())
}
#[test]
fn joined_graphemes_are_reversible() -> Result {
    let mut d = Document::default();
    assert!(!d.undo());
    d.insert(Position(0), "e\rX\n")?;
    d.insert(Position(1), "\u{301}")?;
    d.delete(range(2, 3))?;
    assert_eq!(d.text(), "e\u{301}\r\n");
    assert!(d.undo() && d.undo());
    assert_eq!(d.text(), "e\rX\n");
    assert!(d.redo() && d.redo());
    assert_eq!(d.text(), "e\u{301}\r\n");
    assert!(!d.redo());
    Ok(())
}
#[test]
fn failed_and_empty_edits_preserve_redo_but_new_branch_invalidates_save() -> Result {
    let dir = tempfile::tempdir()?;
    let mut d = Document::new("abc".into());
    d.delete(range(0, 1))?;
    d.save(dir.path().join("doc"))?;
    assert!(d.undo());
    assert!(matches!(
        d.delete(range(0, usize::MAX)),
        Err(Error::InvalidPosition(_))
    ));
    d.replace(range(0, 1), "a")?;
    assert_eq!(d.text(), "abc");
    assert!(d.redo());
    assert!(!d.is_modified());
    assert!(d.undo());
    d.delete(range(1, 2))?;
    assert!(!d.redo() && d.is_modified());
    Ok(())
}
#[test]
fn failed_save_keeps_original_and_history() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("original");
    fs::write(&path, "a")?;
    let mut d = Document::open(&path)?;
    d.insert(Position(1), "b")?;
    let mut perms = fs::metadata(&path)?.permissions();
    perms.set_readonly(true);
    fs::set_permissions(&path, perms)?;
    assert!(matches!(d.save(&path), Err(Error::InvalidTarget)));
    assert!(d.save(dir.path().join("missing/file")).is_err());
    assert_eq!(fs::read_to_string(&path)?, "a");
    assert_eq!(d.text(), "ab");
    assert!(d.is_modified() && d.undo() && !d.is_modified());
    Ok(())
}
#[test]
fn rejects_invalid_utf8() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("binary");
    fs::write(&path, [255])?;
    assert!(
        matches!(Document::open(path),Err(Error::Io(e)) if e.kind()==std::io::ErrorKind::InvalidData)
    );
    Ok(())
}
#[test]
fn ascii_prefix_before_combining_mark_and_crlf() -> Result {
    for (text, first_end) in [("e\u{301}x", 3), ("\r\nx", 2), ("ax", 1)] {
        let mut d = Document::new(text.into());
        assert_eq!(d.byte_offset(Position(1))?, first_end);
        d.delete(range(0, 1))?;
        assert_eq!(d.text(), "x");
    }
    Ok(())
}

fn check(doc: &Document, expected: &str) -> Result {
    assert_eq!(doc.text(), expected);
    let mut utf16 = Utf16Position::default();
    let mut units = 0;
    assert_eq!(doc.utf16_len(), expected.encode_utf16().count());
    let mut count: usize = 0;
    for (byte, g) in expected.grapheme_indices(true) {
        if count.is_multiple_of(353) || byte % 4096 < 4 {
            assert_eq!(doc.byte_offset(Position(count))?, byte);
            assert_eq!(doc.utf16_position(Position(count))?, utf16);
            assert_eq!(doc.utf16_offset(Position(count))?, units);
            assert_eq!(doc.byte_at_utf16(units), Some(byte));
        }
        match g {
            "\r" | "\n" | "\r\n" => {
                utf16.line += 1;
                utf16.character = 0;
            }
            _ => utf16.character += g.encode_utf16().count(),
        }
        count += 1;
        units += g.encode_utf16().count();
    }
    assert_eq!(doc.utf16_offset(Position(count))?, units);
    assert_eq!(doc.byte_at_utf16(units), Some(expected.len()));
    assert_eq!(doc.byte_at_utf16(units + 1), None);
    assert_eq!(doc.byte_offset(Position(count))?, expected.len());
    assert_eq!(doc.utf16_position(Position(count))?, utf16);
    assert!(doc.byte_offset(Position(count + 1)).is_err());
    Ok(())
}
#[test]
fn boundary_edits_and_inverse_operations() -> Result {
    for (left, middle, right) in [
        ("a".repeat(4096), "\u{301}", "b".repeat(9000)),
        (format!("{}\r", "x".repeat(4095)), "\n", "z".repeat(9000)),
        ("🇪🇸".repeat(512), "🇧", "🇦🇷".repeat(1800)),
        ("👩".repeat(1024), "\u{200d}", "💻".repeat(3000)),
        ("a".repeat(4096), "x", "\u{301}".repeat(5000)),
    ] {
        let original = format!("{left}{right}");
        let mut doc = Document::new(original.to_owned());
        doc.advance_index(usize::MAX);
        let at = left.graphemes(true).count();
        let byte = original
            .grapheme_indices(true)
            .nth(at)
            .map_or(original.len(), |(i, _)| i);
        let mut edited = original.to_owned();
        edited.insert_str(byte, middle);
        doc.insert(Position(at), middle)?;
        check(&doc, &edited)?;
        assert!(doc.undo());
        check(&doc, &original)?;
        assert!(doc.redo());
        check(&doc, &edited)?;
    }
    Ok(())
}
#[test]
fn repeated_edits_match_full_segmentation() -> Result {
    let mut expected = "ab👩🏽‍💻🇪🇸\r\n東京e\u{301}\n".repeat(800);
    let mut doc = Document::new(expected.to_owned());
    let large = "界\n".repeat(2400);
    for i in 0..32 {
        let offsets: Vec<_> = expected
            .grapheme_indices(true)
            .map(|(b, _)| b)
            .chain(std::iter::once(expected.len()))
            .collect();
        let start = i * 991 % offsets.len();
        let end = (start + i * 29).min(offsets.len() - 1);
        let replacement = [large.as_str(), "", "🇪", "\r", "\u{301}", "🧑‍🚀"][i % 6];
        expected.replace_range(offsets[start]..offsets[end], replacement);
        doc.replace(range(end, start), replacement)?;
        check(&doc, &expected)?;
    }
    doc.delete(range(0, expected.graphemes(true).count()))?;
    check(&doc, "")?;
    assert!(doc.undo());
    check(&doc, &expected)
}

#[test]
fn history_reports_the_applied_change_even_when_graphemes_join() -> Result {
    let mut doc = Document::new(format!("{}🌍e\rX\n", "a".repeat(8192)));
    assert!(doc.last_change().is_none());
    let prefix = 8192 + 2;
    let e = Position(8194);
    doc.insert(e, "\u{301}")?;
    let indexed = doc.advance_index(0);
    let change = doc.last_change().ok_or("falta inserción")?;
    assert_eq!(
        (change.start_utf16, change.removed, change.inserted),
        (prefix + 1, "", "\u{301}")
    );
    assert_eq!(doc.advance_index(0), indexed);
    doc.delete(range(8195, 8196))?;
    let change = doc.last_change().ok_or("falta borrado")?;
    assert_eq!(
        (change.start_utf16, change.removed, change.inserted),
        (prefix + 3, "X", "")
    );
    assert!(doc.undo());
    let change = doc.last_change().ok_or("falta inversa")?;
    assert_eq!(
        (change.start_utf16, change.removed, change.inserted),
        (prefix + 3, "", "X")
    );
    assert!(doc.redo());
    assert_eq!(doc.last_change().ok_or("falta rehacer")?.removed, "X");
    assert!(doc.undo() && doc.undo());
    assert_eq!(
        doc.last_change().ok_or("falta quitar acento")?.removed,
        "\u{301}"
    );
    doc.insert(e, "!")?;
    assert!(!doc.redo());
    assert_eq!(doc.last_change().ok_or("falta nueva rama")?.inserted, "!");
    doc.set_history_limit(0);
    assert!(doc.last_change().is_none());
    doc.insert(e, "hola")?;
    assert!(doc.last_change().is_none());
    Ok(())
}

#[test]
fn local_edits_report_only_a_stable_line_without_advancing_the_index() -> Result {
    let mut doc = Document::new(format!("{}e\rfinal", "🌍\r\n".repeat(1600)));
    assert_eq!(doc.last_changed_line(), None);
    doc.insert(Position(3201), "\u{301}")?;
    let indexed = doc.advance_index(0);
    assert_eq!(doc.last_changed_line(), Some(1600));
    assert_eq!(doc.advance_index(0), indexed);
    assert!(doc.undo());
    assert_eq!(doc.last_changed_line(), Some(1600));
    assert!(doc.redo());
    assert_eq!(doc.last_changed_line(), Some(1600));
    doc.insert(Position(3201), "\r\n")?;
    assert_eq!(doc.last_changed_line(), None);
    assert!(doc.undo());
    assert_eq!(doc.last_changed_line(), None);
    doc.set_history_limit(0);
    doc.insert(Position(0), "X")?;
    assert_eq!(doc.last_changed_line(), None);
    Ok(())
}

#[test]
fn joining_or_splitting_crlf_needs_more_than_one_line() -> Result {
    let mut doc = Document::new("a\rX\nb".into());
    doc.delete(range(2, 3))?;
    assert_eq!(doc.text(), "a\r\nb");
    assert_eq!(doc.last_changed_line(), None);
    assert!(doc.undo());
    assert_eq!(doc.last_changed_line(), None);
    assert!(doc.redo());
    assert_eq!(doc.last_changed_line(), None);
    Ok(())
}
