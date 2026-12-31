use super::{
    ffi::{Button, Choice, Input, Task},
    *,
};
use std::fs;
use vrs_commands::Platform;
type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn key(button: Button, text: &str) -> Input {
    Input {
        button,
        text: text.into(),
        ctrl: false,
        shift: false,
        alt: false,
        meta: false,
        page: 26,
    }
}

fn shortcut(button: Button) -> Input {
    let mac = Platform::current() == Platform::MacOS;
    Input {
        ctrl: !mac,
        meta: mac,
        ..key(button, "")
    }
}

#[test]
fn alt_shortcuts_do_not_type_the_fallback_character() -> Result {
    let mut s = session();
    let view = s.tabs.active().token();
    s.insert(view, "café 🌍")?;
    s.press(view, shortcut(Button::A))?;
    for ctrl in [true, false] {
        let input = Input {
            ctrl,
            alt: true,
            ..key(Button::Num2, "2")
        };
        let task = s.press(view, input)?.task;
        if !ctrl && Platform::current() == Platform::MacOS {
            assert!(task == Task::Reveal);
        } else {
            assert!(task == Task::Ignored);
            assert_eq!(s.selected(view)?, "café 🌍");
        }
    }
    Ok(())
}

#[test]
fn split_targets_the_requested_view_even_in_an_inactive_group() -> Result {
    use ffi::TabAction;

    let mut s = session();
    let first = s.tabs.active();
    s.insert(first.token(), "origen 🦀")?;
    s.press(first.token(), shortcut(Button::A))?;
    let keyboard = s.press(first.token(), shortcut(Button::Backslash))?;
    assert_eq!(keyboard.task, Task::Split);
    assert_eq!(keyboard.split_from, first.token());
    let right = s.tabs.active();
    s.command("workbench.action.files.newUntitledFile")?;
    let other = s.tabs.active();
    s.insert(other.token(), "otro")?;

    let button = s.tab(first.token(), TabAction::Split)?;
    assert_eq!(button.task, Task::Split);
    assert_eq!(button.split_from, first.token());
    let middle = s.tabs.active();
    assert_ne!(middle, first);
    assert_eq!(middle.document(), first.document());
    assert_eq!(s.selected(middle.token())?, "origen 🦀");
    let panes = s.panes(false)?;
    assert_eq!(panes.len(), 3);
    assert_eq!(panes[1].token, middle.token());
    assert_eq!(panes[2].token, other.token());
    assert_eq!(s.visible(other.token(), 0, 1), ["otro"]);

    s.tab(middle.token(), TabAction::Close)?;
    s.tab(right.token(), TabAction::Focus)?;
    assert!(s.tab(middle.token(), TabAction::Split).is_err());
    assert_eq!(s.tabs.active(), right);
    assert_eq!(s.tabs.groups().len(), 2);
    let menu = s.command("workbench.action.splitEditor")?;
    assert_eq!(menu.task, Task::Split);
    assert_eq!(menu.split_from, right.token());
    Ok(())
}

#[test]
fn p05_split_edits_and_saved_bytes_use_the_same_document() -> Result {
    let dir = tempfile::tempdir()?;
    let file = dir.path().join("a.txt");
    let initial = "café e\u{301} 👩🏽‍💻\r\n".repeat(200);
    fs::write(&file, &initial)?;
    let mut s = session();
    s.open_file(file.to_str().unwrap())?;
    let first = s.tabs.active().token();
    s.press(first, shortcut(Button::Backslash))?;
    let second = s.tabs.active().token();
    assert_ne!(first, second);
    assert!(s.line_target(first, ":150").is_err());
    s.progress(true);
    let jump = s.line_target(second, ":150")?;
    assert!(jump.valid && !jump.pending && !jump.explicit_column);
    assert_eq!(s.panes(false)?[1].head.row, 0);
    s.point(second, jump.position, false)?;
    s.press(second, shortcut(Button::Num1))?;
    s.press(first, shortcut(Button::Home))?;
    s.press(first, key(Button::Z, "z"))?;
    let panels = s.panes(false)?;
    assert_eq!(panels.len(), 2);
    assert_eq!(panels[1].head.row, 149);
    assert_eq!(panels[1].head.column, 0);
    assert!(panels.iter().all(|p| p.dirty && p.state.revision == 1));
    for view in [first, second] {
        let update = s.row_update(view, 0);
        assert!(update.single && update.row == 0);
        assert!(!s.row_update(view, 1).single);
    }
    assert_eq!(s.visible(second, 0, 1), s.visible(first, 0, 1));
    s.press(first, shortcut(Button::Num2))?;
    s.press(second, shortcut(Button::Z))?;
    assert_eq!(s.tabs.current().document().text(), initial);
    s.press(second, shortcut(Button::Num1))?;
    s.press(first, shortcut(Button::Home))?;
    s.press(first, key(Button::Y, "y"))?;
    assert_eq!(s.press(first, shortcut(Button::W))?.task, Task::Refresh);
    assert_eq!(s.panes(false)?.len(), 1);
    assert!(s.press(first, key(Button::Other, "x")).is_err());
    assert!(s.visible(first, 0, 1).is_empty());
    assert!(!s.row_update(first, 2).single);
    assert!(!s.row_update(second, 0).single);
    assert!(s.row_update(second, 2).single);
    assert!(s.press(second, shortcut(Button::S))?.saved);
    assert_eq!(fs::read_to_string(file)?, format!("y{initial}"));
    assert_eq!(s.close_window()?.task, Task::Exit);
    Ok(())
}

#[test]
fn confirm_save_as_and_failed_write_keep_last_view_and_selection() -> Result {
    let dir = tempfile::tempdir()?;
    let mut s = session();
    let view = s.tabs.active().token();
    s.press(view, key(Button::Other, "ñ🦀"))?;
    s.press(view, shortcut(Button::A))?;
    let close = s.press(view, shortcut(Button::W))?;
    assert_eq!(close.task, Task::Confirm);
    assert!(s.press(view, key(Button::X, "x")).is_err());
    assert!(s.close_window().is_err());
    s.answer(close.question, Choice::Cancel, "")?;
    let next = s.close_window()?;
    assert!(s.answer(close.question, Choice::Discard, "").is_err());
    let save = s.answer(next.question, Choice::Save, "")?;
    assert_eq!(save.task, Task::SaveAs);
    assert!(s.confirmation_target(save.question).is_err());
    assert!(
        s.answer(save.question, Choice::Path, dir.path().to_str().unwrap())
            .is_err()
    );
    assert_eq!(s.tabs.current().selected()?, "ñ🦀");
    assert!(s.tabs.current().dirty());
    let save = s.press(view, shortcut(Button::S))?;
    s.answer(save.question, Choice::Path, "")?;
    assert!(s.tabs.current().dirty());
    let close = s.close_window()?;
    let save = s.answer(close.question, Choice::Save, "")?;
    let file = dir.path().join("ejemplo");
    let final_step = s.answer(save.question, Choice::Path, file.to_str().unwrap())?;
    assert_eq!(final_step.task, Task::Exit);
    assert!(final_step.saved);
    assert_eq!(fs::read_to_string(file)?, "ñ🦀");
    Ok(())
}

#[test]
fn save_during_close_cannot_claim_a_deleted_file_from_another_tab() -> Result {
    let dir = tempfile::tempdir()?;
    let file = dir.path().join("東京.txt");
    fs::write(&file, "primero")?;
    let mut s = session();
    s.open_file(file.to_str().unwrap())?;
    let first = s.tabs.active();
    s.command("workbench.action.files.newUntitledFile")?;
    let second = s.tabs.active();
    s.insert(second.token(), "segundo 🦀")?;
    s.press(second.token(), shortcut(Button::A))?;
    fs::remove_file(&file)?;
    let close = s.close_window()?;
    assert_eq!(close.task, Task::Confirm);
    let save = s.answer(close.question, Choice::Save, "")?;
    assert_eq!(save.task, Task::SaveAs);
    assert!(matches!(
        s.answer(save.question, Choice::Path, file.to_str().unwrap()),
        Err(Error::App(vrs_app::Error::Save(
            vrs_workspace::Error::PathInUse
        )))
    ));
    assert!(!file.try_exists()?);
    assert_eq!(s.tabs.active(), second);
    assert!(s.tabs.current().dirty());
    assert_eq!(s.tabs.current().selected()?, "segundo 🦀");
    assert_eq!(
        s.tabs
            .editor(first.document())
            .ok_or("falta la primera pestaña")?
            .document()
            .text(),
        "primero"
    );
    let retry = s.press(second.token(), shortcut(Button::S))?;
    assert_eq!(retry.task, Task::SaveAs);
    let copy = dir.path().join("otro.txt");
    assert!(
        s.answer(retry.question, Choice::Path, copy.to_str().unwrap())?
            .saved
    );
    assert_eq!(fs::read_to_string(copy)?, "segundo 🦀");
    assert_eq!(s.close_window()?.task, Task::Exit);
    Ok(())
}

#[test]
fn hit_test_does_not_split_graphemes_or_switch_to_a_closed_view() -> Result {
    let mut s = session();
    let view = s.tabs.active().token();
    s.set_indentation(view, false, 4)?;
    let emoji = "👩🏽‍💻";
    let end = emoji.encode_utf16().count();
    let pos = |column| ffi::Point { row: 0, column };
    s.press(view, key(Button::Other, &format!("{emoji}a\u{301}אב")))?;
    s.press(view, key(Button::Tab, ""))?;
    s.press(view, key(Button::Other, "texto"))?;
    for column in [1, 2, 4, end + 1] {
        assert!(matches!(
            s.point(view, pos(column), false),
            Err(Error::Position)
        ));
    }
    s.point(view, pos(end), false)?;
    s.point(view, pos(0), true)?;
    assert_eq!(s.tabs.current().selected()?, emoji);
    let panels = s.panes(false)?;
    assert_eq!(panels[0].anchor.column, end);
    assert_eq!(panels[0].head.column, 0);
    s.press(view, key(Button::Delete, ""))?;
    assert_eq!(s.visible(view, 0, 1), ["a\u{301}אב\ttexto"]);
    s.press(view, shortcut(Button::Backslash))?;
    s.press(s.tabs.active().token(), shortcut(Button::W))?;
    let close = s.press(view, shortcut(Button::W))?;
    s.answer(close.question, Choice::Discard, "")?;
    assert!(s.point(view, pos(0), false).is_err());
    assert_eq!(s.tabs.current().document().text(), "");
    Ok(())
}

