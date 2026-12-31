#![forbid(unsafe_code)]

use std::fs;
use vrs_app::{Dialog, Documents, Effect, Error, Intent, Opened, Outcome, Prompt, Reply};
use vrs_editor::Command;
use vrs_workspace::{OpenMode, Workspace};

type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn question(outcome: Outcome, expected: Dialog) -> Prompt {
    let Effect::Prompt(prompt) = outcome.effect else {
        panic!("Falta diálogo {expected:?}, se recibió {outcome:?}")
    };
    assert_eq!(prompt.dialog(), expected);
    prompt
}

#[test]
fn cancelled_and_failed_save_as_leave_last_shared_view_editable() -> Result {
    let (mut flow, mut tabs) = (Documents::default(), Workspace::default());
    let first = tabs.active();
    tabs.execute(Command::Insert("🦀".into()))?;
    let last = tabs.split();
    assert_eq!(
        flow.dispatch(&mut tabs, Intent::CloseTab(first))?.effect,
        Effect::Switched
    );
    assert_eq!(tabs.active(), last);
    let tmp = tempfile::tempdir()?;
    for cancel in [true, false] {
        let close = question(
            flow.dispatch(&mut tabs, Intent::CloseTab(last))?,
            Dialog::Confirm,
        );
        let path = question(flow.answer(&mut tabs, close, Reply::Save)?, Dialog::SaveAs);
        if cancel {
            assert_eq!(
                flow.answer(&mut tabs, path, Reply::Cancel)?.effect,
                Effect::None
            );
        } else {
            assert!(matches!(
                flow.answer(&mut tabs, path, Reply::Path(tmp.path().to_owned())),
                Err(Error::Save(_))
            ));
        }
        assert!(flow.prompt().is_none() && !flow.closing());
        assert_eq!(tabs.active(), last);
        assert!(tabs.current().dirty() && tabs.current().path().is_none());
        assert_eq!(tabs.current().document().text(), "🦀");
    }
    tabs.execute(Command::Undo)?;
    assert!(!tabs.current().dirty());
    Ok(())
}

#[test]
fn cancelling_window_close_preserves_active_view_of_shared_document() -> Result {
    let (mut flow, mut tabs) = (Documents::default(), Workspace::default());
    let right = tabs.split();
    tabs.execute(Command::Insert("東京".into()))?;
    let confirm = question(
        flow.dispatch(&mut tabs, Intent::CloseWindow)?,
        Dialog::Confirm,
    );
    assert_eq!(confirm.view(), right);
    assert_eq!(
        flow.answer(&mut tabs, confirm, Reply::Cancel)?.effect,
        Effect::None
    );
    assert_eq!(tabs.active(), right);
    assert!(!flow.closing() && tabs.current().dirty());
    Ok(())
}

#[test]
fn window_rechecks_discarded_revisions_and_defers_removal_until_exit() -> Result {
    let (mut flow, mut tabs) = (Documents::default(), Workspace::default());
    let a = tabs.active();
    tabs.execute(Command::Insert("A".into()))?;
    tabs.split();
    assert_eq!(
        flow.dispatch(&mut tabs, Intent::New)?.effect,
        Effect::Switched
    );
    let b = tabs.active();
    tabs.execute(Command::Insert("B".into()))?;
    let first = question(
        flow.dispatch(&mut tabs, Intent::CloseWindow)?,
        Dialog::Confirm,
    );
    assert_eq!(first.view().document(), a.document());
    let second = question(
        flow.answer(&mut tabs, first, Reply::Discard)?,
        Dialog::Confirm,
    );
    assert_eq!(second.view(), b);
    assert!(tabs.focus(a));
    tabs.execute(Command::Insert("!".into()))?;
    assert!(tabs.focus(b));
    let again = question(
        flow.answer(&mut tabs, second, Reply::Discard)?,
        Dialog::Confirm,
    );
    assert_eq!(again.view().document(), a.document());
    assert_eq!(
        flow.answer(&mut tabs, again, Reply::Cancel)?.effect,
        Effect::None
    );
    assert_eq!(tabs.current().document().text(), "A!");
    assert_eq!(tabs.documents().filter(|(_, e)| e.dirty()).count(), 2);
    assert!(!flow.closing());

    let tmp = tempfile::tempdir()?;
    let file = tmp.path().join("edición.txt");
    let first = question(
        flow.dispatch(&mut tabs, Intent::CloseWindow)?,
        Dialog::Confirm,
    );
    let path = question(flow.answer(&mut tabs, first, Reply::Save)?, Dialog::SaveAs);
    let next = flow.answer(&mut tabs, path, Reply::Path(file.to_owned()))?;
    assert!(next.saved);
    assert_eq!(fs::read_to_string(file)?, "A!");
    let second = question(next, Dialog::Confirm);
    assert_eq!(second.view(), b);
    assert_eq!(
        flow.answer(&mut tabs, second, Reply::Discard)?.effect,
        Effect::Exit
    );
    assert!(flow.closing());
    assert!(matches!(
        flow.dispatch(&mut tabs, Intent::New),
        Err(Error::Busy)
    ));
    Ok(())
}

