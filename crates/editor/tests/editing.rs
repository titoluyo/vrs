use vrs_editor::{Command, Document, Editor, Position, Selection, Target};
type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn movement(target: Target, extend: bool) -> Command {
    Command::Move { target, extend }
}

#[test]
fn crlf_grapheme_selection_roundtrip() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("prueba 📝.rs");
    let original = "ae\u{301}👩🏽‍💻\r\nfin\r\n";
    std::fs::write(&path, original)?;
    let mut editor = Editor::open(path.to_owned())?;
    editor.execute(movement(Target::Right, false))?;
    editor.execute(movement(Target::Right, true))?;
    editor.execute(movement(Target::Right, true))?;
    assert_eq!(editor.selected()?, "e\u{301}👩🏽‍💻");
    editor.execute(Command::Insert("ñ".into()))?;
    editor.execute(Command::Undo)?;
    editor.save(&path)?;
    assert_eq!(std::fs::read(&path)?, original.as_bytes());
    editor.execute(Command::Redo)?;
    editor.execute(Command::Newline)?;
    editor.save(&path)?;
    assert_eq!(Editor::open(path)?.document().text(), "añ\r\n\r\nfin\r\n");
    Ok(())
}
#[test]
fn navigation_clamps_and_restores_column() -> Result {
    let mut editor = Editor::default();
    editor.execute(Command::Insert("αβγ\nx\n一二三四".into()))?;
    editor.execute(movement(Target::At(Position(3)), false))?;
    editor.execute(movement(Target::Rows(1), false))?;
    assert_eq!(editor.cursor()?, (1, 1));
    editor.execute(movement(Target::Rows(1), false))?;
    assert_eq!(editor.cursor()?, (2, 3));
    editor.execute(movement(Target::Home, true))?;
    assert_eq!(editor.selected()?, "一二三");
    editor.execute(Command::Delete { backward: true })?;
    assert_eq!(editor.document().text(), "αβγ\nx\n四");
    Ok(())
}

#[test]
fn large_file_starts_partial_and_reaches_last_line() -> Result {
    let mut editor = Editor::new(Document::new("Línea 東京\r\n".repeat(100000)));
    editor.document().advance_index(8);
    assert!(editor.document().indexed_lines() < 100000);
    editor.execute(movement(Target::Last, false))?;
    assert_eq!(editor.cursor()?, (100000, 0));
    editor.execute(Command::Delete { backward: true })?;
    assert_eq!(editor.cursor()?, (99999, 8));
    editor.execute(Command::Undo)?;
    assert_eq!(editor.cursor()?, (100000, 0));
    Ok(())
}

#[test]
fn viewport_matches_individual_lines_across_mixed_endings() -> Result {
    let mut editor = Editor::default();
    editor.execute(Command::Insert("a\r\n👩🏽‍💻e\u{301}\r\nx\ry\n".into()))?;
    let rows: Vec<_> = editor.visible_lines(1..12).collect();
    assert_eq!(rows.len(), 4);
    for (row, line) in rows {
        let expected = editor.line(row).ok_or("falta línea")?;
        assert_eq!(line.start, expected.start);
        assert_eq!(line.text, expected.text);
    }
    Ok(())
}

#[test]
fn edit_and_undo_while_index_is_partial() -> Result {
    let line = "🌍 e\u{301}\r\n";
    let mut editor = Editor::new(Document::new(line.repeat(100_000)));
    let indexed = editor.document().advance_index(2);
    assert!(indexed > 0 && indexed < editor.document().text().len());
    editor.execute(movement(Target::Right, false))?;
    for (command, prefix) in [
        (Command::Newline, "🌍\r\n e\u{301}\r\n"),
        (Command::Undo, line),
        (Command::Redo, "🌍\r\n e\u{301}\r\n"),
    ] {
        editor.execute(command)?;
        let doc = editor.document();
        assert!(doc.text().starts_with(prefix));
        assert!(doc.advance_index(0) < doc.text().len());
    }
    assert_eq!(editor.revision(), 3);
    editor.execute(movement(Target::Last, false))?;
    assert_eq!(editor.cursor()?, (100_001, 0));
    Ok(())
}

fn selection(anchor: usize, head: usize) -> Selection {
    Selection {
        anchor: Position(anchor),
        head: Position(head),
    }
}

