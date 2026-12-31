use vrs_editor::{Command, Document, Editor, Position, Selection};
type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn select(anchor: usize, head: usize) -> Selection {
    Selection {
        anchor: Position(anchor),
        head: Position(head),
    }
}

#[test]
fn block_keeps_orientation_blank_lines_and_other_view() -> Result {
    let original = "é\r\n\t🌍\r\n\r\ne\u{301}X\r\nfin";
    let mut e = Editor::new(Document::new(original.into()));
    e.activate(1);
    e.select(select(3, 4))?;
    e.activate(2);
    e.select(select(9, 0))?;
    e.execute(Command::Indent)?;
    assert_eq!(
        e.document().text(),
        "\té\r\n\t\t🌍\r\n\r\n\te\u{301}X\r\nfin"
    );
    assert_eq!(e.selection(), select(12, 0));
    assert_eq!(e.selection_for(1), Some(select(5, 6)));
    assert_eq!(e.revision(), 1);
    e.execute(Command::Undo)?;
    assert_eq!(e.document().text(), original);
    assert_eq!(e.selection(), select(9, 0));
    assert_eq!(e.selection_for(1), Some(select(3, 4)));
    e.execute(Command::Redo)?;
    assert_eq!(e.selection(), select(12, 0));
    e.execute(Command::Outdent)?;
    assert_eq!(e.document().text(), original);
    assert_eq!(e.selection(), select(9, 0));
    assert_eq!(e.revision(), 4);
    Ok(())
}

#[test]
fn outdent_preserves_content_and_uses_previous_stop() -> Result {
    let original = "abc\r      b\n  \tc\r\n\t   d";
    let mut e = Editor::new(Document::new(original.into()));
    e.select(select(0, 2))?;
    e.execute(Command::Outdent)?;
    assert_eq!(e.revision(), 0);
    assert_eq!(e.selected()?, "ab");
    e.execute(Command::SelectAll)?;
    e.execute(Command::Outdent)?;
    assert_eq!(e.selected()?, "abc\r    b\nc\r\n\td");
    e.execute(Command::Undo)?;
    assert_eq!(e.selected()?, original);
    e.select(select(8, 8))?;
    e.execute(Command::Outdent)?;
    assert_eq!(e.selection(), select(8, 8));
    assert_eq!(e.document().text(), "abc\r    b\n  \tc\r\n\t   d");
    Ok(())
}

#[test]
fn full_line_indents_but_partial_selection_is_replaced() -> Result {
    let mut e = Editor::new(Document::new("🌍xy".into()));
    e.select(select(0, 3))?;
    e.execute(Command::Indent)?;
    assert_eq!(e.selected()?, "    🌍xy");
    e.execute(Command::Undo)?;
    e.select(select(1, 2))?;
    e.execute(Command::Indent)?;
    assert_eq!(e.document().text(), "🌍   y");
    e.execute(Command::Undo)?;
    assert_eq!(e.selected()?, "x");
    Ok(())
}

#[test]
fn outdent_never_splits_a_space_with_a_combining_mark() -> Result {
    let mut e = Editor::new(Document::new("  \u{301}a".into()));
    e.execute(Command::SelectAll)?;
    e.execute(Command::Outdent)?;
    assert_eq!(e.selected()?, " \u{301}a");
    e.execute(Command::Outdent)?;
    assert_eq!(e.revision(), 1);
    Ok(())
}

#[test]
fn spaces_stop_at_next_column_and_restore_selection_in_both_views() -> Result {
    use vrs_editor::TabSize;
    let original = "uno é\r\n  dos\r\n\r\n    tres 🌍\r\nfin\r\n";
    let mut e = Editor::new(Document::new(original.into()));
    assert!(e.indentation().spaces);
    assert_eq!(e.indentation().size, TabSize::Two);
    e.activate(1);
    e.select(select(8, 11))?;
    e.activate(2);
    e.select(select(12, 0))?;
    e.execute(Command::Indent)?;
    assert_eq!(e.selected()?, "  uno é\r\n    dos\r\n");
    assert_eq!(e.selection_for(1), Some(select(12, 15)));
    e.execute(Command::Undo)?;
    assert_eq!(e.selection_for(1), Some(select(8, 11)));
    assert_eq!(e.selection(), select(12, 0));
    e.select(select(2, 1))?;
    e.execute(Command::Indent)?;
    assert_eq!(e.line(0).ok_or("línea ausente")?.text, "u o é");
    e.execute(Command::Undo)?;
    assert_eq!(e.document().text(), original);
    assert_eq!(e.selection(), select(2, 1));
    Ok(())
}

