#![forbid(unsafe_code)]

use std::{fs, path::PathBuf};
use vrs_editor::{Command, Position, Selection, Target};
use vrs_workspace::{
    Error,
    OpenMode::{Beside, Permanent, Preview},
    Workspace,
};

type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn files() -> std::io::Result<(tempfile::TempDir, [PathBuf; 3])> {
    let dir = tempfile::tempdir()?;
    let paths = ["a.txt", "b.txt", "c.txt"].map(|name| dir.path().join(name));
    for (path, text) in paths.iter().zip(["a", "b", "c"]) {
        fs::write(path, text)?;
    }
    Ok((dir, paths))
}

#[test]
fn p02_replace_pin_and_edit_previews() -> Result {
    let (_dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let old = w.open(&a, Preview)?;
    w.open(&b, Preview)?;
    let pinned = w.open(&c, Preview)?;
    assert_eq!(w.documents().len(), 1);
    assert_eq!(w.group().order(), &[pinned]);
    assert_eq!(w.group().preview(), Some(pinned));
    assert!(!w.focus(old));
    assert!(w.editor(old.document()).is_none());
    w.pin(pinned);
    let edited = w.open(&a, Preview)?;
    assert_ne!(edited.document(), old.document());
    w.execute(Command::Move {
        target: Target::End,
        extend: false,
    })?;
    assert_eq!(w.group().preview(), Some(edited));
    w.execute(Command::Insert("!".into()))?;
    assert!(w.current().dirty());
    assert_eq!(w.group().preview(), None);
    let next = w.open(&b, Preview)?;
    assert_eq!(w.group().order(), &[pinned, edited, next]);
    assert_eq!(w.open(&a, Preview)?, edited);
    assert_eq!(w.current().document().text(), "a!");
    assert_eq!(w.group().preview(), Some(next));
    Ok(())
}

#[test]
fn p03_cycle_is_reversible_and_does_not_reorder_tabs() -> Result {
    let (_dir, paths) = files()?;
    let mut w = Workspace::default();
    let a = w.open(&paths[0], Permanent)?;
    let b = w.open(&paths[1], Permanent)?;
    let c = w.open(&paths[2], Permanent)?;
    for view in [c, a, b] {
        assert!(w.focus(view));
    }
    let candidate = w.group().cycle(None, 1);
    assert_eq!(candidate, a);
    assert_eq!(w.active(), b);
    assert!(w.focus(candidate));
    let cancelled = w.group().cycle(None, 1);
    assert_eq!(cancelled, b);
    assert_eq!(w.group().cycle(Some(cancelled), -1), a);
    assert_eq!(w.group().cycle(None, -1), c);
    assert_eq!(w.active(), a);
    assert_eq!(w.group().recent(), &[a, b, c]);
    assert_eq!(w.group().order(), &[a, b, c]);
    let second = w.split();
    assert_eq!(w.group().recent(), &[second]);
    assert!(w.focus_group(a.group()));
    assert_eq!(w.group().recent(), &[a, b, c]);
    Ok(())
}

#[test]
fn p05_share_history_keep_line_150_and_save_from_remaining_view() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("edición 🌍.txt");
    let original = "e\u{301} 🌍\r\n".repeat(200);
    fs::write(&path, &original)?;
    let mut w = Workspace::default();
    let left = w.open(&path, Permanent)?;
    let right = w.split();
    assert_ne!(left.group(), right.group());
    assert_eq!(left.document(), right.document());
    assert_eq!(w.documents().len(), 1);
    w.execute(Command::Move {
        target: Target::Rows(149),
        extend: false,
    })?;
    let pos = w.current().selection().head;
    w.select(Selection {
        anchor: Position(pos.0 + 3),
        head: pos,
    })?;
    assert!(w.focus(left));
    w.execute(Command::Insert("👩🏽‍💻".into()))?;
    let active = w.current().selection();
    let inactive = w.view(right).ok_or("falta vista")?;
    assert_eq!(inactive.row()?, 149);
    assert_eq!(inactive.selection().head, Position(pos.0 + 1));
    assert_eq!(
        inactive.visible_lines(0..1).next().map(|(_, l)| l.text),
        Some("👩🏽‍💻e\u{301} 🌍")
    );
    assert_eq!(w.active(), left);
    assert_eq!(w.current().selection(), active);
    assert!(w.focus(right));
    assert_eq!(w.current().selected()?, "e\u{301} 🌍");
    w.execute(Command::Undo)?;
    assert_eq!(w.current().document().text(), original);
    assert!(w.focus(left));
    w.execute(Command::Insert("y".into()))?;
    assert!(!w.needs_confirmation());
    w.close_confirmed();
    assert_eq!(w.groups().len(), 1);
    assert_eq!(w.active(), right);
    assert!(w.needs_confirmation());
    assert!(w.next_dirty(Some(left.document())).is_none());
    w.save(&path)?;
    assert_eq!(fs::read_to_string(&path)?, format!("y{original}"));
    assert!(!w.needs_confirmation());
    w.execute(Command::Undo)?;
    assert_eq!(w.current().document().text(), original);
    Ok(())
}