#[test]
fn tree_rejects_stale_rows_and_preserves_dirty_previews() -> Result {
    let dir = tempfile::tempdir()?;
    fs::create_dir(dir.path().join("src"))?;
    fs::write(dir.path().join("src/例.txt"), "例")?;
    fs::write(dir.path().join("a"), "a")?;
    fs::write(dir.path().join("b"), "b")?;
    let mut s = session();
    let question = s.command("workbench.action.files.openFolder")?;
    assert_eq!(question.task, Task::Folder);
    assert_eq!(
        s.answer(
            question.question,
            Choice::Path,
            dir.path().to_str().unwrap()
        )?
        .task,
        Task::Project
    );
    let gen1 = s.tree().generation;
    s.explore(gen1, 1, false)?;
    let old = s.tabs.active().token();
    s.explore(gen1, 2, false)?;
    assert!(s.tab(old, ffi::TabAction::Focus).is_err());
    assert_eq!(s.tabs.group().order().len(), 1);
    s.explore(gen1, 0, false)?;
    assert!(s.explore(gen1, 1, false).is_err());
    let tree = s.tree();
    assert_eq!(tree.nodes[1].name, "例.txt");
    assert_eq!(tree.nodes[1].depth, 1);
    s.explore(tree.generation, 1, false)?;
    let pinned = s.tabs.active().token();
    s.tab(pinned, ffi::TabAction::Pin)?;
    s.explore(tree.generation, 2, false)?;
    let dirty = s.tabs.active().token();
    s.press(dirty, key(Button::Z, "z"))?;
    s.explore(tree.generation, 3, false)?;
    let tabs = s.group_tabs(s.tabs.group().id().token())?;
    assert_eq!(tabs.len(), 3);
    assert!(!tabs[0].preview && tabs[1].dirty && !tabs[1].preview && tabs[2].preview);
    let close = s.tab(dirty, ffi::TabAction::Close)?;
    assert_eq!(close.task, Task::Confirm);
    s.answer(close.question, Choice::Cancel, "")?;
    assert_eq!(s.visible(dirty, 0, 1), ["za"]);
    assert!(
        s.open_project(dir.path().join("b").to_str().unwrap())
            .is_err()
    );
    assert_eq!(s.tree().generation, tree.generation);
    s.reload()?;
    assert!(s.explore(tree.generation, 2, true).is_err());
    Ok(())
}

#[test]
fn cycle_is_scoped_to_group_and_commits_on_release() -> Result {
    let mut s = session();
    let step = |shift| Input {
        ctrl: true,
        shift,
        ..key(Button::Tab, "")
    };
    s.command("workbench.action.files.newUntitledFile")?;
    s.command("workbench.action.files.newUntitledFile")?;
    let middle = s.tabs.active();
    s.command("workbench.action.files.newUntitledFile")?;
    let active = s.tabs.active();
    let before = s.tabs.group().recent().to_vec();
    s.press(active.token(), step(false))?;
    assert_eq!(s.recent()?[1].token, middle.token());
    assert!(s.recent()?[1].selected);
    s.press(active.token(), step(false))?;
    assert!(s.recent()?[2].selected);
    s.press(active.token(), key(Button::Z, "z"))?;
    assert!(!s.tabs.current().dirty());
    s.press(active.token(), key(Button::Escape, ""))?;
    assert!(!s.finish_cycle(true)?);
    assert_eq!(s.tabs.group().recent(), before);
    s.press(active.token(), step(true))?;
    assert!(s.recent()?[2].selected);
    s.finish_cycle(false)?;
    s.press(active.token(), step(false))?;
    assert!(s.finish_cycle(true)?);
    assert_eq!(s.tabs.active(), middle);
    s.command("workbench.action.splitEditor")?;
    let other = s.tabs.active().token();
    s.press(other, step(false))?;
    assert_eq!(s.recent()?.len(), 1);
    let close = ffi::TabAction::CloseRecent;
    assert!(s.tab(middle.token(), close).is_err());
    assert_eq!(s.tabs.active().token(), other);
    assert_eq!(s.tab(other, close)?.task, Task::Refresh);
    assert!(s.recent()?.is_empty());
    assert_eq!(s.tabs.active(), middle);
    assert!(!s.finish_cycle(true)?);
    Ok(())
}

#[test]
fn reader_lines_include_lf_and_accept_both_units_of_an_emoji() -> Result {
    let mut s = session();
    let token = s.tabs.active().token();
    let input = "a\r🌍\r\n\ne\u{301}\u{2028}b\n";
    s.insert(token, input)?;
    let before = s.progress(false);
    for (range, expected) in [
        (0..6, "a\r🌍\r\n"),
        (6..7, "\n"),
        (7..12, "e\u{301}\u{2028}b\n"),
        (12..13, ""),
    ] {
        let start = range.start;
        for at in range {
            let line = s.text_line(token, at, ffi::LineQuery::Current)?;
            assert!(line.found);
            assert_eq!(line.start, start);
            assert_eq!(line.text, expected);
        }
    }
    for invalid in [13, usize::MAX] {
        assert!(
            s.text_line(token, invalid, ffi::LineQuery::Current)
                .is_err()
        );
    }
    assert!(s.text_line(usize::MAX, 0, ffi::LineQuery::Current).is_err());
    assert_eq!(s.progress(false).revision, before.revision);
    assert_eq!(s.progress(false).indexed, before.indexed);
    Ok(())
}

#[test]
fn reader_distinguishes_missing_neighbors_from_an_empty_last_line() -> Result {
    use ffi::LineQuery;
    let mut s = session();
    let token = s.tabs.active().token();
    s.insert(token, "a\r\n🌍\n\ne\u{301}\n")?;
    let before = s.progress(false);
    for (at, query, expected) in [
        (0, LineQuery::Previous, None),
        (2, LineQuery::Following, Some((3, "🌍\n"))),
        (4, LineQuery::Previous, Some((0, "a\r\n"))),
        (4, LineQuery::Following, Some((6, "\n"))),
        (6, LineQuery::Previous, Some((3, "🌍\n"))),
        (6, LineQuery::Following, Some((7, "e\u{301}\n"))),
        (8, LineQuery::Previous, Some((6, "\n"))),
        (9, LineQuery::Following, Some((10, ""))),
        (10, LineQuery::Following, None),
        (10, LineQuery::Previous, Some((7, "e\u{301}\n"))),
    ] {
        let line = s.text_line(token, at, query)?;
        assert_eq!(
            line.found.then_some((line.start, line.text.as_str())),
            expected
        );
    }
    assert_eq!(s.progress(false).revision, before.revision);
    assert_eq!(s.progress(false).indexed, before.indexed);
    Ok(())
}

#[test]
fn access_is_per_view_and_rejects_split_graphemes() -> Result {
    let mut s = session();
    let first = s.tabs.active().token();
    let original = "e\u{301}🦀\r\n例";
    s.insert(first, original)?;
    assert_eq!(s.length(first)?, 7);
    assert_eq!(s.range(first, 2, 4)?, "🦀");
    assert!(s.range(first, 2, 3).is_err());
    assert_eq!(s.offset(first, ffi::Point { row: 1, column: 0 })?, 6);
    assert_eq!(s.location(first, 6)?.row, 1);
    s.command("workbench.action.splitEditor")?;
    let second = s.tabs.active().token();
    for at in [1, 3, 5, 8, usize::MAX] {
        assert!(s.apply_range(first, 0, at, true, "x").is_err());
        assert_eq!(s.tabs.active().token(), second);
        assert_eq!(s.tabs.current().document().text(), original);
    }
    s.apply_range(first, 4, 0, false, "")?;
    assert_eq!(s.offsets(first)?.anchor, 4);
    assert_eq!(s.offsets(second)?.anchor, 7);
    assert_eq!(s.selected(first)?, "e\u{301}🦀");
    assert_eq!(s.selected(second)?, "");
    s.apply_range(first, 0, 4, true, "漢")?;
    assert_eq!(s.visible(second, 0, 2), ["漢", "例"]);
    Ok(())
}

#[test]
fn picker_rejects_cancelled_rows_and_preserves_data_during_chords() -> Result {
    let mut s = session();
    let token = s.tabs.active().token();
    s.insert(token, "texto")?;
    assert_eq!(s.press(token, key(Button::F1, ""))?.task, Task::Palette);
    let en = s.filter(">Toggle Primary Side Bar Visibility")?;
    let es = s.filter(">mostrar u ocultar barra lateral principal")?;
    assert_eq!(en.bindings.len(), 5);
    assert_eq!(es.bindings.len(), 1);
    assert_eq!(en.bindings[0].id, es.bindings[0].id);
    assert!(s.choose(en.generation, 0).is_err());
    assert_eq!(s.choose(es.generation, 0)?.task, Task::Sidebar);
    s.command("workbench.action.showCommands")?;
    let old = s.filter(">undo")?;
    s.cancel_input();
    assert!(s.choose(old.generation, 0).is_err());
    assert_eq!(s.press(token, shortcut(Button::K))?.task, Task::Waiting);
    assert_eq!(s.press(token, shortcut(Button::S))?.task, Task::Keyboard);
    assert!(s.documents.prompt().is_none());
    assert!(s.insert(token, "x").is_err());
    s.cancel_input();
    assert_eq!(s.visible(token, 0, 1), ["texto"]);
    Ok(())
}

fn results(s: &mut Session, generation: u64) -> std::result::Result<Vec<String>, Error> {
    let mut rows = Vec::new();
    let start = std::time::Instant::now();
    loop {
        let update = s.search_update(generation, rows.len())?;
        rows.extend(update.rows);
        if !update.pending {
            return Ok(rows);
        }
        assert!(start.elapsed().as_secs() < 5);
        std::thread::yield_now();
    }
}

