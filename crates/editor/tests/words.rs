use vrs_editor::{Command, Document, Editor, Position, Selection, Target};

type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn selection(anchor: usize, head: usize) -> Selection {
    Selection {
        anchor: Position(anchor),
        head: Position(head),
    }
}

#[test]
fn word_deletion_preserves_graphemes_views_and_lazy_index() -> Result {
    let line = "👩🏽‍💻e\u{301} 東京\r\n";
    for (backward, caret) in [(false, 0), (true, 2)] {
        let mut editor = Editor::new(Document::new(line.repeat(100_000)));
        editor.activate(7);
        editor.select(selection(5, 3))?;
        editor.activate(8);
        editor.select(selection(caret, caret))?;
        editor.execute(Command::DeleteWord { backward })?;
        assert!(editor.document().text().starts_with(" 東京\r\n"));
        assert_eq!(editor.selection(), selection(0, 0));
        editor.activate(7);
        assert_eq!(editor.selection(), selection(3, 1));
        assert_eq!(editor.selected()?, "東京");
        editor.activate(8);
        editor.execute(Command::Undo)?;
        assert_eq!(editor.selection(), selection(caret, caret));
        assert!(editor.document().text().starts_with(line));
        editor.execute(Command::Redo)?;
        assert_eq!(editor.selection(), selection(0, 0));
        assert_eq!(editor.revision(), 3);
        assert!(editor.document().advance_index(0) < editor.document().text().len());
    }
    Ok(())
}

#[test]
fn delete_only_selection_and_restore_orientation() -> Result {
    for backward in [true, false] {
        let mut editor = Editor::new(Document::new("hello world".into()));
        editor.select(selection(8, 3))?;
        editor.execute(Command::DeleteWord { backward })?;
        assert_eq!(editor.document().text(), "helrld");
        editor.execute(Command::Undo)?;
        assert_eq!(editor.selection(), selection(8, 3));
    }
    Ok(())
}

#[test]
fn selection_crosses_single_separators_and_stops_on_blank_lines() -> Result {
    let mut editor = Editor::new(Document::new("a.b::c\r\n\r\n  fin".into()));
    editor.execute(Command::DeleteWord { backward: true })?;
    for head in [1, 3, 5, 6, 7, 13, 13] {
        editor.execute(Command::Move {
            target: Target::WordRight,
            extend: true,
        })?;
        assert_eq!(editor.selection(), selection(0, head));
    }
    editor.select(selection(13, 13))?;
    editor.execute(Command::DeleteWord { backward: false })?;
    for head in [10, 8, 7, 5, 3, 2, 0, 0] {
        editor.execute(Command::Move {
            target: Target::WordLeft,
            extend: true,
        })?;
        assert_eq!(editor.selection(), selection(13, head));
    }
    assert_eq!(editor.revision(), 0);
    Ok(())
}

#[test]
fn delete_whitespace_and_separators_directionally() -> Result {
    for (backward, caret, expected) in [
        (false, 1, "ab::c\r\n  d"),
        (true, 2, "b::c\r\n  d"),
        (true, 5, "a bc\r\n  d"),
        (false, 6, "a b::c  d"),
        (true, 9, "a b::c\r\nd"),
    ] {
        let mut editor = Editor::new(Document::new("a b::c\r\n  d".into()));
        editor.select(selection(caret, caret))?;
        editor.execute(Command::DeleteWord { backward })?;
        assert_eq!(editor.document().text(), expected);
    }
    Ok(())
}

#[test]
fn word_selection_includes_graphemes_and_retains_drag_direction() -> Result {
    let text = "uno  café.foo_bar  ++  e\u{301}lan\r\n👩🏽‍💻 東京\n\nfin";
    let mut editor = Editor::new(Document::new(text.into()));
    for (column, expected) in [
        (0, "uno"),
        (3, "uno"),
        (4, "  "),
        (5, "café"),
        (9, "café"),
        (10, "foo_bar"),
        (14, "foo_bar"),
        (20, "++"),
        (24, "e\u{301}lan"),
        (27, "e\u{301}lan"),
        (28, "👩🏽‍💻"),
        (31, "東京"),
        (33, ""),
        (37, "fin"),
    ] {
        editor.select(editor.word_selection(selection(column, column))?)?;
        assert_eq!(editor.selected()?, expected, "grafema {column}");
    }
    assert_eq!(editor.word_selection(selection(7, 13))?, selection(5, 17));
    assert_eq!(editor.word_selection(selection(13, 1))?, selection(17, 0));
    assert!(editor.word_selection(selection(1, 38)).is_err());
    assert_eq!(editor.revision(), 0);
    Ok(())
}

#[test]
fn line_selection_uses_real_endings_and_keeps_the_index_progressive() -> Result {
    let mut editor = Editor::new(Document::new("a\r\n\nb\r👩🏽‍💻".into()));
    for (first, last, expected) in [
        (0, 0, "a\r\n"),
        (1, 1, "\n"),
        (2, 0, "a\r\n\nb\r"),
        (3, 3, "👩🏽‍💻"),
    ] {
        let range = editor.line_selection(first, last).ok_or("fila ausente")?;
        assert_eq!(range.anchor > range.head, first > last);
        editor.select(range)?;
        assert_eq!(editor.selected()?, expected);
    }
    assert!(editor.line_selection(4, 4).is_none());
    let large = Editor::new(Document::new("uno dos\r\n".repeat(100_000)));
    assert_eq!(large.line_selection(1, 0), Some(selection(16, 0)));
    assert_eq!(large.word_selection(selection(2, 14))?, selection(0, 15));
    assert!(large.document().advance_index(0) < large.document().text().len());
    Ok(())
}

#[test]
fn line_extension_keeps_the_text_anchor_and_reverses_at_line_boundaries() -> Result {
    let mut editor = Editor::new(Document::new("abc\r\n👩🏽‍💻e\u{301}x\r\nfin".into()));
    let anchor = Position(5);
    for (row, head, text) in [(2, 11, "e\u{301}x\r\nfin"), (0, 0, "abc\r\n👩🏽‍💻"), (1, 5, "")]
    {
        let range = editor
            .selection_to_line(anchor, row)
            .ok_or("fila ausente")?;
        assert_eq!(range, selection(5, head));
        editor.select(range)?;
        assert_eq!(editor.selected()?, text);
    }
    assert_eq!(
        editor.selection_to_line(Position(11), 2),
        Some(selection(11, 11))
    );
    assert!(editor.selection_to_line(anchor, 3).is_none());
    assert!(editor.selection_to_line(Position(12), 2).is_none());
    assert_eq!(editor.revision(), 0);
    let large = Editor::new(Document::new("uno dos\r\n".repeat(100_000)));
    assert_eq!(
        large.selection_to_line(Position(3), 1),
        Some(selection(3, 16))
    );
    assert!(large.document().advance_index(0) < large.document().text().len());
    Ok(())
}
