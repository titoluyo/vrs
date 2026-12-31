use vrs_editor::{Command, Document, Editor, Position, Selection};

type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn selection(anchor: usize, head: usize) -> Selection {
    Selection {
        anchor: Position(anchor),
        head: Position(head),
    }
}

fn paste(text: &str, line: bool) -> Command {
    Command::Paste {
        text: text.into(),
        line,
    }
}

#[test]
fn paste_line_preserves_columns_of_both_views_and_undo_redo() -> Result {
    let original = "aé🌍\r\n0123\r\nfin";
    let mut e = Editor::new(Document::new(original.into()));
    e.activate(1);
    e.select(selection(8, 5))?;
    e.activate(2);
    e.select(selection(6, 6))?;
    e.execute(paste("👩🏽‍💻e\u{301}\n", true))?;
    assert_eq!(e.document().text(), "aé🌍\r\n👩🏽‍💻e\u{301}\r\n0123\r\nfin");
    assert_eq!(e.cursor()?, (2, 2));
    assert_eq!(e.selection_for(1), Some(selection(11, 8)));
    e.execute(Command::Undo)?;
    assert_eq!(e.document().text(), original);
    assert_eq!(e.selection(), selection(6, 6));
    assert_eq!(e.selection_for(1), Some(selection(8, 5)));
    e.execute(Command::Redo)?;
    assert_eq!(e.cursor()?, (2, 2));
    assert_eq!(e.revision(), 3);
    Ok(())
}

#[test]
fn explicit_selection_and_unmarked_or_malformed_lines_paste_in_place() -> Result {
    let mut e = Editor::new(Document::new("ab\ncd".into()));
    e.select(selection(2, 1))?;
    e.execute(paste("xy\r\n", true))?;
    assert_eq!(e.document().text(), "axy\n\ncd");
    e.execute(Command::Undo)?;
    assert_eq!(e.selection(), selection(2, 1));
    e.execute(paste("", true))?;
    assert_eq!(e.document().text(), "ab\ncd");
    e.select(selection(1, 1))?;
    for (input, line, expected) in [
        ("xy\n", false, "xy\n"),
        ("xy", true, "xy"),
        ("x\r\ny\r", true, "x\ny\n"),
    ] {
        e.execute(paste(input, line))?;
        assert_eq!(e.document().text(), format!("a{expected}b\ncd"));
        e.execute(Command::Undo)?;
        assert_eq!(e.selection(), selection(1, 1));
    }
    Ok(())
}

#[test]
fn cut_middle_last_and_empty_lines_recovers_original_position() -> Result {
    for eol in ["\n", "\r", "\r\n"] {
        let original = format!("a{eol}0123{eol}fin");
        for (at, after, caret) in [
            (1, format!("0123{eol}fin"), 0),
            (4, format!("a{eol}fin"), 2),
            (9, format!("a{eol}0123"), 6),
        ] {
            let mut e = Editor::new(Document::new(original.clone()));
            e.select(selection(at, at))?;
            e.execute(Command::Cut)?;
            assert_eq!(e.document().text(), after);
            assert_eq!(e.selection(), selection(caret, caret));
            e.execute(Command::Undo)?;
            assert_eq!(e.document().text(), original);
            assert_eq!(e.selection(), selection(at, at));
            e.execute(Command::Redo)?;
            assert_eq!(e.document().text(), after);
            assert_eq!(e.selection(), selection(caret, caret));
        }
    }
    let mut e = Editor::new(Document::new("👩🏽‍💻\r\n".into()));
    e.select(selection(2, 2))?;
    e.execute(Command::Cut)?;
    assert_eq!(e.document().text(), "👩🏽‍💻");
    e.execute(Command::Cut)?;
    assert_eq!(e.document().text(), "");
    e.execute(Command::Cut)?;
    assert_eq!(e.revision(), 2);
    Ok(())
}