#[test]
fn stale_answers_cannot_close_a_new_dialog_or_discard_new_edits() -> Result {
    let (mut flow, mut tabs) = (Documents::default(), Workspace::default());
    tabs.execute(Command::Insert("A".into()))?;
    let old = question(
        flow.dispatch(&mut tabs, Intent::CloseWindow)?,
        Dialog::Confirm,
    );
    assert!(matches!(
        flow.dispatch(&mut tabs, Intent::Save),
        Err(Error::Busy)
    ));
    assert_eq!(
        flow.answer(&mut tabs, old, Reply::Cancel)?.effect,
        Effect::None
    );
    let current = question(
        flow.dispatch(&mut tabs, Intent::CloseWindow)?,
        Dialog::Confirm,
    );
    assert!(matches!(
        flow.answer(&mut tabs, old, Reply::Discard),
        Err(Error::Stale)
    ));
    assert_eq!(flow.prompt(), Some(current));
    tabs.execute(Command::Insert("B".into()))?;
    assert!(matches!(
        flow.answer(&mut tabs, current, Reply::Discard),
        Err(Error::Stale)
    ));
    assert!(flow.prompt().is_none() && !flow.closing());
    assert_eq!(tabs.current().document().text(), "AB");
    Ok(())
}

#[test]
fn paths_route_to_project_import_or_document_and_preserve_existing_edits() -> Result {
    let (mut flow, mut tabs) = (Documents::default(), Workspace::default());
    let tmp = tempfile::tempdir()?;
    let root = tmp.path().canonicalize()?;
    let file = root.join("例.rs");
    fs::write(&file, "a\r\n")?;
    let folder = question(flow.dispatch(&mut tabs, Intent::Folder)?, Dialog::Folder);
    let Effect::Opened(Opened::Folder(project)) = flow
        .answer(&mut tabs, folder, Reply::Path(root.to_owned()))?
        .effect
    else {
        panic!("Falta proyecto")
    };
    assert_eq!(project.root(), Some(root.as_path()));
    assert_eq!(project.rows()[0].1.path(), file);
    let import = question(flow.dispatch(&mut tabs, Intent::Import)?, Dialog::Extension);
    assert_eq!(
        flow.answer(&mut tabs, import, Reply::Path(root.to_owned()))?
            .effect,
        Effect::Import(root.to_owned())
    );
    let open = question(flow.dispatch(&mut tabs, Intent::Open)?, Dialog::File);
    let result = flow.answer(&mut tabs, open, Reply::Path(file.to_owned()))?;
    let view = tabs.active();
    assert_eq!(result.effect, Effect::Opened(Opened::File(view)));
    tabs.execute(Command::Insert("ñ".into()))?;
    assert!(matches!(
        flow.open(&mut tabs, root.join("missing"), OpenMode::Preview),
        Err(Error::Open { .. })
    ));
    assert_eq!(
        flow.open(&mut tabs, file.to_owned(), OpenMode::Preview)?,
        Opened::File(view)
    );
    assert_eq!(tabs.current().cursor()?, (0, 1));
    assert!(flow.dispatch(&mut tabs, Intent::Save)?.saved);
    assert_eq!(fs::read_to_string(file)?, "ña\r\n");
    Ok(())
}

