use super::*;
use egui::{Event, ImeEvent, Key, Modifiers};
use egui_file_dialog::DialogState;
use vrs_app::{Intent, Reply};
type Result = std::result::Result<(), Box<dyn std::error::Error>>;

fn answer(app: &mut App, ctx: &Context, reply: Reply) {
    let prompt = app.documents.prompt().unwrap();
    app.answer(ctx, prompt, reply);
}

fn movement(target: Target, extend: bool) -> Command {
    Command::Move { target, extend }
}

#[test]
fn ime_preedit_cancel_and_commit() {
    let ctx = Context::default();
    let mut app = App::default();
    app.event(&ctx, Event::Ime(ImeEvent::Preedit("に".into())));
    assert!(!app.tabs.current().dirty());
    app.event(&ctx, Event::Ime(ImeEvent::Disabled));
    assert!(app.preedit.is_empty());
    app.event(&ctx, Event::Ime(ImeEvent::Preedit("ほん".into())));
    app.event(&ctx, Event::Ime(ImeEvent::Commit("本".into())));
    assert_eq!(app.tabs.current().document().text(), "本");
    app.execute(Command::Undo);
    assert!(!app.tabs.current().dirty());
}

#[test]
fn failed_save_cancels_close_and_preserves_edits() -> Result {
    let ctx = Context::default();
    let mut app = App::default();
    app.event(&ctx, Event::Paste("a😀".into()));
    app.key(&ctx, Key::W, Modifiers::COMMAND | Modifiers::SHIFT);
    assert!(app.blocked() && !app.documents.closing());
    let dir = tempfile::tempdir()?;
    answer(&mut app, &ctx, Reply::Save);
    answer(&mut app, &ctx, Reply::Path(dir.path().to_owned()));
    assert!(app.tabs.current().dirty() && !app.documents.closing() && !app.blocked());
    assert_eq!(app.tabs.current().document().text(), "a😀");
    assert!(app.message.contains("Error"));
    app.request(&ctx, Intent::CloseWindow);
    answer(&mut app, &ctx, Reply::Save);
    answer(&mut app, &ctx, Reply::Path(dir.path().join("new")));
    assert!(app.documents.closing() && !app.tabs.current().dirty());
    Ok(())
}

#[test]
fn reopening_a_tab_preserves_document_and_selection() -> Result {
    let dir = tempfile::tempdir()?;
    let a = dir.path().join("a.rs");
    let b = dir.path().join("b.rs");
    std::fs::write(&a, "a")?;
    std::fs::write(&b, "b")?;
    let ctx = Context::default();
    let mut app = App::default();
    assert!(app.open(dir.path().to_owned()));
    assert!(app.open(a.to_owned()));
    app.execute(Command::Insert("🙂".into()));
    assert!(app.open(b.to_owned()));
    app.dispatch(&ctx, Action::SaveAs);
    answer(&mut app, &ctx, Reply::Path(a.to_owned()));
    assert_eq!(std::fs::read_to_string(&a)?, "a");
    assert!(app.message.contains("otra pestaña"));
    assert!(app.open(a));
    assert_eq!(app.tabs.documents().len(), 2);
    assert_eq!(app.tabs.current().document().text(), "🙂a");
    assert_eq!(app.tabs.current().cursor()?, (0, 1));
    app.dispatch(&ctx, Action::Close);
    assert!(app.blocked());
    answer(&mut app, &ctx, Reply::Cancel);
    app.execute(Command::Undo);
    app.dispatch(&ctx, Action::Close);
    assert_eq!(app.tabs.current().document().text(), "b");
    assert!(!app.documents.closing());
    Ok(())
}

#[test]
fn closing_window_checks_every_dirty_tab() {
    let mut app = App::default();
    let ctx = Context::default();
    app.execute(Command::Insert("A".into()));
    let first = app.tabs.active();
    app.tab(&ctx, TabAction::New);
    let second = app.tabs.active();
    app.execute(Command::Insert("B".into()));
    app.request(&ctx, Intent::CloseWindow);
    assert_eq!(app.tabs.active(), first);
    answer(&mut app, &ctx, Reply::Discard);
    assert_eq!(app.tabs.active(), second);
    assert!(app.blocked() && !app.documents.closing());
    answer(&mut app, &ctx, Reply::Cancel);
    assert_eq!(
        app.tabs
            .editor(first.document())
            .map(|e| e.document().text()),
        Some("A")
    );
    app.request(&ctx, Intent::CloseWindow);
    answer(&mut app, &ctx, Reply::Discard);
    answer(&mut app, &ctx, Reply::Discard);
    assert!(app.documents.closing());
}

