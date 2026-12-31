#![forbid(unsafe_code)]
use vrs_core::{Document, Position, Utf16Position};
type Result = std::result::Result<(), Box<dyn std::error::Error>>;

#[test]
fn opening_and_local_edits_leave_a_lazy_suffix() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("doc");
    let text = "東京👩🏽‍💻\r\n".repeat(5000);
    std::fs::write(&path, &text)?;
    let mut d = Document::open(path)?;
    assert_eq!(d.advance_index(0), 0);
    assert_eq!(d.byte_offset(Position(1))?, 3);
    let first = d.advance_index(0);
    assert!((4096..4120).contains(&first));
    assert_eq!(
        d.utf16_position(Position(4))?,
        Utf16Position {
            line: 1,
            character: 0
        }
    );
    assert_eq!(d.advance_index(0), first);
    d.insert(Position(1), "e\u{301}")?;
    assert!(d.undo() && d.redo());
    assert!(d.advance_index(0) < text.len() / 2);
    assert!(d.advance_index(2) < text.len());
    assert_eq!(d.advance_index(usize::MAX), d.text().len());
    assert_eq!(d.byte_offset(Position(20001))?, d.text().len());
    assert!(d.undo() && !d.is_modified());
    assert_eq!(d.text(), text);
    Ok(())
}
#[test]
fn partial_boundary_is_repaired_after_join_and_undo() -> Result {
    let mut d = Document::new(format!("{}{}", "a".repeat(4096), "b".repeat(20000)));
    assert_eq!(d.advance_index(1), 4096);
    d.insert(Position(4096), "\u{301}")?;
    assert_eq!(d.byte_offset(Position(4096))?, 4098);
    assert!(d.undo());
    assert_eq!(d.byte_offset(Position(4096))?, 4096);
    assert!(d.redo());
    assert_eq!(d.byte_offset(Position(24096))?, d.text().len());
    assert!(d.byte_offset(Position(24097)).is_err());
    Ok(())
}
#[test]
fn huge_grapheme_is_never_split() -> Result {
    let d = Document::new(format!("a{}z", "\u{301}".repeat(5000)));
    assert_eq!(d.advance_index(1), 10001);
    assert_eq!(d.byte_offset(Position(1))?, 10001);
    assert_eq!(d.advance_index(1), 10002);
    Ok(())
}
#[test]
fn eviction_preserves_reachable_save_point_and_shared_budget() -> Result {
    let dir = tempfile::tempdir()?;
    let mut d = Document::default();
    d.insert(Position(0), "a")?;
    let cost = d.history_bytes();
    d.save(dir.path().join("doc"))?;
    d.set_history_limit(2 * cost);
    d.insert(Position(1), "b")?;
    d.insert(Position(2), "c")?;
    assert_eq!(d.history_bytes(), 2 * cost);
    assert!(d.undo() && d.undo() && !d.undo());
    assert_eq!(d.text(), "a");
    assert!(!d.is_modified());
    assert_eq!(d.history_bytes(), 2 * cost);
    assert!(d.redo());
    d.insert(Position(2), "d")?;
    assert!(!d.redo());
    assert_eq!(d.history_bytes(), 2 * cost);
    d.insert(Position(3), "e")?;
    assert!(d.undo() && d.undo());
    assert_eq!(d.text(), "ab");
    assert!(d.is_modified());
    Ok(())
}
#[test]
fn shrinking_drops_distant_redo_and_inaccessible_save() -> Result {
    let dir = tempfile::tempdir()?;
    let mut d = Document::default();
    d.insert(Position(0), "a")?;
    let one = d.history_bytes();
    d.insert(Position(1), "b")?;
    d.insert(Position(2), "c")?;
    d.save(dir.path().join("doc"))?;
    assert!(d.undo() && d.undo());
    d.set_history_limit(one);
    assert!(!d.undo() && d.redo());
    assert_eq!(d.text(), "ab");
    assert!(!d.redo() && d.is_modified());
    assert_eq!(d.history_bytes(), one);
    Ok(())
}
#[test]
fn oversized_edit_breaks_history_and_zero_disables_it() -> Result {
    let dir = tempfile::tempdir()?;
    let mut d = Document::default();
    d.insert(Position(0), "a")?;
    let one = d.history_bytes();
    d.set_history_limit(one);
    d.save(dir.path().join("doc"))?;
    d.insert(Position(0), "😊")?;
    assert_eq!(d.history_bytes(), 0);
    assert!(d.is_modified() && !d.undo());
    d.insert(Position(0), "x")?;
    assert!(d.undo());
    assert_eq!(d.text(), "😊a");
    d.set_history_limit(0);
    assert!(!d.redo());
    d.insert(Position(0), "z")?;
    assert_eq!(d.history_bytes(), 0);
    assert!(!d.undo());
    Ok(())
}