#[test]
fn invalid_positions_preserve_selection_and_preferred_column() -> Result {
    let mut editor = Editor::new(Document::new("abc\nx\n123".into()));
    editor.activate(42);
    editor.execute(movement(Target::End, false))?;
    editor.execute(movement(Target::Rows(1), true))?;
    assert_eq!(editor.selection(), selection(3, 5));
    for invalid in [selection(10, 1), selection(1, 10)] {
        assert!(matches!(
            editor.select(invalid),
            Err(vrs_editor::Error::InvalidPosition(Position(10)))
        ));
    }
    assert!(
        editor
            .execute(movement(Target::At(Position(10)), false))
            .is_err()
    );
    assert_eq!(editor.selection(), selection(3, 5));
    editor.activate(9);
    editor.execute(movement(Target::Home, false))?;
    editor.activate(42);
    editor.execute(movement(Target::Rows(1), true))?;
    assert_eq!(editor.selected()?, "\nx\n123");
    assert_eq!(editor.revision(), 0);
    Ok(())
}

#[test]
fn reversed_selection_tracks_shared_history_across_views() -> Result {
    let mut editor = Editor::new(Document::new("α👩🏽‍💻\r\nβ".into()));
    editor.activate(17);
    editor.select(selection(4, 1))?;
    editor.activate(3);
    assert_eq!(editor.selection(), selection(4, 1));
    editor.execute(movement(Target::First, false))?;
    editor.execute(Command::Insert("é".into()))?;
    editor.activate(17);
    assert_eq!(editor.selection(), selection(5, 2));
    assert_eq!(editor.selected()?, "👩🏽‍💻\r\nβ");
    editor.activate(3);
    assert_eq!(editor.selection(), selection(1, 1));
    editor.execute(Command::Undo)?;
    editor.detach(3);
    assert_eq!(editor.selection(), selection(4, 1));
    editor.activate(3);
    assert_eq!(editor.selection(), selection(4, 1));
    editor.execute(Command::Redo)?;
    editor.activate(17);
    assert_eq!(editor.selection(), selection(5, 2));
    Ok(())
}

#[test]
fn combining_edit_reanchors_at_grapheme_boundaries() -> Result {
    let mut editor = Editor::new(Document::new("ab".into()));
    editor.activate(1);
    editor.select(selection(1, 2))?;
    editor.activate(2);
    editor.execute(movement(Target::Left, false))?;
    editor.execute(Command::Insert("\u{301}".into()))?;
    assert_eq!(editor.cursor()?, (0, 1));
    editor.activate(1);
    assert_eq!(editor.selected()?, "b");
    editor.execute(Command::Undo)?;
    assert_eq!(editor.document().text(), "ab");
    editor.activate(2);
    assert_eq!(editor.cursor()?, (0, 1));
    Ok(())
}

#[test]
fn utf16_columns_only_accept_whole_graphemes_on_the_line() -> Result {
    let editor = Editor::new(Document::new("a\r\n🌍e\u{301}👩🏽‍💻\r\nz".into()));
    let line = editor.line(1).ok_or("falta línea")?;
    for units in 0..=12 {
        let expected = match units {
            0 => Some(Position(2)),
            2 => Some(Position(3)),
            4 => Some(Position(4)),
            11 => Some(Position(5)),
            _ => None,
        };
        assert_eq!(line.at_utf16(units), expected, "columna {units}");
    }
    Ok(())
}

#[test]
fn empty_commands_leave_revision_and_history_unchanged() -> Result {
    let mut editor = Editor::default();
    for command in [
        Command::Delete { backward: true },
        Command::Delete { backward: false },
        Command::Insert(String::new()),
        Command::Undo,
        Command::Redo,
    ] {
        editor.execute(command)?;
    }
    assert_eq!(editor.revision(), 0);
    assert_eq!(editor.document().history_bytes(), 0);
    assert!(!editor.dirty());
    editor.execute(Command::Newline)?;
    assert_eq!(
        editor.document().text(),
        if cfg!(windows) { "\r\n" } else { "\n" }
    );
    assert_eq!(editor.cursor()?, (1, 0));
    Ok(())
}

#[test]
fn undo_restores_explicit_selection_direction_and_replacement() -> Result {
    let mut editor = Editor::new(Document::new("e\u{301}🦀\r\nfin".into()));
    let selection = Selection {
        anchor: Position(3),
        head: Position(0),
    };
    editor.select(selection)?;
    editor.execute(Command::Insert(String::new()))?;
    assert_eq!(editor.document().text(), "fin");
    editor.execute(Command::Undo)?;
    assert_eq!(editor.selection(), selection);
    editor.execute(Command::Redo)?;
    assert_eq!(editor.selected()?, "");
    editor.execute(Command::Undo)?;
    editor.execute(Command::Insert("é".into()))?;
    assert_eq!(editor.document().text(), "éfin");
    editor.execute(Command::Delete { backward: true })?;
    editor.execute(Command::Undo)?;
    assert_eq!(editor.selected()?, "");
    Ok(())
}