#[test]
fn sampling_is_bounded_and_does_not_index_or_reinterpret_edits() -> Result {
    use vrs_editor::{Indentation, TabSize};
    let original = format!("{}🌍{}", "a".repeat(65535), "\n\tignored".repeat(10000));
    let mut e = Editor::new(Document::new(original));
    assert_eq!(e.document().advance_index(0), 0);
    assert_eq!(
        e.indentation(),
        Indentation {
            size: TabSize::Four,
            spaces: true
        }
    );
    e.execute(Command::SetIndentation(Indentation {
        size: TabSize::Eight,
        spaces: false,
    }))?;
    assert_eq!(e.revision(), 0);
    assert_eq!(e.document().advance_index(0), 0);
    e.execute(Command::Indent)?;
    assert!(e.document().text().starts_with('\t'));
    e.execute(Command::Undo)?;
    assert_eq!(e.indentation().size, TabSize::Eight);
    assert!(!e.indentation().spaces);
    Ok(())
}

#[test]
fn conversion_preserves_other_views_and_undo_restores_mixed_whitespace() -> Result {
    let original = "\té\t🌍\r\n \t字\n\t \t\rfin\r\n\t";
    let mut e = Editor::new(Document::new(original.into()));
    e.execute(Command::SetIndentation(vrs_editor::Indentation {
        size: vrs_editor::TabSize::Four,
        spaces: false,
    }))?;
    e.activate(1);
    e.select(select(4, 1))?;
    e.activate(2);
    e.select(select(7, 8))?;
    e.execute(Command::ConvertIndentation { spaces: true })?;
    assert_eq!(
        e.document().text(),
        "    é\t🌍\r\n     字\n         \rfin\r\n    "
    );
    assert_eq!(e.selection_for(1), Some(select(7, 4)));
    assert_eq!(e.selected()?, "字");
    assert_eq!(e.revision(), 1);
    e.execute(Command::ConvertIndentation { spaces: true })?;
    assert_eq!(e.revision(), 1);
    e.execute(Command::Undo)?;
    assert_eq!(e.document().text(), original);
    assert_eq!(e.selection(), select(7, 8));
    assert_eq!(e.selection_for(1), Some(select(4, 1)));
    assert!(e.indentation().spaces);
    e.execute(Command::Redo)?;
    e.execute(Command::ConvertIndentation { spaces: false })?;
    assert_eq!(e.document().text(), "\té\t🌍\r\n\t 字\n\t\t \rfin\r\n\t");
    assert_eq!(e.selected()?, "字");
    assert!(!e.indentation().spaces);
    Ok(())
}

#[test]
fn conversion_uses_document_width_and_leaves_partial_levels_and_graphemes() -> Result {
    use vrs_editor::{Indentation, TabSize};
    for size in [TabSize::Two, TabSize::Four, TabSize::Eight] {
        let unit = " ".repeat(size.width());
        let original = format!("{unit} a    b\n{unit}\u{301}x\n\r\n{unit}\t");
        let mut e = Editor::new(Document::new(original.clone()));
        e.execute(Command::SetIndentation(Indentation { size, spaces: true }))?;
        e.execute(Command::ConvertIndentation { spaces: false })?;
        assert_eq!(
            e.document().text(),
            format!("\t a    b\n{unit}\u{301}x\n\r\n\t\t")
        );
        e.execute(Command::Undo)?;
        assert_eq!(e.document().text(), original);
        assert_eq!(e.indentation().size, size);
    }
    Ok(())
}

#[test]
fn changing_the_mode_without_replacements_preserves_redo() -> Result {
    let mut e = Editor::default();
    e.execute(Command::Insert("OK".into()))?;
    e.execute(Command::Undo)?;
    e.execute(Command::ConvertIndentation { spaces: false })?;
    assert!(!e.dirty());
    assert_eq!(e.revision(), 2);
    assert!(!e.indentation().spaces);
    e.execute(Command::Redo)?;
    assert_eq!(e.document().text(), "OK");
    Ok(())
}