#[test]
fn viewport_queries_and_history_follow_graphemes() -> Result {
    let mut d = Document::new(format!("{}\r\n東京\r🙂\n", "a".repeat(4095)));
    assert_eq!(d.indexed_lines(), 1);
    assert_eq!(d.line_start(1), Some((Position(4096), 4097)));
    assert_eq!(d.line_start(2), Some((Position(4099), 4104)));
    assert_eq!(d.line_start(3), Some((Position(4101), 4109)));
    assert_eq!(d.line_start(4), None);
    assert_eq!(d.indexed_lines(), 4);
    assert_eq!(d.position_after(4096), Some(Position(4096)));
    assert_eq!(d.position_after(4106), Some(Position(4100)));
    assert_eq!(d.position_after(4110), None);
    d.insert(Position(1), "\u{301}")?;
    assert_eq!(d.undo_with_caret(), Some(Position(1)));
    assert_eq!(d.redo_with_caret(), Some(Position(1)));
    assert_eq!(d.line_start(1), Some((Position(4096), 4099)));
    Ok(())
}

#[test]
fn utf16_queries_preserve_progress_and_scalar_boundaries() -> Result {
    let suffix = "e\u{301}👩🏽‍💻🇪🇸\r\n東京🦀";
    for prefix in ["", "x", "ab\r\n", "例🦀"] {
        let text = format!("{}{}", prefix.repeat(4096), suffix);
        let mut d = Document::new(text);
        let length = d.text().encode_utf16().count();
        for blocks in [0, 1, 1, usize::MAX] {
            let progress = d.advance_index(blocks);
            for _ in 0..2 {
                let mut remaining = length;
                for (byte, c) in d.text().char_indices().rev().take(32) {
                    remaining -= c.len_utf16();
                    assert_eq!(d.byte_at_utf16(remaining), Some(byte));
                    if c.len_utf16() == 2 {
                        assert_eq!(d.byte_at_utf16(remaining + 1), None);
                    }
                }
                let at = length - suffix.encode_utf16().count();
                assert_eq!(d.utf16_range(0..length), Some(d.text()));
                assert_eq!(d.utf16_range(at..length), Some(suffix));
                assert_eq!(d.utf16_range(at..at + 1), Some("e"));
                assert_eq!(d.utf16_range(at..at), Some(""));
                assert_eq!(d.utf16_range(at..length - 1), None);
                assert_eq!(d.utf16_range(length - 1..length), None);
                assert_eq!(d.utf16_range(length..at), None);
                assert_eq!(d.utf16_range(at..usize::MAX), None);
                assert_eq!(d.byte_at_utf16(0), Some(0));
                assert_eq!(d.byte_at_utf16(length), Some(d.text().len()));
                assert_eq!(d.byte_at_utf16(length + 1), None);
                assert_eq!(d.byte_at_utf16(usize::MAX), None);
                assert_eq!(d.utf16_len(), length);
                assert_eq!(d.advance_index(0), progress);
            }
        }
        d.insert(Position(0), "🌍\r\n")?;
        assert_eq!(d.utf16_len(), length + 4);
        assert_eq!(d.utf16_offset(Position(2))?, 4);
        assert!(d.undo());
        assert_eq!(d.utf16_len(), length);
        assert!(d.redo());
        assert_eq!(d.utf16_len(), length + 4);
    }
    Ok(())
}

#[test]
fn cached_length_survives_partial_index_and_edits_at_zero() -> Result {
    let mut doc = Document::new("🦀\r\n".repeat(30_000));
    assert_eq!(doc.utf16_len(), 120_000);
    assert_eq!(doc.advance_index(0), 0);
    doc.insert(Position(0), "a")?;
    assert_eq!(doc.utf16_len(), 120_001);
    assert!(doc.advance_index(1) < 8192);
    doc.insert(Position(1), "\u{301}")?;
    assert_eq!(doc.utf16_len(), 120_002);
    assert_eq!(doc.utf16_offset(Position(1))?, 2);
    assert_eq!(doc.byte_at_utf16(120_000), Some(doc.text().len() - 2));
    assert_eq!(doc.byte_at_utf16(119_999), None);
    assert!(doc.undo() && doc.undo());
    assert_eq!(doc.utf16_len(), 120_000);
    assert!(doc.advance_index(0) < 16_384);
    Ok(())
}