#[test]
fn search_keeps_dirty_text_rejects_stale_hits_and_cancels_old_workers() -> Result {
    let dir = tempfile::tempdir()?;
    let a = dir.path().join("a.rs");
    let b = dir.path().join("n\u{303}.rs");
    fs::write(&a, "disco")?;
    fs::write(&b, format!("{}\r\n🌍 café", "x".repeat(10000)))?;
    let mut s = session();
    assert!(s.search("x", true).is_err());
    s.open_project(dir.path().to_str().unwrap())?;
    s.open_file(a.to_str().unwrap())?;
    let token = s.tabs.active().token();
    s.insert(token, "café ")?;
    assert_eq!(s.press(token, shortcut(Button::F))?.task, Task::Find);
    let generation = s.search("café", false)?;
    assert_eq!(results(&mut s, generation)?.len(), 1);
    s.insert(token, "!")?;
    assert!(matches!(s.search_hit(generation, 0), Err(Error::StaleHit)));
    let mut both = shortcut(Button::F);
    both.shift = true;
    assert_eq!(s.search_key(both)?.task, Task::FindProject);
    let old = s.search("x", true)?;
    s.stop_search(false);
    let cancelled = s.search_update(old, 0)?;
    assert!(!cancelled.pending && cancelled.rows.is_empty());
    let current = s.search("café", true)?;
    assert!(s.search_update(old, 0).is_err());
    let rows = results(&mut s, current)?;
    assert_eq!(rows.len(), 2);
    // El sistema de archivos puede devolver la ñ compuesta o descompuesta.
    assert!(rows[0].starts_with("a.rs · "));
    assert!(rows[1].starts_with("ñ.rs · ") || rows[1].starts_with("n\u{303}.rs · "));
    assert!(s.search_hit(generation, 0).is_err());
    assert_eq!(s.search_hit(current, 1)?.task, Task::Reveal);
    assert_eq!(s.tabs.current().path(), Some(b.canonicalize()?.as_path()));
    assert_eq!(s.tabs.current().selected()?, "café");
    s.search_hit(current, 0)?;
    assert!(s.tabs.current().dirty());
    assert_eq!(s.tabs.current().selected()?, "café");
    assert_eq!(fs::read_to_string(a)?, "disco");
    assert_eq!(
        s.press(token, key(Button::Escape, ""))?.task,
        Task::CloseSearch
    );
    s.open_project(dir.path().to_str().unwrap())?;
    assert!(s.search_hit(current, 1).is_err());
    Ok(())
}

#[test]
fn declarative_import_is_atomic_and_commands_never_enter_the_registry() -> Result {
    use ffi::ResourceKind;
    let dir = tempfile::tempdir()?;
    let path = dir.path().to_str().unwrap();
    let source = dir.path().join("ejemplo.rs");
    fs::write(&source, "/* 🦀 */ fn demo() {}\r\n")?;
    let mut s = session();
    s.open_file(source.to_str().unwrap())?;
    let token = s.tabs.active().token();
    let folder = dir.path().join("package.json");
    fs::write(
        &folder,
        r#"{"name":"test","publisher":"example","main":"entry.js","contributes":{"commands":[{"command":"example.run"}]}}"#,
    )?;
    fs::write(dir.path().join("entry.js"), "throw new Error('inactivo')")?;
    let import = s.command("vrs.importExtension")?;
    assert_eq!(import.task, Task::Import);
    s.answer(import.question, Choice::Path, path)?;
    assert!(
        s.resources()
            .entries
            .iter()
            .any(|e| e.label.contains("Inactivo · example.run"))
    );
    assert!(s.command("example.run").is_err());
    let aurora = concat!(env!("CARGO_MANIFEST_DIR"), "/../../examples/aurora");
    let import = s.command("vrs.importExtension")?;
    assert_eq!(
        s.answer(import.question, Choice::Path, aurora)?.task,
        Task::Imported
    );
    let colors = s.colors();
    assert_eq!(colors.background, 0x10152c);
    let syntax = s.highlights(token, 0, 10);
    assert!(!syntax.pending);
    assert!(
        syntax
            .spans
            .iter()
            .any(|span| span.start == 9 && span.length == 2 && span.rgb == 0xff97c2)
    );
    fs::write(&folder, "invalid")?;
    let bad = s.command("vrs.importExtension")?;
    assert!(s.answer(bad.question, Choice::Path, path).is_err());
    assert_eq!(s.colors().version, colors.version);
    let catalog = s.resources();
    let item = catalog
        .entries
        .iter()
        .find(|e| e.label.contains("Prueba unitaria"))
        .unwrap();
    s.resource(catalog.version, item.kind, item.package, item.index)?;
    assert_eq!(s.tabs.current().selected()?, "nombre");
    assert!(
        s.tabs
            .current()
            .document()
            .text()
            .starts_with("#[test]\r\nfn nombre")
    );
    s.command("undo")?;
    s.insert(token, "hola")?;
    s.press(token, key(Button::Tab, "\t"))?;
    assert!(s.tabs.current().document().text().starts_with("println!"));
    s.resource(catalog.version, ResourceKind::DefaultTheme, 0, 0)?;
    assert_eq!(s.colors().background, 0x1f1f1f);
    assert!(
        s.resource(catalog.version, item.kind, item.package, item.index)
            .is_err()
    );
    s.command("workbench.action.files.newUntitledFile")?;
    assert!(
        s.resources()
            .entries
            .iter()
            .all(|e| !matches!(e.kind, ResourceKind::Snippet))
    );
    assert_eq!(fs::read_to_string(source)?, "/* 🦀 */ fn demo() {}\r\n");
    Ok(())
}

fn language_until(
    s: &mut Session,
    done: impl Fn(&ffi::LanguageUpdate) -> bool,
) -> std::result::Result<ffi::LanguageUpdate, Error> {
    let start = std::time::Instant::now();
    loop {
        let update = s.language_update(false)?;
        assert!(update.message.is_empty(), "{}", update.message);
        if done(&update) {
            return Ok(update);
        }
        assert!(start.elapsed().as_secs() < 40);
        std::thread::sleep(std::time::Duration::from_millis(20));
    }
}

#[test]
#[ignore = "Requiere rust-analyzer y Cargo"]
fn real_server_in_qt_session() -> Result {
    let dir = tempfile::tempdir()?;
    let root = dir.path();
    fs::create_dir(root.join("src"))?;
    fs::write(
        root.join("Cargo.toml"),
        "[workspace]\n[package]\nname='prueba'\nversion='0.1.0'\nedition='2021'\n",
    )?;
    let file = root.join("src/lib.rs");
    fs::write(&file, "pub fn saludo() {}\n")?;
    let mut s = session();
    s.open_project(root.to_str().unwrap())?;
    s.open_file(file.to_str().unwrap())?;
    let token = s.tabs.active().token();
    s.insert(token, "fn prueba(){ let _ = \"🌍\"; let x = ; }\n")?;
    assert!(!s.language_update(false)?.running);
    assert!(s.command("editor.action.triggerSuggest").is_err());
    s.command("vrs.toggleRustAnalyzer")?;
    let update = language_until(&mut s, |u| {
        u.problems.iter().any(|msg| msg.starts_with("Error"))
    })?;
    assert!(update.ready);
    let row = update
        .problems
        .iter()
        .position(|msg| msg.starts_with("Error"))
        .unwrap();
    s.problem(update.generation, row)?;
    s.command("undo")?;
    assert!(s.problem(update.generation, row).is_err());
    let prefix = "fn llamada(){ let _ = \"🌍\"; salu";
    s.insert(token, &format!("{prefix}(); }}\n"))?;
    let point = ffi::Point {
        row: 0,
        column: prefix.encode_utf16().count(),
    };
    s.point(token, point, false)?;
    s.command("editor.action.triggerSuggest")?;
    let items = language_until(&mut s, |u| !u.suggestions.is_empty())?;
    let row = items
        .suggestions
        .iter()
        .position(|v| v.starts_with("saludo"))
        .unwrap();
    assert!(s.complete(items.menu + 1, row).is_err());
    s.complete(items.menu, row)?;
    assert!(s.tabs.current().document().text().contains("🌍\"; saludo"));
    s.point(token, point, false)?;
    s.press(token, key(Button::F12, ""))?;
    language_until(&mut s, |u| u.reveal)?;
    assert_eq!(s.tabs.current().selected()?, "saludo");
    s.command("undo")?;
    s.point(token, point, false)?;
    s.command("editor.action.triggerSuggest")?;
    s.insert(token, "xyz")?;
    assert!(s.language_update(false)?.suggestions.is_empty());
    assert!(!s.language.pending());
    s.open_project(root.to_str().unwrap())?;
    assert!(!s.language_update(false)?.running);
    assert!(s.tabs.current().dirty());
    assert_eq!(fs::read_to_string(file)?, "pub fn saludo() {}\n");
    Ok(())
}

#[test]
fn primary_selection_limits_utf16_before_copying_and_preserves_explicit_copy() -> Result {
    let mut s = session();
    let view = s.tabs.active().token();
    assert_eq!(s.primary_selection(view)?, "");
    let limit = "🦀".repeat(32_768);
    s.insert(view, &limit)?;
    s.press(view, shortcut(Button::A))?;
    assert_eq!(s.primary_selection(view)?, limit);
    let large = format!("ñ{limit}");
    s.insert(view, &large)?;
    s.press(view, shortcut(Button::A))?;
    assert_eq!(s.primary_selection(view)?, "");
    assert_eq!(s.selected(view)?, large);
    assert!(s.primary_selection(usize::MAX).is_err());
    Ok(())
}

#[test]
fn drop_respects_modal_input_and_cancels_pending_keys() -> Result {
    let dir = tempfile::tempdir()?;
    let file = dir.path().join("file.txt");
    fs::write(&file, "base")?;
    let paths = || vec![file.to_string_lossy().into_owned()];
    let mut s = session();
    let token = s.tabs.active().token();
    s.insert(token, "sin guardar")?;
    s.command("workbench.action.showCommands")?;
    assert!(s.drop_paths(token, paths()).is_err());
    s.cancel_input();
    let close = s.press(token, shortcut(Button::W))?;
    assert_eq!(close.task, Task::Confirm);
    assert!(s.drop_paths(token, paths()).is_err());
    s.answer(close.question, Choice::Cancel, "")?;
    assert_eq!(s.visible(token, 0, 1), ["sin guardar"]);
    assert_eq!(s.press(token, shortcut(Button::K))?.task, Task::Waiting);
    let outcome = s.drop_paths(token, paths())?;
    assert!(outcome.files && outcome.errors.is_empty() && !outcome.project);
    let active = s.tabs.active().token();
    assert_ne!(active, token);
    assert!(s.drop_paths(token, paths()).is_err());
    assert_eq!(s.tabs.active().token(), active);
    s.insert(active, "x")?;
    assert!(s.press(active, shortcut(Button::S))?.saved);
    assert_eq!(fs::read_to_string(file)?, "xbase");
    s.tab(token, ffi::TabAction::Focus)?;
    assert_eq!(s.visible(token, 0, 1), ["sin guardar"]);
    Ok(())
}

