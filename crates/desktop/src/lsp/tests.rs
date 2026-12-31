use super::*;
use crate::Command;
use std::{
    fs, io, thread,
    time::{Duration, Instant},
};
use unicode_segmentation::UnicodeSegmentation;
use vrs_services::lsp::Diagnostic;
pub(super) fn wait(app: &mut App, ctx: &Context, ready: impl Fn(&App) -> bool) {
    let start = Instant::now();
    while !ready(app) {
        app.language(ctx);
        assert!(
            start.elapsed() < Duration::from_secs(40),
            "Tiempo agotado: {}",
            app.message
        );
        thread::sleep(Duration::from_millis(20));
    }
}

fn problem(app: &App) -> Option<&Diagnostic> {
    app.client
        .as_ref()?
        .diagnostics(&app.tabs)
        .iter()
        .find(|d| d.severity() == Severity::Error)
}

#[test]
#[ignore = "Requiere rust-analyzer y Cargo"]
fn real_server() -> io::Result<()> {
    let dir = tempfile::tempdir()?;
    let root = dir.path();
    fs::create_dir(root.join("src"))?;
    fs::write(
        root.join("Cargo.toml"),
        "[workspace]\n[package]\nname='prueba'\nversion='0.1.0'\nedition='2021'\n",
    )?;
    let path = root.join("src/lib.rs");
    fs::write(&path, "pub fn saludo() {}\n")?;
    let mut app = App::default();
    let ctx = Context::default();
    assert!(app.open(root.to_owned()));
    assert!(app.open(path.to_owned()));
    app.execute(Command::Insert(
        "fn prueba(){ let _ = \"🌍\"; let x = ; }\n".into(),
    ));
    app.toggle_server(&ctx);
    assert!(app.client.is_some(), "{}", app.message);
    wait(&mut app, &ctx, |a| problem(a).is_some());
    let d = problem(&app).unwrap();
    eprintln!("diagnóstico: {d:?}");
    let selection = d.selection(app.tabs.current()).unwrap();
    assert_eq!(
        selection.anchor.0,
        "fn prueba(){ let _ = \"🌍\"; let x = "
            .graphemes(true)
            .count()
    );
    let before = app.tabs.current().document().text().to_owned();
    app.client.as_mut().unwrap().terminate()?;
    wait(&mut app, &ctx, |a| a.client.is_none());
    assert_eq!(app.tabs.current().document().text(), before);
    assert!(app.tabs.current().dirty());
    app.toggle_server(&ctx);
    wait(&mut app, &ctx, |a| problem(a).is_some());
    assert_eq!(fs::read_to_string(path)?, "pub fn saludo() {}\n");
    app.execute(Command::Undo);
    app.language(&ctx);
    assert!(problem(&app).is_none());
    super::actions::exercise(&mut app, &ctx);
    Ok(())
}