fn key_press(key: Key) -> Event {
    Event::Key {
        key,
        physical_key: None,
        pressed: true,
        repeat: false,
        modifiers: Modifiers::NONE,
    }
}

#[test]
fn alt_does_not_replace_the_selection_or_swallow_following_input() {
    let mut app = App::default();
    let ctx = Context::default();
    app.execute(Command::Insert("café".into()));
    app.execute(Command::SelectAll);
    let mut raw = egui::RawInput {
        events: vec![
            Event::Key {
                key: Key::Num2,
                physical_key: None,
                pressed: true,
                repeat: false,
                modifiers: Modifiers::ALT,
            },
            Event::Text("2".into()),
            key_press(Key::Num2),
            Event::Text("@".into()),
        ],
        ..Default::default()
    };
    input::normalize(&mut raw);
    let _frame = ctx.run(raw, |ctx| app.input(ctx));
    let expected = if cfg!(target_os = "macos") { "2@" } else { "@" };
    assert_eq!(app.tabs.current().document().text(), expected);
}

#[test]
fn cut_does_not_suppress_an_independent_text_event() {
    let mut raw = egui::RawInput {
        events: vec![Event::Cut, Event::Text("東".into())],
        ..Default::default()
    };
    input::normalize(&mut raw);
    assert_eq!(raw.events, [Event::Cut, Event::Text("東".into())]);
}

#[test]
fn palette_filters_and_executes_by_keyboard() {
    let ctx = Context::default();
    let mut app = App::default();
    app.dispatch(&ctx, Action::Palette);
    for events in [
        vec![],
        vec![Event::Text("archivo".into())],
        vec![key_press(Key::ArrowDown)],
        vec![key_press(Key::Enter)],
    ] {
        let _output = ctx.run(
            egui::RawInput {
                events,
                ..Default::default()
            },
            |ctx| app.palette_ui(ctx),
        );
    }
    assert!(app.palette.is_none());
    assert_eq!(app.dialog.state(), DialogState::Open);
    assert!(app.tabs.current().document().text().is_empty());
}

#[test]
fn extension_shortcut_preserves_selection_and_clipboard() -> Result {
    let ctx = Context::default();
    let mut app = App::default();
    app.execute(Command::Insert("001 café".into()));
    app.execute(movement(Target::First, false));
    let modifiers = Modifiers::COMMAND | Modifiers::SHIFT;
    app.key(&ctx, Key::ArrowRight, Modifiers::CTRL | Modifiers::SHIFT);
    assert_eq!(app.tabs.current().selected()?, "001");
    let mut raw = egui::RawInput {
        modifiers,
        events: vec![Event::Cut],
        ..Default::default()
    };
    input::normalize(&mut raw);
    let output = ctx.run(raw, |ctx| app.input(ctx));
    assert!(output.platform_output.commands.is_empty());
    assert!(app.extensions.visible);
    assert_eq!(app.tabs.current().selected()?, "001");
    app.key(&ctx, Key::Num1, Modifiers::COMMAND);
    assert!(!app.extensions.visible);
    assert_eq!(app.tabs.current().selected()?, "001");
    let mut cut = egui::RawInput {
        modifiers: Modifiers::COMMAND,
        events: vec![Event::Cut],
        ..Default::default()
    };
    input::normalize(&mut cut);
    let frame = ctx.run(cut, |ctx| app.input(ctx));
    assert!(
        matches!(frame.platform_output.commands.as_slice(), [egui::OutputCommand::CopyText(text)] if text == "001")
    );
    assert_eq!(app.tabs.current().document().text(), " café");
    app.key(&ctx, Key::Z, Modifiers::COMMAND);
    assert_eq!(app.tabs.current().document().text(), "001 café");
    Ok(())
}

#[test]
fn quick_cancel_and_chord_do_not_edit_or_save() {
    let ctx = Context::default();
    let mut app = App::default();
    app.key(&ctx, Key::P, Modifiers::COMMAND);
    for events in [
        vec![],
        vec![Event::Text("c.txt".into())],
        vec![key_press(Key::Escape)],
    ] {
        let _frame = ctx.run(
            egui::RawInput {
                events,
                ..Default::default()
            },
            |ctx| {
                app.input(ctx);
                app.quick_ui(ctx);
            },
        );
    }
    assert!(!app.blocked());
    assert_eq!(app.tabs.current().document().text(), "");
    app.key(&ctx, Key::K, Modifiers::COMMAND);
    app.key(&ctx, Key::S, Modifiers::COMMAND);
    assert!(app.quick.is_some());
    assert_ne!(app.dialog.state(), DialogState::Open);
}