#[test]
fn copy_line_uses_document_eol_and_leaves_selection_and_history_alone() -> Result {
    for eol in ["\r\n", "\n", "\r"] {
        let content = format!("🌏x{eol}{eol}fin");
        let mut editor = Editor::new(Document::new(content.clone()));
        for (pos, line) in [(1, "🌏x"), (3, ""), (7, "fin")] {
            editor.execute(movement(Target::At(Position(pos)), false))?;
            let prior = editor.selection();
            assert_eq!(editor.copy_text()?, format!("{line}{eol}"));
            assert_eq!(editor.selection(), prior);
            assert_eq!(editor.selected()?, "");
        }
        editor.execute(movement(Target::Left, true))?;
        assert_eq!(editor.copy_text()?, "n");
        assert_eq!(editor.revision(), 0);
        assert_eq!(editor.document().history_bytes(), 0);
        assert_eq!(editor.document().text(), content);
    }
    Ok(())
}

#[test]
fn text_and_position_windows_agree_on_empty_and_mixed_rows() {
    let editor = Editor::new(Document::new("a\r\n\n👩🏽‍💻e\u{301}\r東京\r\r\n".into()));
    let expected = ["a", "", "👩🏽‍💻e\u{301}", "東京", "", ""];
    let starts = [0, 2, 3, 6, 9, 10];
    for first in 0..=expected.len() {
        let rows = first..usize::MAX;
        let mut text = editor.visible_text(rows.clone());
        let mut lines = editor.visible_lines(rows);
        for row in first..expected.len() {
            assert_eq!(text.next(), Some((row, expected[row])));
            assert_eq!(
                lines.next().map(|(i, line)| (i, line.text, line.start)),
                Some((row, expected[row], Position(starts[row])))
            );
        }
        assert_eq!(text.next(), None);
        assert!(lines.next().is_none());
    }
    assert_eq!(
        Editor::default().visible_text(0..2).collect::<Vec<_>>(),
        [(0, "")]
    );
}

#[test]
fn text_window_does_not_index_the_rest_of_a_long_line() {
    let long = "👩🏽‍💻e\u{301}".repeat(8192);
    let editor = Editor::new(Document::new(format!("a\r\n{long}\r\nfin")));
    let doc = editor.document();
    let indexed = doc.advance_index(1);
    assert!(indexed < long.len());
    assert_eq!(editor.visible_text(99..99).next(), None);
    assert_eq!(
        editor.visible_text(1..2).collect::<Vec<_>>(),
        [(1, long.as_str())]
    );
    assert_eq!(doc.advance_index(0), indexed);
}

#[test]
fn first_separator_matches_the_viewport_on_long_unicode_lines() {
    let long = "👩🏽‍💻e\u{301}東京".repeat(4096);
    for eol in ["\r", "\n", "\r\n"] {
        let editor = Editor::new(Document::new(format!("{long}{eol}終\r\n")));
        assert_eq!(editor.eol(), eol);
        assert_eq!(
            editor.visible_text(0..4).collect::<Vec<_>>(),
            [(0, long.as_str()), (1, "終"), (2, "")]
        );
        assert_eq!(editor.document().advance_index(0), 0);
    }
}

#[test]
fn home_and_end_stop_at_grapheme_boundaries_in_partial_documents() -> Result {
    let long = "👩🏽‍💻e\u{301}".repeat(4096);
    for eol in ["\r", "\n", "\r\n"] {
        let mut editor = Editor::new(Document::new(format!("先{eol}{long}{eol}{eol}{long}")));
        editor.execute(movement(Target::At(Position(3)), false))?;
        editor.execute(movement(Target::End, true))?;
        assert_eq!(editor.selection(), selection(3, 8194));
        assert_eq!(editor.cursor()?, (1, 8192));
        let progress = editor.document().advance_index(0);
        assert!(progress < editor.document().text().len());
        editor.execute(movement(Target::Home, true))?;
        assert_eq!(editor.selection(), selection(3, 2));
        editor.execute(movement(Target::End, false))?;
        assert_eq!(editor.selection(), selection(8194, 8194));
        assert_eq!(editor.document().advance_index(0), progress);
        editor.execute(movement(Target::Right, false))?;
        editor.execute(movement(Target::End, false))?;
        assert_eq!(editor.cursor()?, (2, 0));
        editor.execute(movement(Target::Right, false))?;
        editor.execute(movement(Target::End, true))?;
        assert_eq!(editor.selected()?, long);
        editor.execute(movement(Target::Home, false))?;
        assert_eq!(editor.cursor()?, (3, 0));
    }
    Ok(())
}