#[test]
fn removing_earlier_document_and_group_preserves_remaining_identities() -> Result {
    let (_dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Permanent)?;
    let shared = w.open(&b, Permanent)?;
    let right = w.split();
    w.execute(Command::Insert("é".into()))?;
    let last = w.open(&c, Preview)?;
    assert!(w.focus(first));
    w.close_confirmed();
    assert_eq!(w.active(), shared);
    w.close_confirmed();
    assert!(!w.focus_group(shared.group()));
    assert_eq!(w.active(), last);
    assert_eq!(w.group().order(), &[right, last]);
    assert_eq!(w.group().recent(), &[last, right]);
    assert_eq!(w.group().preview(), Some(last));
    assert!(w.focus(right));
    assert_eq!(w.current().cursor()?, (0, 1));
    assert_eq!(w.current().document().text(), "éb");
    w.execute(Command::Undo)?;
    assert_eq!(w.current().document().text(), "b");
    assert_eq!(w.documents().len(), 2);
    Ok(())
}

#[test]
fn reopening_in_same_group_rejects_stale_view_events() -> Result {
    let (_dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let left = w.open(&a, Permanent)?;
    let old = w.split();
    let second = w.open(&b, Preview)?;
    assert!(w.focus(old));
    w.close_confirmed();
    assert_eq!(w.active(), second);
    let reopened = w.open(&a, Preview)?;
    assert_eq!(reopened.group(), old.group());
    assert_eq!(reopened.document(), left.document());
    assert_ne!(reopened, old);
    assert!(w.view(old).is_none());
    assert!(!w.focus(old));
    w.pin(old);
    assert_eq!(w.group().order(), &[reopened]);
    assert_eq!(w.group().preview(), Some(reopened));
    assert!(w.focus(left));
    w.execute(Command::Insert("y".into()))?;
    assert!(w.focus(reopened));
    assert_eq!(w.group().preview(), None);
    let other = w.open(&c, Preview)?;
    assert_eq!(w.group().order(), &[reopened, other]);
    assert_eq!(w.next_dirty(None), Some(left));
    assert_eq!(w.next_dirty(Some(left.document())), None);
    Ok(())
}

#[test]
fn failed_open_or_conflicting_save_keeps_the_documents_intact() -> Result {
    let (dir, [a, b, _]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Preview)?;
    assert!(w.open(&dir.path().join("missing"), Preview).is_err());
    assert_eq!(w.group().preview(), Some(first));
    let alias = dir.path().join(".").join("a.txt");
    assert_eq!(w.open(&alias, Permanent)?, first);
    assert_eq!(w.group().preview(), None);
    let second = w.open(&b, Permanent)?;
    w.execute(Command::Insert("x".into()))?;
    assert!(matches!(w.save(&alias), Err(Error::PathInUse)));
    assert_eq!(w.active(), second);
    assert!(w.current().dirty());
    assert_eq!(fs::read_to_string(&a)?, "a");
    assert_eq!(fs::read_to_string(&b)?, "b");
    let saved = dir.path().join("nuevo.txt");
    w.save(&saved)?;
    assert_eq!(w.open(&saved, Permanent)?, second);
    assert_ne!(w.open(&b, Permanent)?.document(), second.document());
    Ok(())
}

#[test]
fn deleted_file_stays_reserved_until_its_document_moves() -> Result {
    let (dir, [a, b, _]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Permanent)?;
    w.execute(Command::Insert("🌍".into()))?;
    let second = w.open(&b, Beside)?;
    w.execute(Command::Insert("京".into()))?;
    let sub = dir.path().join("sub");
    fs::create_dir(&sub)?;
    let alias = sub.join("..").join("a.txt");
    fs::remove_file(&a)?;

    assert!(matches!(w.save(&alias), Err(Error::PathInUse)));
    assert!(!a.try_exists()?);
    assert_eq!(w.active(), second);
    assert_eq!(w.current().document().text(), "京b");
    assert!(w.current().dirty());
    assert_eq!(w.open(&b, Permanent)?, second);
    assert!(w.focus(first));
    assert!(w.current().dirty());
    assert_eq!(w.current().document().text(), "🌍a");
    assert!(matches!(
        w.save(&a),
        Err(Error::Edit(vrs_editor::Error::ExternalChange))
    ));
    let copy = dir.path().join("copia.txt");
    w.save(&copy)?;
    assert!(w.focus(second));
    w.save(&alias)?;
    assert_eq!(w.open(&a, Permanent)?, second);
    assert_eq!(fs::read_to_string(a)?, "京b");
    assert_eq!(fs::read_to_string(b)?, "b");
    assert_eq!(fs::read_to_string(copy)?, "🌍a");
    Ok(())
}

#[test]
fn last_close_keeps_a_fresh_editable_document() -> Result {
    let mut w = Workspace::default();
    let old = w.active();
    w.execute(Command::Insert("x".into()))?;
    assert!(w.needs_confirmation());
    w.close_confirmed();
    assert_ne!(w.active().document(), old.document());
    assert_eq!(w.group().order(), &[w.active()]);
    assert_eq!(w.group().recent(), &[w.active()]);
    assert_eq!(w.documents().len(), 1);
    assert!(!w.focus(old));
    assert!(matches!(
        w.show_document(old.document(), Permanent),
        Err(Error::Closed)
    ));
    w.execute(Command::Undo)?;
    assert_eq!(w.current().document().text(), "");
    Ok(())
}

#[test]
fn untitled_numbers_are_reused_only_after_save_or_last_close() -> Result {
    let (dir, [a, b, _]) = files()?;
    let mut w = Workspace::default();
    w.open(&a, Permanent)?;
    w.open(&b, Permanent)?;
    let first = w.new_document();
    w.execute(Command::Insert("東京".into()))?;
    let second = w.new_document();
    let third = w.new_document();
    assert_eq!(w.untitled_number(first.document()), Some(1));
    assert_eq!(w.untitled_number(second.document()), Some(2));
    assert_eq!(w.untitled_number(third.document()), Some(3));
    assert!(w.focus(second));
    w.close_confirmed();
    let replacement = w.new_document();
    assert_ne!(replacement.document(), second.document());
    assert!(!w.focus(second));
    assert_eq!(w.untitled_number(replacement.document()), Some(2));
    let shared = w.split();
    assert_eq!(w.untitled_number(shared.document()), Some(2));
    w.close_confirmed();
    let fourth = w.new_document();
    assert_eq!(w.untitled_number(fourth.document()), Some(4));
    assert!(w.focus(first));
    assert!(w.save(&b).is_err());
    assert_eq!(w.untitled_number(first.document()), Some(1));
    assert_eq!(w.current().document().text(), "東京");
    w.save(&dir.path().join("文字.txt"))?;
    assert_eq!(w.untitled_number(first.document()), None);
    let next = w.new_document();
    assert_eq!(w.untitled_number(next.document()), Some(1));
    assert_eq!(w.untitled_number(third.document()), Some(3));
    Ok(())
}

#[test]
fn explicit_new_converts_empty_placeholder_to_a_real_tab() -> Result {
    let (_dir, [a, _, _]) = files()?;
    let mut w = Workspace::default();
    for _ in 0..2 {
        assert!(w.initial_blank());
        let first = w.new_document();
        assert!(!w.initial_blank());
        assert_eq!(w.untitled_number(first.document()), Some(1));
        assert_eq!(w.group().order(), &[first]);
        let opened = w.open(&a, Permanent)?;
        assert_eq!(w.group().order(), &[first, opened]);
        w.close_confirmed();
        w.close_confirmed();
        assert!(!w.focus(first));
        assert_eq!(w.untitled_number(first.document()), None);
    }
    Ok(())
}

#[test]
fn beside_opens_only_the_target_and_reuses_the_immediate_neighbor() -> Result {
    let (_dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Preview)?;
    let second = w.open(&b, Beside)?;
    assert_eq!(w.groups().len(), 2);
    assert_eq!(w.groups()[0].preview(), Some(first));
    assert_eq!(w.group().order(), &[second]);
    assert_eq!(w.group().preview(), None);
    let third = w.open(&c, Beside)?;
    assert_eq!(w.groups().len(), 3);
    assert!(w.focus(first));
    let neighbor = w.open(&c, Beside)?;
    assert_eq!(neighbor.group(), second.group());
    assert_eq!(neighbor.document(), third.document());
    assert_eq!(w.groups().len(), 3);
    assert_eq!(w.group().order(), &[second, neighbor]);
    w.close_confirmed();
    assert_eq!(w.active(), second);
    assert!(w.focus(first));
    assert_eq!(w.open(&b, Beside)?, second);
    assert_eq!(w.group().order(), &[second]);
    Ok(())
}

#[test]
fn beside_shares_unsaved_text_and_preserves_the_original_view() -> Result {
    let (_dir, [a, b, _]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Permanent)?;
    w.execute(Command::Insert("!".into()))?;
    let selection = w.current().selection();
    let second = w.open(&a, Beside)?;
    assert_ne!(first, second);
    assert_eq!(w.documents().len(), 1);
    assert_eq!(w.current().document().text(), "!a");
    w.execute(Command::Move {
        target: Target::End,
        extend: false,
    })?;
    assert_ne!(w.current().selection(), selection);
    assert!(!w.needs_confirmation());
    assert!(w.focus(first));
    assert_eq!(w.current().selection(), selection);
    assert_eq!(w.open(&b, Beside)?.group(), second.group());
    assert_eq!(fs::read_to_string(a)?, "a");
    Ok(())
}

#[test]
fn failed_side_open_does_not_move_focus_or_create_a_group() -> Result {
    let (_dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Permanent)?;
    fs::write(&c, [0xff])?;
    assert!(w.open(&c, Beside).is_err());
    assert_eq!(w.groups().len(), 1);
    assert_eq!(w.active(), first);
    let other = w.open(&b, Beside)?;
    assert!(w.focus(first));
    assert!(w.open(&c, Beside).is_err());
    assert_eq!(w.active(), first);
    assert_eq!(w.groups()[1].current(), other);
    assert_eq!(w.documents().len(), 2);
    Ok(())
}

#[test]
fn recent_files_span_groups_and_survive_close_without_retaining_editors() -> Result {
    let (dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Permanent)?;
    let second = w.open(&b, Beside)?;
    let last = w.open(&c, Preview)?;
    assert!(w.focus(first));
    w.split();
    assert_eq!(w.recent_files().len(), 3);
    assert!(w.focus(last));
    w.close_confirmed();
    assert!(!w.focus(last));
    assert!(w.editor(last.document()).is_none());
    assert!(w.focus(second));
    let names = |w: &Workspace| {
        w.recent_files()
            .map(|(_, path)| path.to_owned())
            .collect::<Vec<_>>()
    };
    let expected = vec![b.canonicalize()?, c.canonicalize()?, a.canonicalize()?];
    assert_eq!(names(&w), expected);
    w.new_document();
    assert!(w.save(dir.path()).is_err());
    assert_eq!(names(&w), expected);
    let new = dir.path().join("nuevo.txt");
    w.save(&new)?;
    assert_eq!(names(&w)[0], new.canonicalize()?);
    Ok(())
}

#[test]
fn p02_previews_follow_the_active_tab_without_reordering_recent_views() -> Result {
    let (dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Permanent)?;
    let middle = w.open(&b, Permanent)?;
    let last = w.open(&c, Permanent)?;
    let [e, f, g] = ["e.txt", "f.txt", "g.txt"].map(|name| dir.path().join(name));
    for path in [&e, &f, &g] {
        fs::write(path, "preview")?;
    }

    assert!(w.focus(first));
    let old = w.open(&e, Preview)?;
    assert_eq!(w.group().order(), &[first, old, middle, last]);
    assert!(w.focus(middle));
    let right = w.open(&f, Preview)?;
    assert_eq!(w.group().order(), &[first, middle, right, last]);
    assert!(!w.focus(old));
    assert!(w.focus(first));
    let left = w.open(&g, Preview)?;
    assert_eq!(w.group().order(), &[first, left, middle, last]);
    assert_eq!(w.group().recent(), &[left, first, middle, last]);
    assert!(!w.focus(right));
    assert_eq!(w.documents().len(), 4);

    // Si la propia vista previa estaba activa, conservar su hueco.
    let replacement = w.open(&e, Preview)?;
    assert_eq!(w.group().order(), &[first, replacement, middle, last]);
    assert!(w.focus(middle));
    assert_eq!(w.group().cycle(None, 1), replacement);
    assert_eq!(w.open(&e, Permanent)?, replacement);
    assert_eq!(w.group().preview(), None);
    assert_eq!(w.group().order(), &[first, replacement, middle, last]);
    Ok(())
}

#[test]
fn insertion_uses_each_groups_own_current_view() -> Result {
    let (_dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let left = w.open(&a, Permanent)?;
    let right = w.split();
    let end = w.open(&b, Permanent)?;
    assert!(w.focus(right));
    assert!(w.focus(left));
    let other = w.open(&c, Beside)?;
    assert_eq!(w.group().order(), &[right, other, end]);
    assert_eq!(w.group().recent(), &[other, right, end]);
    assert!(w.focus(left));
    let last = w.open(&b, Permanent)?;
    assert!(w.focus(left));
    let untitled = w.new_document();
    assert_eq!(w.group().order(), &[left, untitled, last]);
    assert_eq!(w.groups()[1].order(), &[right, other, end]);
    Ok(())
}

#[test]
fn visible_order_wraps_at_group_or_window_and_preserves_selections() -> Result {
    use vrs_workspace::TabScope::{Group, Window};
    let (_dir, [a, b, c]) = files()?;
    let mut w = Workspace::default();
    let first = w.open(&a, Permanent)?;
    let middle = w.open(&b, Permanent)?;
    let last = w.open(&c, Permanent)?;
    assert!(w.focus(first));
    assert!(w.focus(middle));
    w.next_editor(Window);
    assert_eq!(w.active(), last);
    assert_eq!(w.group().cycle(None, 1), middle);
    w.next_editor(Window);
    assert_eq!(w.active(), first);
    let right = w.split();
    w.execute(Command::SelectAll)?;
    w.previous_editor(Group);
    w.next_editor(Group);
    assert_eq!(w.active(), right);
    let preview = w.open(&b, Preview)?;
    w.next_editor(Group);
    assert_eq!(w.active(), right);
    w.previous_editor(Group);
    assert_eq!(w.active(), preview);
    assert_eq!(w.group().preview(), Some(preview));
    w.next_editor(Window);
    assert_eq!(w.active(), first);
    assert_eq!(w.current().selected()?, "");
    w.previous_editor(Window);
    assert_eq!(w.active(), preview);
    w.previous_editor(Window);
    assert_eq!(w.active(), right);
    assert_eq!(w.current().selected()?, "a");
    w.previous_editor(Window);
    assert_eq!(w.active(), last);
    assert_eq!(w.group().order(), &[first, middle, last]);
    w.next_editor(Window);
    assert_eq!(w.active(), right);
    assert_eq!(w.group().recent(), &[right, preview]);
    Ok(())
}