#[test]
fn contrast_theme_separates_line_selection_and_token_overrides() -> Result {
    let mut s = session();
    let original = s.colors();
    assert!(!original.override_selection_foreground);
    assert_eq!(original.line_background, original.background);
    let import = s.command("vrs.importExtension")?;
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../parity/contrast");
    s.answer(import.question, Choice::Path, path)?;
    let palette = s.colors();
    assert_eq!(palette.foreground, 0);
    assert_eq!(palette.selection, 0x001030);
    assert_eq!(palette.inactive_selection, 0x582154);
    assert!(palette.override_selection_foreground);
    assert_eq!(palette.selection_foreground, 0xffffff);
    assert_eq!(palette.active_gutter, 0x000088);
    assert_eq!(palette.line_background, 0xe1f5ff);
    assert_eq!(palette.line_border, 0x004078);
    s.resource(palette.version, ffi::ResourceKind::DefaultTheme, 0, 0)?;
    let reset = s.colors();
    assert!(!reset.override_selection_foreground);
    assert_eq!(reset.inactive_selection, original.inactive_selection);
    Ok(())
}

#[test]
fn untitled_name_is_consistent_across_views_tabs_and_search() -> Result {
    let mut s = session();
    s.command("workbench.action.files.newUntitledFile")?;
    let first = s.tabs.active();
    assert!(!s.panes(false)?[0].blank);
    s.insert(first.token(), "東京")?;
    s.press(first.token(), shortcut(Button::Backslash))?;
    for pane in s.panes(false)? {
        assert_eq!(pane.title, "Untitled-1");
        let tabs = s.group_tabs(pane.group)?;
        assert_eq!(tabs.len(), 1);
        assert_eq!(tabs[0].name, pane.title);
    }
    let search = s.search("東京", false)?;
    let rows = results(&mut s, search)?;
    assert_eq!(rows.len(), 1);
    assert!(rows[0].starts_with("Untitled-1 · "));
    s.stop_search(true);
    s.command("workbench.action.files.newUntitledFile")?;
    let panes = s.panes(false)?;
    assert_eq!(panes[0].title, "Untitled-1");
    assert_eq!(panes[1].title, "Untitled-2");
    Ok(())
}

#[test]
fn close_recent_rejects_stale_requests_and_does_not_activate_a_neighbour() -> Result {
    let mut s = session();
    let step = |button| Input {
        ctrl: true,
        ..key(button, "")
    };
    let close = ffi::TabAction::CloseRecent;
    s.command("workbench.action.files.newUntitledFile")?;
    let first = s.tabs.active().token();
    s.press(first, key(Button::Z, "z"))?;
    s.command("workbench.action.files.newUntitledFile")?;
    let middle = s.tabs.active().token();
    s.command("workbench.action.files.newUntitledFile")?;
    let active = s.tabs.active().token();
    assert!(s.tab(middle, close).is_err());
    for (button, row) in [
        (Button::Tab, 1),
        (Button::ArrowDown, 2),
        (Button::ArrowDown, 0),
        (Button::ArrowUp, 2),
        (Button::ArrowUp, 1),
    ] {
        s.press(active, step(button))?;
        assert!(s.recent()?[row].selected);
        assert_eq!(s.tabs.active().token(), active);
    }
    assert_eq!(s.tab(middle, close)?.task, Task::Refresh);
    assert_eq!(s.recent()?.len(), 2);
    assert!(s.recent()?.iter().all(|row| !row.selected));
    assert!(!s.finish_cycle(true)?);
    assert!(s.tab(middle, close).is_err());
    assert_eq!(s.tabs.active().token(), active);
    s.press(active, step(Button::Tab))?;
    assert!(s.recent()?[0].selected);
    s.press(active, step(Button::ArrowUp))?;
    let prompt = s.tab(first, close)?;
    assert_eq!(prompt.task, Task::Confirm);
    assert!(s.recent()?.is_empty());
    assert!(!s.finish_cycle(true)?);
    s.answer(prompt.question, Choice::Cancel, "")?;
    assert_eq!(s.tabs.current().document().text(), "z");
    assert!(s.tabs.current().dirty());
    s.press(first, step(Button::Tab))?;
    s.press(first, step(Button::Enter))?;
    assert_eq!(s.tabs.active().token(), active);
    assert!(!s.finish_cycle(true)?);
    Ok(())
}

#[test]
fn automatic_reveal_invalidates_snapshots_and_respects_manual_collapse() -> Result {
    let dir = tempfile::tempdir()?;
    let root = dir.path();
    let file = root.join("src/例.txt");
    fs::create_dir(root.join("src"))?;
    fs::write(&file, "a")?;
    let mut s = session();
    s.open_project(root.to_str().unwrap())?;
    let initial = s.tree().generation;
    assert!(!s.tree_focus()?.selected);
    s.open_file(file.to_str().unwrap())?;
    let focus = s.tree_focus()?;
    assert!(focus.selected && focus.row == 1 && focus.generation != initial);
    assert!(s.explore(initial, 0, true).is_err());
    assert_eq!(s.tree().nodes[focus.row].name, "例.txt");
    s.explore(focus.generation, 0, false)?;
    let collapsed = s.tree().generation;
    s.press(s.tabs.active().token(), key(Button::Z, "z"))?;
    let hidden = s.tree_focus()?;
    assert!(!hidden.selected && hidden.generation == collapsed);
    s.command("workbench.action.files.newUntitledFile")?;
    assert!(!s.tree_focus()?.selected);
    let save = s.command("workbench.action.files.saveAs")?;
    let copy = root.join("src/new.txt");
    s.answer(save.question, Choice::Path, copy.to_str().unwrap())?;
    let saved = s.tree_focus()?;
    assert!(saved.selected && saved.generation != collapsed);
    assert_eq!(s.tree().nodes[saved.row].name, "new.txt");
    assert_eq!(s.tree_focus()?.generation, saved.generation);
    Ok(())
}

#[test]
fn explorer_distinguishes_identical_labels_in_separate_directories() -> Result {
    let dir = tempfile::tempdir()?;
    for folder in ["a", "b"] {
        let path = dir.path().join(folder);
        fs::create_dir(&path)?;
        fs::write(path.join("東京.txt"), folder)?;
    }
    let mut s = session();
    s.open_project(dir.path().to_str().unwrap())?;
    // Abrir primero la segunda carpeta para que el índice de la primera no cambie.
    for row in [1, 0] {
        s.explore(s.tree().generation, row, false)?;
    }
    let tree = s.tree();
    assert_eq!(tree.nodes[1].name, tree.nodes[3].name);
    for (row, content) in [(1, "a"), (3, "b"), (1, "a")] {
        s.explore(tree.generation, row, false)?;
        let focus = s.tree_focus()?;
        assert!(focus.selected && focus.row == row);
        assert_eq!(s.tabs.current().document().text(), content);
    }
    Ok(())
}

// APFS exige nombres UTF-8 válidos. Linux también permite dos secuencias
// de bytes distintas que se presentan con el mismo carácter de sustitución.
#[cfg(target_os = "linux")]
#[test]
fn native_paths_distinguish_identical_lossy_labels() -> Result {
    use std::os::unix::ffi::OsStrExt;

    let dir = tempfile::tempdir()?;
    for byte in [0xfe, 0xff] {
        fs::write(dir.path().join(std::ffi::OsStr::from_bytes(&[byte])), "")?;
    }
    let mut s = session();
    s.open_project(dir.path().to_str().unwrap())?;
    let tree = s.tree();
    assert_eq!(tree.nodes[0].name, tree.nodes[1].name);
    for row in [0, 1, 0] {
        s.explore(tree.generation, row, false)?;
        let focus = s.tree_focus()?;
        assert!(focus.selected && focus.row == row);
    }
    Ok(())
}

#[test]
fn quick_prefix_switches_invalidate_results_and_preserve_the_buffer() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("東京.txt");
    fs::write(&path, "uno\ndos")?;
    let mut s = session();
    s.open_file(path.to_str().unwrap())?;
    let token = s.tabs.active().token();
    for id in [
        "workbench.action.gotoLine",
        "workbench.action.showCommands",
        "workbench.action.quickOpen",
    ] {
        s.command(id)?;
        let files = s.filter("東京")?;
        assert_eq!(files.task, Task::Quick);
        assert_eq!(files.rows.len(), 1);
        let menu = s.filter(">Toggle Panel Visibility")?;
        assert_eq!(menu.task, Task::Palette);
        assert_eq!(menu.bindings.len(), 1);
        assert!(s.choose(files.generation, 0).is_err());
        let jump = s.filter(":2")?;
        assert_eq!(jump.task, Task::GoLine);
        assert!(!jump.pending && jump.rows.is_empty());
        assert!(s.choose(menu.generation, 0).is_err());
        assert!(s.insert(token, "x").is_err());
        let again = s.filter("東京")?;
        assert_eq!(again.rows, files.rows);
        assert!(s.choose(files.generation, 0).is_err());
        assert_eq!(s.choose(again.generation, 0)?.task, Task::Refresh);
    }
    assert_eq!(s.tabs.current().document().text(), "uno\ndos");
    Ok(())
}