#[test]
fn split_keeps_positions_history_and_dirty_document() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("a.txt");
    let original = "e\u{301} 🌍\r\n".repeat(200);
    std::fs::write(&path, &original)?;
    let ctx = Context::default();
    let mut app = App::default();
    assert!(app.open(path.to_owned()));
    app.dispatch(&ctx, Action::Split);
    app.execute(movement(Target::Rows(149), false));
    app.dispatch(&ctx, Action::GroupOne);
    assert_eq!(app.tabs.current().cursor()?, (0, 0));
    app.execute(Command::Insert("🌍".into()));
    app.dispatch(&ctx, Action::GroupTwo);
    assert_eq!(app.tabs.current().cursor()?, (149, 0));
    assert_eq!(app.tabs.documents().len(), 1);
    app.execute(Command::Undo);
    assert_eq!(app.tabs.current().document().text(), original);
    app.dispatch(&ctx, Action::GroupOne);
    app.execute(Command::Insert("y".into()));
    app.dispatch(&ctx, Action::Close);
    assert!(!app.blocked());
    assert_eq!(app.tabs.groups().len(), 1);
    assert!(app.tabs.current().dirty());
    app.dispatch(&ctx, Action::Close);
    assert!(app.blocked());
    answer(&mut app, &ctx, Reply::Save);
    assert_eq!(std::fs::read_to_string(path)?, format!("y{original}"));
    Ok(())
}

#[test]
fn preview_and_recent_are_local_to_a_group() -> Result {
    let dir = tempfile::tempdir()?;
    let mut app = App::default();
    let ctx = Context::default();
    for name in ["a", "b", "c"] {
        let p = dir.path().join(name);
        std::fs::write(&p, name)?;
        assert!(app.open_mode(p, true));
        assert_eq!(app.tabs.documents().len(), 1);
    }
    let c = app.tabs.active();
    app.tab(&ctx, TabAction::Pin(c));
    assert!(app.open_mode(dir.path().join("a"), true));
    let a = app.tabs.active();
    app.execute(Command::Insert("x".into()));
    assert!(app.open_mode(dir.path().join("b"), true));
    assert_eq!(app.tabs.documents().len(), 3);
    let b = app.tabs.active();
    app.tabs.focus(c);
    app.tabs.focus(a);
    app.tabs.focus(b);
    app.cycle_tabs(&ctx, 1, true);
    assert_eq!(app.tabs.active(), b);
    app.cycle_tabs(&ctx, 0, false);
    assert_eq!(app.tabs.active(), a);
    assert_eq!(app.tabs.group().order(), &[c, a, b]);
    let split = app.tabs.split();
    assert_eq!(app.tabs.group().order(), &[split]);
    app.tabs.close_confirmed();
    assert_eq!(app.tabs.group().recent(), &[a, b, c]);
    assert_eq!(app.tabs.current().document().text(), "xa");
    Ok(())
}

#[test]
fn escape_in_same_frame_as_ctrl_tab_cancels() {
    let ctx = Context::default();
    let mut app = App::default();
    app.tabs.new_document();
    let second = app.tabs.new_document();
    let mut tab = key_press(Key::Tab);
    if let Event::Key { modifiers, .. } = &mut tab {
        *modifiers = Modifiers::CTRL;
    }
    let _frame = ctx.run(
        egui::RawInput {
            events: vec![tab, key_press(Key::Escape)],
            ..Default::default()
        },
        |ctx| app.input(ctx),
    );
    assert_eq!(app.tabs.active(), second);
    assert!(app.cycle.is_none());
}

#[test]
fn accesskit_exposes_editor_for_each_visible_group() -> Result {
    let ctx = Context::default();
    ctx.enable_accesskit();
    let mut app = App::default();
    app.tabs.split();
    let output = ctx.run(egui::RawInput::default(), |ctx| app.draw(ctx));
    let tree = output
        .platform_output
        .accesskit_update
        .ok_or("sin árbol accesible")?;
    let editors = tree
        .nodes
        .iter()
        .filter(|(_, node)| node.role() == egui::accesskit::Role::TextInput)
        .count();
    assert_eq!(editors, 2);
    Ok(())
}

