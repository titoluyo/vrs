use vrs_core::{Document, Error, Position, Selection};

const SEL: Selection = Selection {
    anchor: Position(1),
    head: Position(0),
};

#[test]
fn invalid_batch_leaves_text_and_redo_intact() -> Result<(), Error> {
    let mut doc = Document::new("🌍xyz".into());
    doc.insert(Position(0), "x")?;
    assert!(doc.undo());
    let bytes = doc.history_bytes();
    for ranges in [
        [(0..0, "a"), (1..4, "")],
        [(4..6, ""), (5..7, "x")],
        [(0..4, ""), (7..8, "")],
    ] {
        assert!(matches!(
            doc.replace_many(SEL, ranges),
            Err(Error::InvalidBatch)
        ));
        assert_eq!(doc.text(), "🌍xyz");
        assert_eq!(doc.history_bytes(), bytes);
    }
    assert!(doc.replace_many(SEL, [(0..4, "🌍")])?.is_none());
    assert!(doc.redo());
    assert_eq!(doc.text(), "x🌍xyz");
    Ok(())
}

#[test]
fn sparse_batch_uses_one_history_entry_and_translates_anchors()
-> Result<(), Box<dyn std::error::Error>> {
    let text = format!("🌍{}fin", "ñ".repeat(100_000));
    let mut doc = Document::new(text.clone());
    doc.set_history_limit(1024);
    let last = text.len() - 3;
    let edit = doc
        .replace_many(SEL, [(0..0, "\t"), (last..last + 1, "🌍")])?
        .ok_or("falta cambio")?;
    assert_eq!(edit.translate(last - 2), last - 1);
    assert_eq!(edit.translate(last + 1), last + 5);
    assert!(doc.text().ends_with("🌍in"));
    assert!(doc.last_change().is_none());
    assert_eq!(doc.last_changed_line(), None);
    let bytes = doc.history_bytes();
    assert!((1..=1024).contains(&bytes));
    let inverse = doc.undo_edit().ok_or("falta inversa")?;
    assert_eq!(inverse.translate(last - 1), last - 2);
    assert_eq!(doc.text(), text);
    assert_eq!(doc.history_bytes(), bytes);
    assert!(doc.redo());
    doc.set_history_limit(bytes - 1);
    assert_eq!(doc.history_bytes(), 0);
    assert!(!doc.undo());
    Ok(())
}

#[test]
fn single_prefix_supports_accessibility_and_zero_history() -> Result<(), Box<dyn std::error::Error>>
{
    let mut doc = Document::new("a\nb".into());
    doc.replace_many(SEL, [(2..2, "\t")])?;
    let change = doc.last_change().ok_or("sin detalle")?;
    assert_eq!((change.start_utf16, change.inserted), (2, "\t"));
    assert!(doc.undo());
    assert_eq!(doc.last_change().ok_or("sin detalle")?.removed, "\t");
    doc.set_history_limit(0);
    let edit = doc
        .replace_many(SEL, [(0..0, "\t"), (2..2, "\t")])?
        .ok_or("sin edición")?;
    assert_eq!(edit.translate(2), 4);
    assert!(!doc.undo());
    assert_eq!(doc.text(), "\ta\n\tb");
    Ok(())
}

#[test]
fn an_edit_beyond_the_index_does_not_force_a_scan() -> Result<(), Error> {
    let mut doc = Document::new("a\r\n".repeat(5000));
    doc.replace_many(SEL, [(12000..12001, "東京")])?;
    let prefix = doc.advance_index(0);
    assert!(prefix < 12000);
    assert_eq!(doc.last_changed_line(), None);
    assert_eq!(doc.advance_index(0), prefix);
    doc.advance_index(usize::MAX);
    assert_eq!(doc.last_changed_line(), Some(4000));
    Ok(())
}

#[test]
fn insertion_preserves_selection_across_history_and_validates_cursor_first()
-> Result<(), Box<dyn std::error::Error>> {
    let mut doc = Document::new("🌍xyz".into());
    let at = Position(2);
    let text = "ñ\r\n";
    let edit = doc
        .insert_with_caret(SEL, at, text, 2)?
        .ok_or("falta cambio")?;
    let expected = Some(Selection {
        anchor: Position(3),
        head: Position(3),
    });
    assert_eq!(edit.restored_selection(&doc), expected);
    assert_eq!(doc.text(), "🌍xñ\r\nyz");
    let undo = doc.undo_edit().ok_or("falta deshacer")?;
    assert_eq!(undo.restored_selection(&doc), Some(SEL));
    let cost = doc.history_bytes();
    for bad in [1, text.len() + 1, usize::MAX] {
        assert!(matches!(
            doc.insert_with_caret(SEL, at, text, bad),
            Err(Error::InvalidBatch)
        ));
        assert_eq!(doc.text(), "🌍xyz");
        assert_eq!(doc.history_bytes(), cost);
    }
    let redo = doc.redo_edit().ok_or("falta rehacer")?;
    assert_eq!(redo.restored_selection(&doc), expected);
    assert_eq!(doc.history_bytes(), cost);
    Ok(())
}