#[test]
fn similar_commands_preserve_order_identity_and_never_replace_direct_matches() -> Result {
    let mut s = session();
    let token = s.tabs.active().token();
    assert_eq!(
        s.press(token, shortcut(Button::Num0))?.task,
        Task::FocusSide
    );
    for (row, expected) in [
        Task::Sidebar,
        Task::Secondary,
        Task::MoveSide,
        Task::CloseSide,
        Task::FocusSide,
    ]
    .into_iter()
    .enumerate()
    {
        s.command("workbench.action.showCommands")?;
        assert!(
            s.filter(">Toggle Primary Side Bar Unknown")?
                .bindings
                .is_empty()
        );
        let menu = s.filter(">Toggle Primary Side Bar Visibility")?;
        assert_eq!(menu.bindings.len(), 5);
        assert!(!menu.bindings[0].similar);
        assert!(
            menu.bindings[1..]
                .iter()
                .all(|b| b.similar && !b.recent && b.marks.is_empty())
        );
        assert_eq!(s.choose(menu.generation, row)?.task, expected);
    }
    Ok(())
}

#[test]
fn palette_prefers_exact_commands_before_recent_items() -> Result {
    let mut s = session();
    s.command("workbench.action.showCommands")?;
    let expand = s.filter(">Toggle Primary Side Bar Visibility")?;
    let id = &expand.bindings[0].id;
    assert_eq!(s.choose(expand.generation, 0)?.task, Task::Sidebar);
    s.command("workbench.action.quickOpen")?;
    let all = s.filter(">")?;
    assert_eq!(&all.bindings[0].id, id);
    let both = s.filter(">toggle panel")?;
    assert_eq!(both.bindings.len(), 2);
    assert_eq!(both.bindings[0].title, "View: Toggle Maximized Panel");
    assert!(both.bindings[0].keys.is_empty());
    let selected = s.filter(">toggle panel visibility")?;
    assert_eq!(selected.bindings[0].title, "View: Toggle Panel Visibility");
    assert_eq!(s.choose(selected.generation, 0)?.task, Task::Panel);
    s.command("workbench.action.showCommands")?;
    let recent = s.filter(">toggle")?;
    assert_eq!(recent.bindings[0].title, "View: Toggle Panel Visibility");
    assert_eq!(&recent.bindings[1].id, id);
    let empty = s.filter(">zzzzzzzz")?;
    assert!(empty.bindings.is_empty());
    assert!(s.choose(empty.generation, 0).is_err());
    assert!(s.choose(recent.generation, 1).is_err());
    Ok(())
}

#[test]
fn text_notifications_require_consecutive_revisions_and_bounded_data() -> Result {
    let mut model = session();
    let first = model.tabs.active().token();
    model.insert(first, "🌍café")?;
    model.press(first, shortcut(Button::Backslash))?;
    let other = model.tabs.active().token();
    model.apply_range(other, 2, 6, true, "té")?;
    for token in [first, other] {
        let change = model.text_change(token, 1)?;
        assert_eq!(change.start, 2);
        assert_eq!(change.removed, "café");
        assert_eq!(change.inserted, "té");
        for stale in [0, 2, u64::MAX] {
            let change = model.text_change(token, stale)?;
            assert!(change.inserted.is_empty() && change.removed.is_empty());
        }
    }
    model.press(other, shortcut(Button::Z))?;
    let change = model.text_change(first, 2)?;
    assert_eq!(change.start, 2);
    assert_eq!(change.removed, "té");
    assert_eq!(change.inserted, "café");
    model.insert(other, &"a".repeat(65536))?;
    let large = model.text_change(first, 3)?;
    assert!(large.inserted.is_empty() && large.removed.is_empty());
    assert!(model.text_change(usize::MAX, 1).is_err());
    Ok(())
}

#[test]
fn surrounding_text_tracks_the_active_line_and_limits_utf8_before_conversion() -> Result {
    let mut model = session();
    let token = model.tabs.active().token();
    let segment = "👩🏽‍💻東京e\u{301}";
    let units = segment.encode_utf16().count();
    let repeated = segment.repeat(800);
    let prefix = "uno\r\n";
    let document = format!("{prefix}{repeated}\r\nfin");
    model.insert(token, &document)?;
    let start = prefix.encode_utf16().count();
    let end = start + repeated.encode_utf16().count();
    for (anchor, cursor) in [
        (start, start),
        (end, end),
        (end, start),
        (start, end),
        (start + units * 400, start + units * 500),
        (start + units * 500, start + units * 400),
        (end, end + 5),
    ] {
        model.apply_range(token, anchor, cursor, false, "")?;
        let context = model.input_context(token)?;
        assert!(context.text.len() <= 4000);
        assert!(!context.text.contains(['\r', '\n']));
        let left = cursor - context.cursor;
        let right = left + context.text.encode_utf16().count();
        assert_eq!(context.text, model.range(token, left, right)?);
        assert_eq!(
            context.anchor + left,
            if cursor > end {
                cursor
            } else {
                anchor.clamp(left, right)
            }
        );
        if cursor > end {
            assert_eq!(context.text, "fin");
        } else {
            assert!(context.text.len() >= 3997);
        }
    }
    assert_eq!(model.progress(false).revision, 1);
    Ok(())
}

#[test]
fn status_uses_scalars_and_keeps_utf16_points_per_view() -> Result {
    let mut s = session();
    let first = s.tabs.active().token();
    s.insert(first, "a\tb e\u{301} 🌍月🧑‍💻\r\nabc\r\n")?;
    let start = ffi::Point { row: 0, column: 0 };
    s.point(first, start, false)?;
    s.point(first, ffi::Point { row: 0, column: 15 }, true)?;
    let panes = s.panes(false)?;
    assert_eq!(panes[0].head.column, 15);
    assert_eq!(panes[0].status_column, 14);
    assert_eq!(panes[0].selected_scalars, 12);
    s.press(first, shortcut(Button::Backslash))?;
    let second = s.tabs.active().token();
    s.point(second, ffi::Point { row: 1, column: 0 }, false)?;
    s.point(second, start, true)?;
    let panes = s.panes(false)?;
    assert_eq!(panes[0].selected_scalars, 12);
    assert_eq!(panes[1].selected_scalars, 14);
    assert_eq!(panes[1].status_column, 0);
    s.press(second, shortcut(Button::A))?;
    assert_eq!(s.panes(false)?[1].selected_scalars, 19);
    s.point(second, ffi::Point { row: 0, column: 2 }, false)?;
    let panes = s.panes(false)?;
    assert_eq!(panes[1].status_column, 4);
    assert_eq!(panes[1].selected_scalars, 0);
    Ok(())
}

#[test]
fn tab_and_backtab_are_one_edit_per_block() -> Result {
    let mut s = session();
    let view = s.tabs.active().token();
    s.insert(view, "a\r\n🌍")?;
    s.press(view, shortcut(Button::A))?;
    s.press(view, key(Button::Tab, "\t"))?;
    assert_eq!(s.selected(view)?, "    a\r\n    🌍");
    s.press(
        view,
        Input {
            shift: true,
            ..key(Button::Tab, "\t")
        },
    )?;
    assert_eq!(s.selected(view)?, "a\r\n🌍");
    s.press(view, shortcut(Button::Z))?;
    assert_eq!(s.selected(view)?, "    a\r\n    🌍");
    Ok(())
}

#[test]
fn explicit_copy_is_independent_of_primary_and_ime() -> Result {
    let mut s = session();
    let first = s.tabs.active().token();
    s.insert(first, "🌏x\nfin")?;
    let expected = format!("fin{}", s.tabs.current().eol());
    assert_eq!(s.prepare_copy(first)?.text, expected);
    assert_eq!(s.primary_selection(first)?, "");
    assert_eq!(s.selected(first)?, "");
    s.press(first, shortcut(Button::Backslash))?;
    assert!(s.prepare_copy(first).is_err());
    let second = s.tabs.active().token();
    assert_eq!(s.prepare_copy(second)?.text, expected);
    Ok(())
}

#[test]
fn stale_clipboard_acknowledgement_cannot_delete_another_range_or_view() -> Result {
    let mut s = session();
    let first = s.tabs.active().token();
    s.insert(first, "uno\ndos")?;
    let original = s.prepare_copy(first)?;
    assert!(original.line);
    s.press(first, shortcut(Button::A))?;
    assert!(s.copied(&original, true).is_err());
    let selected = s.prepare_copy(first)?;
    assert!(!selected.line);
    s.press(first, shortcut(Button::Backslash))?;
    assert!(s.copied(&selected, true).is_err());
    assert!(s.paste(&selected.target, "x", ffi::ClipMode::Line).is_err());
    let second = s.tabs.active().token();
    let clip = s.prepare_copy(second)?;
    s.insert(second, "1234567")?;
    s.press(second, shortcut(Button::A))?;
    assert!(s.copied(&clip, true).is_err());
    assert_eq!(s.selected(second)?, "1234567");
    Ok(())
}

#[test]
fn paste_uses_metadata_then_falls_back_to_matching_plain_text() -> Result {
    let mut s = session();
    let view = s.tabs.active().token();
    s.insert(view, "abc")?;
    let clip = s.prepare_copy(view)?;
    s.copied(&clip, false)?;
    s.paste(&s.clip_target(view)?, &clip.text, ffi::ClipMode::Unknown)?;
    assert_eq!(s.tabs.current().cursor()?, (1, 3));
    s.press(view, shortcut(Button::Z))?;
    s.paste(&s.clip_target(view)?, &clip.text, ffi::ClipMode::Selection)?;
    assert_eq!(s.tabs.current().cursor()?, (1, 0));
    s.press(view, shortcut(Button::Z))?;
    s.paste(&s.clip_target(view)?, &clip.text, ffi::ClipMode::Line)?;
    assert_eq!(s.tabs.current().cursor()?, (1, 3));
    Ok(())
}

#[test]
fn delayed_paste_preserves_the_new_selection_and_revision() -> Result {
    let mut s = session();
    let token = s.tabs.active().token();
    s.insert(token, "abc")?;
    let caret = s.clip_target(token)?;
    s.press(token, shortcut(Button::A))?;
    let paste = |s: &mut Session, target| s.paste(target, "x", ffi::ClipMode::Selection);
    assert!(paste(&mut s, &caret).is_err());
    assert_eq!(s.selected(token)?, "abc");
    let range = s.clip_target(token)?;
    s.insert(token, "xyz")?;
    s.press(token, shortcut(Button::A))?;
    assert!(paste(&mut s, &range).is_err());
    assert_eq!(s.selected(token)?, "xyz");
    s.press(token, shortcut(Button::Z))?;
    assert_eq!(s.selected(token)?, "abc");
    Ok(())
}