#[test]
fn competing_windows_keep_both_edits_after_a_failed_save_on_exit() -> Result {
    let tmp = tempfile::tempdir()?;
    let original = tmp.path().join("東京.txt");
    let copy = tmp.path().join("copia.txt");
    fs::write(&original, "🦀\r\n")?;
    let (mut first, mut second) = (Workspace::default(), Workspace::default());
    first.open(&original, OpenMode::Permanent)?;
    let view = second.open(&original, OpenMode::Permanent)?;
    for (tabs, content) in [(&mut first, "🌍\r\n"), (&mut second, "📝\r\n")] {
        tabs.execute(Command::SelectAll)?;
        tabs.execute(Command::Insert(content.into()))?;
    }
    let mut flow = Documents::default();
    assert!(flow.dispatch(&mut first, Intent::Save)?.saved);
    let cursor = second.current().selection();
    let close = question(
        flow.dispatch(&mut second, Intent::CloseWindow)?,
        Dialog::Confirm,
    );
    let result = flow.answer(&mut second, close, Reply::Save);
    assert!(matches!(result, Err(Error::Save(_))), "{result:?}");
    assert!(flow.prompt().is_none() && !flow.closing());
    assert_eq!(view, second.active());
    assert_eq!(cursor, second.current().selection());
    assert!(second.current().dirty());
    assert_eq!(
        second.current().path(),
        Some(original.canonicalize()?.as_path())
    );
    assert_eq!(fs::read_to_string(&original)?, "🌍\r\n");
    second.execute(Command::Undo)?;
    assert_eq!(second.current().document().text(), "🦀\r\n");
    second.execute(Command::Redo)?;
    let prompt = question(flow.dispatch(&mut second, Intent::SaveAs)?, Dialog::SaveAs);
    assert!(
        flow.answer(&mut second, prompt, Reply::Path(copy.to_owned()))?
            .saved
    );
    assert_eq!(fs::read_to_string(copy)?, "📝\r\n");
    assert_eq!(fs::read_to_string(original)?, "🌍\r\n");
    assert_eq!(
        flow.dispatch(&mut second, Intent::CloseWindow)?.effect,
        Effect::Exit
    );
    Ok(())
}

#[test]
fn closing_an_unfocused_group_preserves_the_active_group_and_recent_files() -> Result {
    let (mut flow, mut tabs) = (Documents::default(), Workspace::default());
    let tmp = tempfile::tempdir()?;
    let mut views = vec![];
    for name in ["left", "middle", "right"] {
        if !views.is_empty() {
            tabs.split();
        }
        let path = tmp.path().join(name);
        fs::write(&path, name)?;
        flow.open(&mut tabs, path, OpenMode::Permanent)?;
        views.push(tabs.active());
    }
    let recent = |tabs: &Workspace| tabs.recent_files().map(|(id, _)| id).collect::<Vec<_>>();
    let order = recent(&tabs);
    for view in [views[1], views[0]] {
        assert_eq!(
            flow.dispatch(&mut tabs, Intent::CloseTab(view))?.effect,
            Effect::Switched
        );
        assert_eq!(tabs.active(), views[2]);
        assert_eq!(recent(&tabs), order);
        assert!(matches!(
            flow.dispatch(&mut tabs, Intent::CloseTab(view)),
            Err(Error::Stale)
        ));
    }
    assert_eq!(tabs.groups().len(), 2);
    assert_eq!(tabs.groups()[0].current().document(), views[0].document());
    Ok(())
}

#[test]
fn closing_a_background_dirty_document_confirms_the_right_view() -> Result {
    let (mut flow, mut tabs) = (Documents::default(), Workspace::default());
    let dirty = tabs.active();
    tabs.execute(Command::Insert("café".into()))?;
    tabs.new_document();
    let prompt = question(
        flow.dispatch(&mut tabs, Intent::CloseTab(dirty))?,
        Dialog::Confirm,
    );
    assert_eq!(tabs.active(), dirty);
    assert_eq!(
        flow.answer(&mut tabs, prompt, Reply::Cancel)?.effect,
        Effect::None
    );
    assert_eq!(tabs.current().document().text(), "café");
    assert_eq!(tabs.documents().len(), 2);
    Ok(())
}