#[test]
fn cancelled_chord_consumes_the_matching_text_or_clipboard_event() -> Result {
    let mut app = App::default();
    let ctx = Context::default();
    app.execute(Command::Insert("café".into()));
    app.execute(Command::SelectAll);
    for events in [
        vec![key_press(Key::A), Event::Text("a".into())],
        vec![Event::Cut],
        vec![Event::Paste("texto".into())],
        vec![key_press(Key::Escape)],
        vec![Event::WindowFocused(false)],
    ] {
        app.key(&ctx, Key::K, Modifiers::COMMAND);
        assert!(app.waiting(&ctx));
        let output = ctx.run(
            egui::RawInput {
                events,
                ..Default::default()
            },
            |ctx| app.input(ctx),
        );
        assert!(output.platform_output.commands.is_empty());
        assert!(!app.waiting(&ctx));
        assert_eq!(app.tabs.current().selected()?, "café");
    }
    Ok(())
}

#[test]
fn cut_normalization_recovers_modifiers_released_before_redraw() {
    let mut app = App::default();
    let ctx = Context::default();
    let mut raw = egui::RawInput {
        events: vec![
            Event::Cut,
            Event::Key {
                key: Key::X,
                physical_key: None,
                pressed: false,
                repeat: false,
                modifiers: Modifiers::COMMAND | Modifiers::SHIFT,
            },
        ],
        ..Default::default()
    };
    input::normalize(&mut raw);
    let frame = ctx.run(raw, |ctx| app.input(ctx));
    assert!(app.extensions.visible);
    assert!(frame.platform_output.commands.is_empty());
}

#[test]
fn composition_cancels_prefix_and_commits_once() {
    let mut app = App::default();
    let ctx = Context::default();
    app.key(&ctx, Key::K, Modifiers::COMMAND);
    let events = vec![
        Event::Ime(ImeEvent::Preedit("ほん".into())),
        key_press(Key::Enter),
        Event::Text("本".into()),
        Event::Ime(ImeEvent::Commit("本".into())),
    ];
    let _frame = ctx.run(
        egui::RawInput {
            events,
            ..Default::default()
        },
        |ctx| app.input(ctx),
    );
    assert_eq!(app.tabs.current().document().text(), "本");
    assert!(!app.waiting(&ctx));
    app.key(&ctx, Key::Z, Modifiers::COMMAND);
    assert!(!app.tabs.current().dirty());
}

#[test]
fn native_close_is_vetoed_until_confirmed_and_escape_restores_editing() {
    let ctx = Context::default();
    let mut app = App::default();
    app.execute(Command::Insert("a".into()));
    let mut close = egui::RawInput::default();
    close
        .viewports
        .entry(egui::ViewportId::ROOT)
        .or_default()
        .events
        .push(egui::ViewportEvent::Close);
    let output = ctx.run(close, |ctx| app.draw(ctx));
    assert!(
        output.viewport_output[&egui::ViewportId::ROOT]
            .commands
            .contains(&egui::ViewportCommand::CancelClose)
    );
    assert!(app.blocked());
    for events in [
        vec![],
        vec![key_press(Key::Escape)],
        vec![Event::Text("b".into())],
    ] {
        let _frame = ctx.run(
            egui::RawInput {
                events,
                ..Default::default()
            },
            |ctx| app.draw(ctx),
        );
    }
    assert!(!app.blocked() && !app.documents.closing());
    assert_eq!(app.tabs.current().document().text(), "ab");
}

#[test]
fn tab_and_shift_tab_preserve_a_block() -> Result {
    let ctx = Context::default();
    let mut app = App::default();
    app.execute(Command::Insert("a\n🌍".into()));
    app.execute(Command::SelectAll);
    app.key(&ctx, Key::Tab, Modifiers::NONE);
    assert_eq!(app.tabs.current().selected()?, "    a\n    🌍");
    app.key(&ctx, Key::Tab, Modifiers::SHIFT);
    assert_eq!(app.tabs.current().selected()?, "a\n🌍");
    Ok(())
}

#[test]
fn explicit_copy_of_line_is_independent_of_cut() {
    let ctx = Context::default();
    let mut app = App::default();
    app.execute(Command::Insert("🌏x\r\nfin".into()));
    let expected = format!("fin{}", app.tabs.current().eol());
    let copy = ctx.run(egui::RawInput::default(), |ctx| app.event(ctx, Event::Copy));
    assert!(
        matches!(copy.platform_output.commands.as_slice(), [egui::OutputCommand::CopyText(text)] if text == &expected)
    );
    let cut = ctx.run(egui::RawInput::default(), |ctx| app.event(ctx, Event::Cut));
    assert!(cut.platform_output.commands.is_empty());
    assert_eq!(app.tabs.current().document().text(), "🌏x\r\nfin");
}