#[test]
fn primary_can_target_an_inactive_group_only_while_unchanged() -> Result {
    let mut s = session();
    let first = s.tabs.active().token();
    s.insert(first, "abc")?;
    s.press(first, shortcut(Button::Backslash))?;
    let second = s.tabs.active().token();
    let old = s.clip_target(first)?;
    s.insert(second, "!")?;
    let start = || ffi::Point { row: 0, column: 0 };
    assert!(s.paste_primary(&old, start(), "x").is_err());
    assert_eq!(s.tabs.active().token(), second);
    let target = s.clip_target(first)?;
    assert!(s.paste(&target, "x", ffi::ClipMode::Line).is_err());
    s.paste_primary(&target, start(), "🦀")?;
    assert_eq!(s.tabs.active().token(), first);
    assert_eq!(s.visible(second, 0, 1), ["🦀abc!"]);
    Ok(())
}

#[test]
fn indentation_is_shared_between_views_and_local_to_the_document() -> Result {
    let mut s = session();
    let original = s.tabs.active().token();
    s.insert(original, "a\tb")?;
    s.command("workbench.action.splitEditor")?;
    let second = s.tabs.active().token();
    assert_ne!(original, second);
    assert!(s.set_indentation(original, true, 2).is_err());
    assert!(s.set_indentation(second, true, 0).is_err());
    let before = s.tabs.current().revision();
    s.set_indentation(second, false, 8)?;
    for pane in s.panes(false)? {
        assert_eq!(pane.tab_size, 8);
        assert!(!pane.insert_spaces);
        assert_eq!(pane.status_column, 9);
        assert_eq!(pane.state.revision, before);
    }
    s.command("workbench.action.files.newUntitledFile")?;
    let panes = s.panes(false)?;
    assert_eq!(panes[0].tab_size, 8);
    assert_eq!(panes[1].tab_size, 4);
    assert!(panes[1].insert_spaces);
    assert!(s.set_indentation(second, false, 4).is_err());
    Ok(())
}

#[test]
fn forgetting_paths_never_closes_views_or_discards_edits() -> Result {
    let dir = tempfile::tempdir()?;
    let mut s = session();
    s.open_project(dir.path().to_str().unwrap())?;
    for name in ["one", "two", "three"] {
        let path = dir.path().join(name);
        fs::write(&path, name)?;
        s.open_file(path.to_str().unwrap())?;
    }
    let view = s.tabs.active();
    s.insert(view.token(), "🦀")?;
    let selection = s.tabs.current().selection();
    let order = s.tabs.group().recent().to_vec();
    s.command("workbench.action.quickOpen")?;
    let first = s.filter("")?;
    assert_eq!(first.rows.len(), 3);
    s.forget_recent(first.generation, 1)?;
    assert!(s.choose(first.generation, 1).is_err());
    let two = s.filter("")?;
    assert_eq!(two.rows.len(), 2);
    assert_eq!(two.rows[0], first.rows[0]);
    assert_eq!(two.rows[1], first.rows[2]);
    assert!(s.forget_recent(first.generation, 0).is_err());
    let typed = s.filter("three")?;
    assert_eq!(typed.rows.len(), 1);
    assert!(s.forget_recent(typed.generation, 0).is_err());
    let palette = s.filter(">save")?;
    assert!(s.forget_recent(palette.generation, 0).is_err());
    for count in [2, 1] {
        let rows = s.filter("")?;
        assert_eq!(rows.rows.len(), count);
        s.forget_recent(rows.generation, 0)?;
    }
    let empty = s.filter("")?;
    assert!(!empty.pending && empty.rows.is_empty());
    s.cancel_input();
    assert_eq!(s.tabs.group().recent(), order);
    assert_eq!(s.tabs.active(), view);
    assert_eq!(s.tabs.current().selection(), selection);
    assert!(s.tabs.current().dirty());
    assert_eq!(s.tabs.current().document().text(), "🦀three");
    assert_eq!(fs::read_to_string(dir.path().join("three"))?, "three");
    s.command("workbench.action.quickOpen")?;
    let typed = s.filter("two")?;
    s.choose(typed.generation, 0)?;
    assert_eq!(s.tabs.documents().len(), 3);
    assert_eq!(s.tabs.recent_files().len(), 1);
    assert_eq!(s.tabs.current().document().text(), "two");
    Ok(())
}

#[test]
fn quick_history_reopens_closed_files_ahead_of_large_projects() -> Result {
    let dir = tempfile::tempdir()?;
    let mut s = session();
    for i in 0..120 {
        fs::write(dir.path().join(format!("a-{i:03}.txt")), "")?;
    }
    for name in ["z-one", "z-two", "z-three"] {
        fs::write(dir.path().join(name), name)?;
    }
    s.open_project(dir.path().to_str().unwrap())?;
    for name in ["z-one", "z-two", "z-three"] {
        s.open_file(dir.path().join(name).to_str().unwrap())?;
    }
    let closed = s.tabs.active();
    s.press(closed.token(), shortcut(Button::W))?;
    assert!(s.tabs.editor(closed.document()).is_none());
    s.command("workbench.action.quickOpen")?;
    let rows = s.filter("")?;
    assert!(!rows.pending);
    let names = rows
        .rows
        .iter()
        .map(|row| row.label.as_str())
        .collect::<Vec<_>>();
    assert_eq!(names, ["z-two", "z-three", "z-one"]);
    let filtered = s.filter("a-")?;
    let again = s.filter("")?;
    assert!(!again.pending);
    assert!(s.choose(filtered.generation, 0).is_err());
    assert_eq!(again.rows, rows.rows);
    s.choose(again.generation, 1)?;
    assert_ne!(s.tabs.active().document(), closed.document());
    assert_eq!(s.tabs.current().document().text(), "z-three");
    Ok(())
}

#[test]
fn quick_open_prefers_recent_until_a_more_specific_query() -> Result {
    let dir = tempfile::tempdir()?;
    let mut s = session();
    for name in ["scope.rs", "aa-scope.rs"] {
        let path = dir.path().join(name);
        fs::write(&path, name)?;
        s.open_file(path.to_str().unwrap())?;
    }
    s.command("workbench.action.quickOpen")?;
    let recent = s.filter("")?;
    assert!(recent.rows[0].label.ends_with("aa-scope.rs"));
    let filtered = s.filter("scope.rs")?;
    assert_eq!(filtered.rows.len(), 2);
    assert!(recent.rows[0].marks.is_empty());
    assert_eq!(filtered.rows[0].marks.len(), 1);
    assert_eq!(filtered.rows[0].marks[0].length, 8);
    assert!(s.choose(recent.generation, 0).is_err());
    s.choose(filtered.generation, 0)?;
    assert_eq!(s.tabs.current().document().text(), "scope.rs");
    Ok(())
}

#[test]
fn quick_side_rejects_stale_rows_and_never_dispatches_commands() -> Result {
    let dir = tempfile::tempdir()?;
    let file = dir.path().join("único🌍.txt");
    fs::write(&file, "archivo")?;
    let mut s = session();
    s.open_file(file.to_str().unwrap())?;
    let first = s.tabs.active();
    s.insert(first.token(), "x")?;
    s.command("workbench.action.quickOpen")?;
    let files = s.filter("único")?;
    let commands = s.filter(">Toggle Panel Visibility")?;
    assert!(!commands.bindings.is_empty());
    assert!(s.choose_beside(commands.generation, 0).is_err());
    let latest = s.filter("🌍")?;
    assert!(s.choose_beside(files.generation, 0).is_err());
    assert!(s.choose_beside(latest.generation, 1).is_err());
    assert_eq!(s.tabs.groups().len(), 1);
    assert_eq!(s.choose_beside(latest.generation, 0)?.task, Task::Refresh);
    assert!(s.choose_beside(latest.generation, 0).is_err());
    assert_eq!(s.tabs.groups().len(), 2);
    assert_eq!(s.tabs.groups()[0].current(), first);
    assert_eq!(s.tabs.active().document(), first.document());
    assert_eq!(s.tabs.current().document().text(), "xarchivo");
    assert_eq!(fs::read_to_string(file)?, "archivo");
    Ok(())
}

#[test]
fn quick_location_only_moves_the_chosen_view_at_a_grapheme_boundary() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("posición.txt");
    fs::write(&path, "antes\r\n🌍e\u{301}fin")?;
    let mut s = session();
    s.open_file(path.to_str().unwrap())?;
    let left = s.tabs.active();
    s.insert(left.token(), "X")?;
    let revision = s.tabs.current().revision();
    s.command("workbench.action.quickOpen")?;
    let first = s.filter("posición:2:3")?;
    let latest = s.filter("posición:2,4")?;
    assert_eq!(latest.rows.len(), 1);
    assert_eq!(latest.rows[0].marks[0].length, 8);
    assert!(s.choose_beside(first.generation, 0).is_err());
    s.choose_beside(latest.generation, 0)?;
    s.panes(true)?;
    assert!(s.finish_location()?);
    assert!(!s.finish_location()?);
    let panes = s.panes(false)?;
    assert_eq!((panes[0].head.row, panes[0].head.column), (0, 1));
    assert_eq!((panes[1].head.row, panes[1].head.column), (1, 2));
    assert!(panes[1].head == panes[1].anchor);
    assert_eq!(panes[1].state.revision, revision);
    assert!(panes[1].dirty && panes[0].dirty);
    s.command("workbench.action.quickOpen")?;
    let far = s.filter("posición:999")?;
    s.choose(far.generation, 0)?;
    assert!(s.finish_location()?);
    let end = s.panes(false)?[1].head;
    assert_eq!((end.row, end.column), (1, 7));
    assert_eq!(fs::read_to_string(path)?, "antes\r\n🌍e\u{301}fin");
    Ok(())
}