#[test]
fn conversion_reaches_the_unindexed_tail_without_moving_the_first_cursor() -> Result {
    let body = "🦀".repeat(40_000);
    let original = format!("inicio\r\n{body}\n\tfin");
    let mut e = Editor::new(Document::new(original.clone()));
    e.select(select(1, 1))?;
    assert!(e.document().advance_index(0) < original.len());
    e.execute(Command::ConvertIndentation { spaces: true })?;
    assert_eq!(e.document().text(), format!("inicio\r\n{body}\n    fin"));
    assert_eq!(e.selection(), select(1, 1));
    assert!(e.document().advance_index(0) < original.len());
    e.execute(Command::Undo)?;
    assert_eq!(e.document().text(), original);
    Ok(())
}

#[test]
fn enter_aligns_new_indent_to_the_document_mode_only() -> Result {
    use unicode_segmentation::UnicodeSegmentation;
    use vrs_editor::{Indentation, TabSize};
    for (line, spaces, expected) in [
        ("  \t字", true, "    "),
        ("\t\t🌍", true, "        "),
        ("      a", false, "\t  "),
        ("   \t  ", false, "\t  "),
        (" \u{301}a", true, ""),
    ] {
        for eol in ["\r\n", "\n", "\r"] {
            let mut e = Editor::new(Document::new(format!("{line}{eol}fin")));
            e.execute(Command::SetIndentation(Indentation {
                size: TabSize::Four,
                spaces,
            }))?;
            let end = line.graphemes(true).count();
            e.select(select(end, end))?;
            e.execute(Command::Newline)?;
            assert_eq!(
                e.document().text(),
                format!("{line}{eol}{expected}{eol}fin")
            );
            let pos = end + 1 + expected.len();
            assert_eq!(e.selection(), select(pos, pos));
        }
    }
    Ok(())
}

#[test]
fn enter_uses_selection_start_and_restores_both_views() -> Result {
    let original = "    🌍\r\nxyz";
    let mut e = Editor::new(Document::new(original.into()));
    e.activate(1);
    e.select(select(8, 9))?;
    e.activate(2);
    e.select(select(7, 2))?;
    e.execute(Command::Newline)?;
    assert_eq!(e.document().text(), "  \r\n  yz");
    assert_eq!(e.selection(), select(5, 5));
    assert_eq!(e.selection_for(1), Some(select(6, 7)));
    e.execute(Command::Undo)?;
    assert_eq!(e.document().text(), original);
    assert_eq!(e.selection(), select(7, 2));
    assert_eq!(e.selection_for(1), Some(select(8, 9)));
    e.execute(Command::Redo)?;
    assert_eq!(e.selection(), select(5, 5));
    assert_eq!(e.selection_for(1), Some(select(6, 7)));
    Ok(())
}

#[test]
fn enter_preserves_the_suffix_without_indexing_the_tail() -> Result {
    let text = format!("    café\n{}", "🌏\n".repeat(100_000));
    let mut e = Editor::new(Document::new(text));
    e.select(select(2, 2))?;
    e.execute(Command::Newline)?;
    assert!(e.document().text().starts_with("  \n    café\n"));
    assert_eq!(e.selection(), select(5, 5));
    assert!(e.document().advance_index(0) < e.document().text().len());
    Ok(())
}

#[test]
fn line_insertion_uses_the_active_end_and_moves_only_the_editing_cursor() -> Result {
    for eol in ["\n", "\r", "\r\n"] {
        let original = format!("  é{eol}    e\u{301}{eol}🌍");
        for (active, above, after, row) in [
            (select(10, 1), true, 0, 0),
            (select(10, 1), false, 6, 1),
            (select(1, 10), true, 14, 2),
            (select(1, 10), false, 12, 3),
        ] {
            let mut e = Editor::new(Document::new(original.clone()));
            e.activate(1);
            e.select(select(11, 10))?;
            e.activate(2);
            e.select(active)?;
            e.execute(Command::InsertLine { above })?;
            let mut rows = vec!["  é", "    e\u{301}", "🌍"];
            let prefix = ["", "  ", "    ", ""][row];
            rows.insert(row, prefix);
            assert_eq!(e.document().text(), rows.join(eol));
            assert_eq!(e.selection(), select(after, after));
            // Al final del archivo solo el ancla coincide con la inserción.
            let shift = 1 + prefix.len();
            let parked = if row == 3 {
                select(12, 10)
            } else {
                select(11 + shift, 10 + shift)
            };
            assert_eq!(e.selection_for(1), Some(parked));
            e.execute(Command::Undo)?;
            assert_eq!(e.document().text(), original);
            assert_eq!(e.selection(), active);
            assert_eq!(e.selection_for(1), Some(select(11, 10)));
            e.execute(Command::Redo)?;
            assert_eq!(e.selection(), select(after, after));
            assert_eq!(e.revision(), 3);
        }
    }
    Ok(())
}