#[test]
fn plain_text_line_hint_is_invalidated_on_a_different_paste() -> Result {
    let ctx = Context::default();
    let mut app = App::default();
    app.execute(Command::Insert("abc".into()));
    let line = app.tabs.current().copy_text()?;
    let _output = ctx.run(egui::RawInput::default(), |ctx| app.event(ctx, Event::Copy));
    app.event(&ctx, Event::Paste(line.clone()));
    assert_eq!(app.tabs.current().cursor()?, (1, 3));
    app.execute(Command::Undo);
    app.event(&ctx, Event::Paste("abc".into()));
    app.execute(Command::Undo);
    app.event(&ctx, Event::Paste(line));
    assert_eq!(app.tabs.current().cursor()?, (1, 0));
    Ok(())
}

#[test]
fn quit_shortcut_protects_recovery_editor() {
    let ctx = Context::default();
    let mut app = App::default();
    app.event(&ctx, Event::Paste("a😀".into()));
    app.key(&ctx, Key::Q, Modifiers::COMMAND);
    if cfg!(windows) {
        assert!(!app.blocked() && !app.documents.closing());
        app.dispatch(&ctx, Action::Quit);
    }
    assert!(app.blocked() && !app.documents.closing());
    answer(&mut app, &ctx, Reply::Cancel);
    assert!(app.tabs.current().dirty() && !app.documents.closing() && !app.blocked());
    assert_eq!(app.tabs.current().document().text(), "a😀");
}

#[test]
fn showing_the_explorer_preserves_unsaved_text_in_the_recovery_editor() {
    let ctx = Context::default();
    let mut app = App::default();
    app.execute(Command::Insert("edición 東京".into()));
    app.tree.visible = false;
    app.dispatch(&ctx, Action::SearchProject);
    assert!(app.search.visible);
    app.key(&ctx, Key::E, Modifiers::COMMAND | Modifiers::SHIFT);
    assert!(app.tree.visible && !app.search.visible);
    assert!(app.tabs.current().dirty());
    assert_eq!(app.tabs.current().document().text(), "edición 東京");
}

fn palette_batch(path: &std::path::Path, events: Vec<Event>) -> Result {
    let ctx = Context::default();
    let mut app = App::default();
    assert!(app.open(path.to_owned()));
    app.dispatch(&ctx, Action::Palette);
    for events in [
        vec![],
        vec![Event::Text(Action::InsertLineBelow.id().into())],
        events,
    ] {
        let _frame = ctx.run(
            egui::RawInput {
                events,
                ..Default::default()
            },
            |ctx| {
                app.input(ctx);
                app.palette_ui(ctx);
            },
        );
    }
    assert!(app.palette.is_none());
    Ok(())
}

fn save_key() -> Event {
    Event::Key {
        key: Key::S,
        physical_key: None,
        pressed: true,
        repeat: false,
        modifiers: Modifiers::COMMAND,
    }
}

#[test]
fn palette_saves_after_confirmation_in_the_same_frame() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("a.txt");
    std::fs::write(&path, "café 🌍\r\nfin")?;
    palette_batch(&path, vec![key_press(Key::Enter), save_key()])?;
    assert_eq!(std::fs::read_to_string(path)?, "café 🌍\r\n\r\nfin");
    Ok(())
}

#[test]
fn palette_does_not_forward_unrelated_saves() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("a.txt");
    std::fs::write(&path, "original")?;
    for (index, events) in [
        vec![save_key(), key_press(Key::Enter)],
        vec![key_press(Key::Escape), save_key()],
        vec![
            key_press(Key::Enter),
            Event::WindowFocused(false),
            save_key(),
        ],
        vec![key_press(Key::Enter), key_press(Key::Escape), save_key()],
        vec![key_press(Key::Enter), Event::Text("x".into()), save_key()],
    ]
    .into_iter()
    .enumerate()
    {
        palette_batch(&path, events)?;
        assert_eq!(std::fs::read_to_string(&path)?, "original", "caso {index}");
    }
    Ok(())
}

#[test]
fn mac_tab_alternates_accept_brackets_and_shifted_braces() {
    let ctx = Context::default();
    let mut app = App {
        resolver: Resolver::new(vrs_commands::Platform::MacOS),
        ..App::default()
    };
    let first = app.tabs.new_document();
    let middle = app.tabs.new_document();
    let last = app.tabs.new_document();
    let modifiers = Modifiers {
        mac_cmd: true,
        shift: true,
        ..Modifiers::default()
    };
    for (key, expected) in [
        (Key::CloseBracket, first),
        (Key::CloseCurlyBracket, middle),
        (Key::OpenBracket, first),
        (Key::OpenCurlyBracket, last),
    ] {
        app.key(&ctx, key, modifiers);
        assert_eq!(app.tabs.active(), expected);
        assert!(!app.tabs.current().dirty());
    }
}