#[test]
fn quick_location_waits_for_index_and_never_overrides_later_input() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("large.txt");
    fs::write(&path, "🌍abc\n".repeat(50_000))?;
    for interaction in ["wait", "edit", "move", "switch", "cancel"] {
        let mut s = session();
        s.open_file(path.to_str().unwrap())?;
        let token = s.tabs.active().token();
        s.command("workbench.action.quickOpen")?;
        let matches = s.filter("large.txt:40000:4")?;
        s.choose(matches.generation, 0)?;
        let progress = s.progress(true);
        assert!(progress.indexed < progress.bytes);
        assert!(!s.finish_location()?);
        assert_eq!(s.progress(false).indexed, progress.indexed);
        match interaction {
            "edit" => s.insert(token, "edit")?,
            "move" => s.point(token, ffi::Point { row: 0, column: 2 }, false)?,
            "switch" => {
                s.command("workbench.action.files.newUntitledFile")?;
            }
            "cancel" => s.cancel_input(),
            _ => {}
        }
        let previous = s.tabs.current().selection();
        s.tabs.current().document().advance_index(usize::MAX);
        if interaction == "wait" {
            assert!(s.finish_location()?);
            let point = s.panes(false)?[0].head;
            assert_eq!((point.row, point.column), (39999, 3));
        } else {
            assert!(!s.finish_location()?);
            assert_eq!(s.tabs.current().selection(), previous);
        }
        assert!(!s.finish_location()?);
    }
    Ok(())
}

#[test]
fn rust_viewport_keeps_absolute_rows_and_local_utf16_spans() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("ventana.rs");
    fs::write(&path, "/* inicio\r\n\r🌍 */ fn main() {}\n")?;
    let mut model = session();
    model.open_file(path.to_str().ok_or("ruta inválida")?)?;
    model.progress(true);
    let view = model.tabs.active().token();
    assert_eq!(
        model.visible(view, 1, usize::MAX),
        ["", "🌍 */ fn main() {}", ""]
    );
    let colors = model.highlights(view, 2, 1);
    assert!(!colors.pending);
    assert!(colors.spans.iter().all(|span| span.row == 2));
    assert!(
        colors
            .spans
            .iter()
            .any(|span| span.start == 6 && span.length == 2)
    );
    Ok(())
}

#[test]
fn confirmation_paths_follow_the_pending_document_and_reject_old_questions() -> Result {
    let root = tempfile::tempdir()?;
    let mut model = session();
    let mut paths = Vec::new();
    for subdir in ["one", "東京"] {
        let directory = root.path().join(subdir);
        fs::create_dir(&directory)?;
        let path = directory.join("same & name.txt");
        fs::write(&path, "base\r\n")?;
        model.open_file(path.to_str().ok_or("ruta de prueba no UTF-8")?)?;
        model.insert(model.tabs.active().token(), subdir)?;
        paths.push(path.canonicalize()?);
    }
    let first = model.close_window()?;
    assert_eq!(
        model.confirmation_target(first.question)?,
        paths[0].to_string_lossy()
    );
    let second = model.answer(first.question, Choice::Discard, "")?;
    assert!(model.confirmation_target(first.question).is_err());
    assert!(model.answer(first.question, Choice::Save, "").is_err());
    assert_eq!(
        model.confirmation_target(second.question)?,
        paths[1].to_string_lossy()
    );
    model.answer(second.question, Choice::Cancel, "")?;
    assert!(model.confirmation_target(second.question).is_err());
    assert!(model.tabs.documents().all(|(_, editor)| editor.dirty()));
    for path in paths {
        assert_eq!(fs::read(path)?, b"base\r\n");
    }
    Ok(())
}

#[test]
fn quit_prompts_for_every_document_and_cancellation_preserves_both() -> Result {
    let mut model = session();
    let first = model.tabs.active().token();
    model.insert(first, "café\r\n")?;
    model.command("workbench.action.files.newUntitledFile")?;
    let second = model.tabs.active().token();
    model.insert(second, "東京")?;
    let quit = model.command("workbench.action.quit")?;
    assert_eq!(quit.task, Task::Confirm);
    assert_eq!(model.confirmation_target(quit.question)?, "Untitled-1");
    assert!(model.command("workbench.action.quit").is_err());
    let next = model.answer(quit.question, Choice::Discard, "")?;
    assert_eq!(next.task, Task::Confirm);
    assert_eq!(model.confirmation_target(next.question)?, "Untitled-2");
    assert_ne!(next.question, quit.question);
    model.answer(next.question, Choice::Cancel, "")?;
    assert_eq!(model.tabs.documents().len(), 2);
    for expected in ["café\r\n", "東京"] {
        assert!(
            model
                .tabs
                .documents()
                .any(|(_, editor)| editor.dirty() && editor.document().text() == expected)
        );
    }
    let retry = model.command("workbench.action.quit")?;
    assert_eq!(retry.task, Task::Confirm);
    let repeated = model.answer(retry.question, Choice::Discard, "")?;
    assert_eq!(repeated.task, Task::Confirm);
    assert_eq!(
        model.answer(repeated.question, Choice::Discard, "")?.task,
        Task::Exit
    );
    Ok(())
}

#[test]
fn explorer_command_and_shortcut_leave_editor_data_intact() -> Result {
    let mut s = session();
    let view = s.tabs.active().token();
    s.insert(view, "café 🌍")?;
    s.press(view, shortcut(Button::A))?;
    let explorer = || Input {
        shift: true,
        ..shortcut(Button::E)
    };
    assert_eq!(s.press(view, explorer())?.task, Task::Explorer);
    assert_eq!(s.explorer_key(explorer())?.task, Task::Refresh);
    assert_eq!(s.search_key(explorer())?.task, Task::Explorer);
    assert_eq!(s.extension_key(explorer())?.task, Task::Explorer);
    assert_eq!(s.panel_key(explorer())?.task, Task::Explorer);
    s.command("workbench.action.showCommands")?;
    let result = s.filter(">explorador")?;
    assert_eq!(result.bindings.len(), 1);
    assert_eq!(result.bindings[0].id, "workbench.view.explorer");
    assert_eq!(s.choose(result.generation, 0)?.task, Task::Explorer);
    assert_eq!(s.selected(view)?, "café 🌍");
    Ok(())
}

#[test]
fn palette_orders_titles_and_clears_only_after_confirmation() -> Result {
    let mut s = session();
    s.command("workbench.action.showCommands")?;
    let first = s.filter(">")?;
    assert!(
        first
            .bindings
            .iter()
            .all(|b| !b.recent && b.marks.is_empty())
    );
    assert!(
        first
            .bindings
            .windows(2)
            .all(|pair| pair[0].title < pair[1].title)
    );
    assert_eq!(first.bindings[0].id, "workbench.action.clearCommandHistory");
    assert!(s.filter(">tpsbbv")?.bindings.is_empty());
    let sidebar = s.filter(">TpsBV")?;
    assert_eq!(sidebar.bindings.len(), 1);
    let hit = &sidebar.bindings[0];
    assert_eq!(hit.title, "View: Toggle Primary Side Bar Visibility");
    assert!(hit.marks.iter().map(|m| (m.start, m.length)).eq([
        (6, 1),
        (13, 1),
        (21, 1),
        (26, 1),
        (30, 1)
    ]));
    assert_eq!(s.choose(sidebar.generation, 0)?.task, Task::Sidebar);
    s.command("workbench.action.showCommands")?;
    let clear = s.filter(">Borrar historial de comandos")?;
    assert_eq!(
        s.choose(clear.generation, 0)?.task,
        Task::ConfirmClearHistory
    );
    s.command("workbench.action.showCommands")?;
    let preserved = s.filter(">")?;
    assert_eq!(preserved.bindings[0].id, hit.id);
    assert!(preserved.bindings[0].recent);
    assert!(preserved.bindings.iter().skip(1).all(|b| !b.recent));
    s.cancel_input();
    assert_eq!(
        s.command("workbench.action.clearCommandHistory")?.task,
        Task::ConfirmClearHistory
    );
    s.clear_command_history();
    s.command("workbench.action.showCommands")?;
    let restored = s.filter(">")?;
    assert!(restored.bindings.iter().all(|b| !b.recent));
    assert!(
        restored
            .bindings
            .iter()
            .map(|b| &b.id)
            .eq(first.bindings.iter().map(|b| &b.id))
    );
    Ok(())
}

#[test]
fn palette_converts_the_active_document_across_groups_in_one_step() -> Result {
    let mut s = session();
    let view = s.tabs.active().token();
    s.insert(view, "  alpha\r\n    beta")?;
    s.set_indentation(view, true, 2)?;
    s.command("workbench.action.splitEditor")?;
    s.command("workbench.action.showCommands")?;
    let menu = s.filter(">convertir sangría en tabuladores")?;
    assert_eq!(menu.bindings.len(), 1);
    assert_eq!(menu.bindings[0].id, "editor.action.indentationToTabs");
    assert!(menu.bindings[0].keys.is_empty());
    assert_eq!(s.choose(menu.generation, 0)?.task, Task::Reveal);
    for pane in s.panes(false)? {
        assert!(!pane.insert_spaces);
        assert_eq!(pane.tab_size, 2);
        assert_eq!(s.visible(pane.token, 0, 2), ["\talpha", "\t\tbeta"]);
    }
    s.command("undo")?;
    assert_eq!(s.visible(view, 0, 2), ["  alpha", "    beta"]);
    s.command("redo")?;
    s.command("editor.action.indentationToSpaces")?;
    assert_eq!(s.visible(view, 0, 2), ["  alpha", "    beta"]);
    Ok(())
}

#[test]
fn labels_follow_duplicates_only_inside_their_group() -> Result {
    let dir = tempfile::tempdir()?;
    let mut s = session();
    s.open_project(dir.path().to_str().ok_or("proyecto")?)?;
    let group = s.tabs.group().id().token();
    for subdir in ["one", "two", "three/one", ""] {
        let folder = dir.path().join(subdir);
        fs::create_dir_all(&folder)?;
        let path = folder.join("readme.txt");
        fs::write(&path, subdir)?;
        s.open_file(path.to_str().ok_or("ruta")?)?;
    }
    let all = s.group_tabs(group)?;
    assert!(all.iter().all(|t| t.name == "readme.txt"));
    let details = all
        .iter()
        .map(|t| t.detail.replace('\\', "/"))
        .collect::<Vec<_>>();
    assert_eq!(details, ["one", "two", "three/…", "."]);
    let split = s.tabs.split();
    let right = s.tabs.group().id().token();
    assert!(s.group_tabs(right)?[0].detail.is_empty());
    assert_eq!(s.group_tabs(group)?[0].detail, "one");
    s.tab(split.token(), ffi::TabAction::Close)?;
    for tab in all.iter().skip(1) {
        s.tab(tab.token, ffi::TabAction::Close)?;
    }
    let remaining = s.group_tabs(group)?;
    assert_eq!(remaining.len(), 1);
    assert_eq!(remaining[0].token, all[0].token);
    assert!(remaining[0].detail.is_empty());
    Ok(())
}