#[test]
fn line_insertion_at_empty_boundaries_keeps_the_index_progressive() -> Result {
    for above in [false, true] {
        let mut e = Editor::default();
        let eol = e.eol();
        e.execute(Command::InsertLine { above })?;
        assert_eq!(e.document().text(), eol);
        assert_eq!(e.cursor()?, (usize::from(!above), 0));
        e.execute(Command::Undo)?;
        assert_eq!(e.document().text(), "");
        let mut large = Editor::new(Document::new(format!(
            "\t字\r\n{}",
            "🌏\r\n".repeat(100_000)
        )));
        large.execute(Command::InsertLine { above })?;
        assert_eq!(large.cursor()?, if above { (0, 0) } else { (1, 1) });
        large.execute(Command::Undo)?;
        assert!(large.document().advance_index(0) < large.document().text().len());
    }
    Ok(())
}

#[test]
fn inserting_next_to_a_different_line_ending_does_not_merge_two_breaks() -> Result {
    for (original, point, expected) in [("a\nb\r", 4, "a\nb\r\r\n"), ("a\rb\nc", 2, "a\rb\r\n\nc")]
    {
        let mut e = Editor::new(Document::new(original.into()));
        e.select(select(point, point))?;
        e.execute(Command::InsertLine { above: false })?;
        assert_eq!(e.document().text(), expected);
        assert_eq!(e.cursor()?, (if point == 4 { 3 } else { 2 }, 0));
        e.execute(Command::Undo)?;
        assert_eq!(e.document().text(), original);
    }
    Ok(())
}

#[test]
fn explicit_widths_and_detection_keep_history_and_text() -> Result {
    use vrs_editor::{Indentation, TabSize};
    let original = "x\r\n  texto\r\n    🌍";
    let mut e = Editor::new(Document::new(original.into()));
    for (index, size) in TabSize::ALL.into_iter().enumerate() {
        assert_eq!(size.width(), index + 1);
        e.execute(Command::SetIndentation(Indentation { size, spaces: true }))?;
        e.execute(Command::Indent)?;
        assert_eq!(
            e.document().text(),
            format!("{}{original}", " ".repeat(index + 1))
        );
        e.execute(Command::Undo)?;
        assert_eq!(e.document().text(), original);
    }
    let revision = e.revision();
    e.execute(Command::DetectIndentation)?;
    assert_eq!(e.revision(), revision);
    assert_eq!(e.indentation().size, TabSize::Two);
    e.execute(Command::Redo)?;
    assert_eq!(e.document().text(), format!("        {original}"));
    Ok(())
}

#[test]
fn trim_trailing_is_one_undo_and_preserves_unicode_and_empty_rows() -> Result {
    let original = "🌍 \t\r\n \u{301} \n\ta\u{a0}\t\r  \n\u{600}  \nfin  ";
    let mut e = Editor::new(Document::new(original.into()));
    e.select(select(1, 0))?;
    e.execute(Command::TrimTrailingWhitespace)?;
    assert_eq!(
        e.document().text(),
        "🌍\r\n \u{301}\n\ta\u{a0}\r\r\n\u{600} \nfin"
    );
    assert_eq!(e.selection(), select(1, 0));
    e.execute(Command::TrimTrailingWhitespace)?;
    assert_eq!(e.revision(), 1);
    e.execute(Command::Undo)?;
    assert_eq!(e.document().text(), original);
    assert_eq!(e.selection(), select(1, 0));
    Ok(())
}