#[test]
fn first_length_matches_utf16_at_every_chunk_alignment() {
    let alphabet = "\0\u{7f}\u{80}\u{7ff}\u{800}\u{d7ff}\u{e000}\u{ffff}\u{10000}\u{10ffff}👩🏽‍💻\r\n";
    for leading in 0..64 {
        let doc = Document::new(format!("{}{}", "x".repeat(leading), alphabet.repeat(200)));
        let expected = doc.text().encode_utf16().count();
        assert_eq!(doc.utf16_len(), expected);
        assert_eq!(doc.advance_index(0), 0);
    }
    let empty = Document::default();
    assert_eq!(empty.utf16_len(), 0);
    assert_eq!(empty.utf16_range(0..0), Some(""));
}

#[test]
fn cursor_scalars_and_tab_stops_survive_block_reuse() -> Result {
    use unicode_segmentation::UnicodeSegmentation;
    use vrs_core::TAB_SIZE;

    fn verify(d: &Document) -> Result {
        let mut column = 0;
        let mut scalars = 0;
        let mut character = 0;
        let mut line = 0;
        for (i, g) in d.text().graphemes(true).enumerate() {
            scalars += g.chars().count();
            match g {
                "\r" | "\n" | "\r\n" => {
                    column = 0;
                    line += 1;
                    character = 0;
                }
                _ => {
                    character += g.encode_utf16().count();
                    for c in g.chars() {
                        column += if c == '\t' {
                            TAB_SIZE - column % TAB_SIZE
                        } else {
                            1
                        };
                    }
                }
            }
            if i % 257 == 0 || g == "!" || (4093..4102).contains(&i) {
                let at = d.cursor_metrics(Position(i + 1))?;
                assert_eq!(at.utf16, Utf16Position { line, character });
                assert_eq!((at.column, at.scalars), (column, scalars), "grafema {i}");
            }
        }
        Ok(())
    }

    for pattern in ["ab\tcd\t", "e\u{301}東🌍\t", "a\t\tb\ncc", "x👩🏽‍💻\t\r\n"] {
        let mut d = Document::new(format!("{}{}!", "x".repeat(4095), pattern.repeat(2800)));
        assert_eq!(d.advance_index(0), 0);
        assert_eq!(d.cursor_metrics(Position(1))?.column, 1);
        assert!(d.advance_index(0) < d.text().len());
        verify(&d)?;
        for width in 1..=TAB_SIZE {
            d.insert(Position(4096), &"x".repeat(width))?;
            verify(&d)?;
            assert!(d.undo());
            verify(&d)?;
        }
    }
    Ok(())
}

#[test]
fn switching_tab_stops_keeps_progress_across_blocks_and_edits() -> Result {
    use vrs_core::TabSize;
    let row = "🌍e\u{301}\t  x\tX".repeat(950);
    let mut doc = Document::new(format!("{row}\r\n{}", "z".repeat(50_000)));
    doc.advance_index(4);
    for (step, prefix) in ["", "abc", ""].into_iter().enumerate() {
        if !prefix.is_empty() {
            doc.insert(Position(0), prefix)?;
        } else if step == 2 {
            assert!(doc.undo());
        }
        let progress = doc.advance_index(0);
        for size in TabSize::ALL {
            let mut column = prefix.len();
            for c in row.chars() {
                column += if c == '\t' {
                    size.width() - column % size.width()
                } else {
                    1
                };
            }
            let metrics = doc.cursor_metrics_at(Position(prefix.len() + 950 * 8), size)?;
            assert_eq!(metrics.column, column);
            assert_eq!(metrics.utf16.line, 0);
            assert_eq!(doc.advance_index(0), progress);
            assert!(progress < doc.text().len());
        }
    }
    Ok(())
}

#[test]
fn line_start_distinguishes_final_break_from_partial_row_in_block() -> Result {
    // El segundo salto queda un byte antes, justo al final o después del bloque.
    for eol in ["\n", "\r", "\r\n"] {
        for end in 4095..=4097 {
            let prefix = "e\u{301}東\n";
            let padding = end - prefix.len() - eol.len();
            let text = format!("{prefix}{}{eol}{}", "a".repeat(padding), "🌍".repeat(5000));
            let mut doc = Document::new(text);
            let progress = doc.advance_index(2);
            assert!(progress < doc.text().len());
            assert_eq!(doc.line_start(1), Some((Position(3), prefix.len())));
            let start = Position(4 + padding);
            assert_eq!(doc.line_start(2), Some((start, end)));
            assert_eq!(doc.advance_index(0), progress);
            doc.insert(Position(0), "👩🏽‍💻")?;
            assert_eq!(
                doc.line_start(2),
                Some((Position(start.0 + 1), end + "👩🏽‍💻".len()))
            );
            assert!(doc.undo());
            assert_eq!(doc.line_start(2), Some((start, end)));
        }
    }
    Ok(())
}