#[test]
fn secondary_side_bar_preserves_selection_and_handles_normalized_text() -> Result {
    let mut s = session();
    let token = s.tabs.active().token();
    s.insert(token, "café🦀")?;
    s.press(token, shortcut(Button::A))?;
    let saved = s.tabs.current().revision();
    let chord = || Input {
        alt: true,
        ..shortcut(Button::B)
    };
    assert_eq!(s.press(token, chord())?.task, Task::Secondary);
    assert_eq!(s.explorer_key(chord())?.task, Task::Secondary);
    assert_eq!(s.extension_key(chord())?.task, Task::Secondary);
    assert_eq!(s.search_key(chord())?.task, Task::Secondary);
    assert_eq!(s.panel_key(chord())?.task, Task::Secondary);
    s.command("workbench.action.showCommands")?;
    let menu = s.filter(">barra lateral secundaria")?;
    assert_eq!(menu.bindings.len(), 1);
    assert_eq!(menu.bindings[0].id, "workbench.action.toggleAuxiliaryBar");
    assert_eq!(s.choose(menu.generation, 0)?.task, Task::Secondary);
    assert_eq!(s.selected(token)?, "café🦀");
    assert_eq!(s.tabs.current().revision(), saved);
    assert_eq!(s.press(token, key(Button::B, "β"))?.task, Task::Reveal);
    assert_eq!(s.tabs.current().document().text(), "β");
    Ok(())
}

#[test]
fn palette_line_insertion_dispatches_once_and_restores_the_original_selection() -> Result {
    for (name, id, above) in [
        (
            "Insertar línea encima",
            "editor.action.insertLineBefore",
            true,
        ),
        ("Insert Line Below", "editor.action.insertLineAfter", false),
    ] {
        let mut s = session();
        let view = s.tabs.active().token();
        s.insert(view, "    café 🌍")?;
        s.press(view, shortcut(Button::A))?;
        s.command("workbench.action.showCommands")?;
        let old = s.filter(">insert line")?;
        assert_eq!(old.bindings.len(), 2);
        let menu = s.filter(&format!(">{name}"))?;
        assert_eq!(menu.bindings[0].id, id);
        assert!(s.choose(old.generation, 0).is_err());
        assert_eq!(s.selected(view)?, "    café 🌍");
        assert_eq!(s.choose(menu.generation, 0)?.task, Task::Reveal);
        assert!(s.choose(menu.generation, 0).is_err());
        let inserted = if above {
            ["", "    café 🌍"]
        } else {
            ["    café 🌍", "    "]
        };
        assert_eq!(s.visible(view, 0, 2), inserted);
        let head = &s.panes(false)?[0].head;
        assert_eq!((head.row, head.column), if above { (0, 0) } else { (1, 4) });
        s.command("undo")?;
        assert_eq!(s.selected(view)?, "    café 🌍");
        s.command(id)?;
        assert_eq!(s.visible(view, 0, 2), inserted);
        s.command("undo")?;
        s.press(
            view,
            Input {
                shift: above,
                ..shortcut(Button::Enter)
            },
        )?;
        assert_eq!(s.visible(view, 0, 2), inserted);
    }
    Ok(())
}

#[test]
fn mac_bracket_shortcuts_switch_views_without_inserting_text() -> Result {
    let mut s = session();
    s.resolver = vrs_commands::Resolver::new(Platform::MacOS);
    let first = s.tabs.active();
    s.insert(first.token(), "🌎")?;
    s.tabs.execute(vrs_editor::Command::SelectAll)?;
    let second = s.tabs.new_document();
    s.insert(second.token(), "dos")?;
    let right = s.tabs.split();
    for (button, text, expected) in [
        (Button::BracketRight, "}", first),
        (Button::BracketRight, "]", second),
        (Button::BracketLeft, "[", first),
        (Button::BracketLeft, "{", right),
    ] {
        let input = Input {
            meta: true,
            shift: true,
            ..key(button, text)
        };
        assert_eq!(s.press(s.tabs.active().token(), input)?.task, Task::Refresh);
        assert_eq!(s.tabs.active(), expected);
        if expected == first {
            assert_eq!(s.tabs.current().selected()?, "🌎");
        } else {
            assert_eq!(s.tabs.current().document().text(), "dos");
        }
    }
    for (button, text) in [(Button::BracketLeft, "{"), (Button::BracketRight, "}")] {
        s.press(
            right.token(),
            Input {
                shift: true,
                ..key(button, text)
            },
        )?;
    }
    assert_eq!(s.tabs.current().document().text(), "dos{}");
    Ok(())
}

#[test]
fn pointer_spans_validate_both_endpoints_before_changing_view() -> Result {
    use ffi::PointerSpan;
    let mut s = session();
    let first = s.tabs.active().token();
    s.insert(first, "👩🏽‍💻 café\r\nfin")?;
    s.press(first, shortcut(Button::Backslash))?;
    let second = s.tabs.active().token();
    let point = |row, column| ffi::Point { row, column };
    let cafe = point(0, 9);
    let last = point(1, 1);
    for invalid in [point(0, 1), point(0, 4), point(1, 4), point(2, 0)] {
        assert!(
            s.select_span(first, cafe, invalid, PointerSpan::Words)
                .is_err()
        );
        assert_eq!(s.tabs.active().token(), second);
    }
    assert!(
        s.select_span(first, point(0, 1), last, PointerSpan::ToLine)
            .is_err()
    );
    assert!(
        s.select_span(first, cafe, point(2, 0), PointerSpan::ToLine)
            .is_err()
    );
    assert_eq!(s.tabs.active().token(), second);
    s.select_span(first, cafe, last, PointerSpan::ToLine)?;
    assert_eq!(s.selected(first)?, "afé\r\nfin");
    s.select_span(first, cafe, cafe, PointerSpan::Words)?;
    assert_eq!(s.selected(first)?, "café");
    assert_eq!(s.selected(second)?, "");
    s.select_span(first, last, cafe, PointerSpan::Words)?;
    assert_eq!(s.selected(first)?, "café\r\nfin");
    assert_eq!(s.panes(false)?[0].head.column, 8);
    s.select_span(first, point(0, 0), cafe, PointerSpan::Lines)?;
    assert_eq!(s.selected(first)?, "👩🏽‍💻 café\r\n");
    assert!(
        s.select_span(usize::MAX, last, last, PointerSpan::Words)
            .is_err()
    );
    assert_eq!(s.selected(first)?, "👩🏽‍💻 café\r\n");
    Ok(())
}

#[test]
fn indentation_picker_checks_view_generation_and_mode() -> Result {
    let mut s = session();
    let token = s.tabs.active().token();
    s.insert(token, "x\r\n  texto\r\n    fin  ")?;
    let revision = s.tabs.current().revision();
    assert_eq!(s.indentation_picker(token)?.task, Task::Indentation);
    let actions = s.filter("")?;
    assert_eq!(actions.indentation.len(), 7);
    let tabs = s.filter("using tabs")?;
    assert!(s.choose(actions.generation, 0).is_err());
    assert_eq!(s.choose(tabs.generation, 0)?.task, Task::TabWidth);
    let widths = s.filter("")?;
    assert_eq!(widths.indentation.len(), 8);
    assert!(widths.indentation[3].selected);
    assert!(s.choose_beside(widths.generation, 2).is_err());
    s.choose(widths.generation, 2)?;
    assert_eq!(s.tabs.current().indentation().size.width(), 3);
    assert!(!s.tabs.current().indentation().spaces);
    s.indentation_picker(token)?;
    let display = s.filter("display")?;
    s.choose(display.generation, 0)?;
    let six = s.filter("6")?;
    s.choose(six.generation, 0)?;
    assert_eq!(s.tabs.current().indentation().size.width(), 6);
    assert!(!s.tabs.current().indentation().spaces);
    s.indentation_picker(token)?;
    let detect = s.filter("detect")?;
    s.choose(detect.generation, 0)?;
    assert_eq!(s.tabs.current().indentation().size.width(), 2);
    assert!(s.tabs.current().indentation().spaces);
    assert_eq!(s.tabs.current().revision(), revision);
    s.indentation_picker(token)?;
    let trim = s.filter("trim")?;
    s.choose(trim.generation, 0)?;
    assert!(s.tabs.current().document().text().ends_with("fin"));
    s.command("undo")?;
    assert!(s.tabs.current().document().text().ends_with("fin  "));
    s.indentation_picker(token)?;
    let actions = s.filter("")?;
    s.cancel_input();
    assert!(s.choose(actions.generation, 0).is_err());
    s.command("workbench.action.splitEditor")?;
    assert!(s.indentation_picker(token).is_err());
    Ok(())
}

#[test]
fn new_panes_start_once_and_ticks_advance_each_document_once() -> Result {
    let dir = tempfile::tempdir()?;
    let mut model = session();
    let text = "東京 e\u{301} 🌍\r\n".repeat(30000);
    let first = dir.path().join("first.txt");
    let second = dir.path().join("second.txt");
    fs::write(&first, &text)?;
    fs::write(&second, &text)?;
    model.open_file(first.to_str().ok_or("ruta inválida")?)?;
    let start = model.panes(false)?[0].state.indexed;
    assert!(start > 0 && start < text.len());
    model.command("workbench.action.splitEditor")?;
    let split = model.panes(false)?;
    assert_eq!(split.len(), 2);
    assert!(split.iter().all(|p| p.state.indexed == start));
    let tick = model.panes(true)?;
    let next = tick[0].state.indexed;
    assert!(next > start && next < text.len());
    assert_eq!(tick[1].state.indexed, next);
    assert_eq!(model.progress(false).indexed, next);

    model.open_file(second.to_str().ok_or("ruta inválida")?)?;
    let panes = model.panes(false)?;
    assert_eq!(panes[0].state.indexed, next);
    assert_eq!(panes[1].state.indexed, start);
    let tick = model.panes(true)?;
    assert!(tick[0].state.indexed > next);
    assert_eq!(tick[1].state.indexed, next);
    Ok(())
}
