#![forbid(unsafe_code)]
use serde_json::{Value, json};
use std::{fs, path::Path};
use tempfile::{TempDir, tempdir};
use vrs_extensions::{Error, import};

fn package(contributes: Value) -> TempDir {
    let d = tempdir().unwrap();
    let manifest = json!({"publisher":"test","name":"demo","contributes":contributes});
    fs::write(d.path().join("package.json"), manifest.to_string()).unwrap();
    d
}

#[test]
fn aurora() {
    let ext = import(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../examples/aurora")).unwrap();
    assert_eq!(ext.id, "vrs.aurora");
    assert_eq!(ext.themes[0].colors["editor.background"], [16, 21, 44]);
    assert_eq!(ext.themes[0].colors["keyword"], [255, 151, 194]);
    assert!(ext.warnings.is_empty());
    assert_eq!(ext.snippets.len(), 2);
    let test = ext
        .snippets
        .iter()
        .find(|s| s.name == "Prueba unitaria")
        .unwrap();
    assert_eq!(test.prefixes, ["prueba", "testfn"]);
    assert_eq!(test.text.get(test.selection.clone()), Some("nombre"));
    assert_eq!(test.languages, ["rust"]);
}

#[test]
fn snippets_and_unsupported_features() {
    let d = package(json!({"snippets":[{"path":"./código.code-snippets"}]}));
    let data = json!({
        "log":{"prefix":"log","body":["console.log($1);","$0"],"scope":"javascript, javascriptreact"},
        "global":{"prefix":"dinero","body":"🌍\\$5$0!"},
        "variable":{"prefix":"v","body":"$TM_SELECTED_TEXT"},
        "mirror":{"prefix":"m","body":"${1:id} $1"},
        "invalid":{"prefix":"i","body":"${1:nombre"},
        "transform":{"prefix":"t","body":"${1/a/b/}"}
    });
    fs::write(
        d.path().join("código.code-snippets"),
        format!("\u{feff}{data}"),
    )
    .unwrap();
    let ext = import(d.path()).unwrap();
    assert_eq!(ext.warnings.len(), 4);
    assert_eq!(ext.snippets.len(), 2);
    let log = ext.snippets.iter().find(|s| s.name == "log").unwrap();
    assert_eq!(log.languages, ["javascript", "javascriptreact"]);
    assert_eq!(log.text, "console.log();\n");
    assert_eq!(log.selection, 12..12);
    let global = ext.snippets.iter().find(|s| s.name == "global").unwrap();
    assert!(global.languages.is_empty());
    assert_eq!(global.text, "🌍$5!");
    assert_eq!(global.selection, 6..6);
}

#[test]
fn mixed_package_ignores_code_and_external_theme_references() {
    let d = tempdir().unwrap();
    let manifest = json!({"publisher":"demo","name":"mixed","main":"missing.js","browser":"missing.js",
        "scripts":{"install":"unavailable"},"contributes":{"commands":[{"command":"demo.run"}],
        "themes":[{"id":"Abyss","label":"%themeLabel%","path":"theme.json"}]}});
    fs::write(d.path().join("package.json"), manifest.to_string()).unwrap();
    let data = json!({"include":"../unused","colors":{"editor.background":"#abc"},
        "tokenColors":[{"scope":["comment","keyword"],"settings":{"foreground":"#123456"}}]});
    fs::write(d.path().join("theme.json"), data.to_string()).unwrap();
    let ext = import(d.path()).unwrap();
    assert!(ext.executable);
    assert_eq!(ext.commands, ["demo.run"]);
    assert_eq!(ext.themes[0].name, "Abyss");
    assert_eq!(ext.themes[0].colors["editor.background"], [170, 187, 204]);
    assert_eq!(ext.themes[0].colors["comment"], [18, 52, 86]);
    assert!(!ext.warnings.is_empty());
}

#[test]
fn paths_rejected_before_read() {
    for path in [
        "../outside",
        "/tmp/outside",
        "C:/outside",
        r"..\outside",
        r"\\host\share",
        "theme:stream",
        ".. /outside",
    ] {
        let d = package(json!({"snippets":[{"path":path}]}));
        assert!(matches!(import(d.path()), Err(Error::Path(_))), "{path}");
    }
}

#[cfg(unix)]
#[test]
fn symlinked_directory_rejected() {
    let other = tempdir().unwrap();
    fs::write(other.path().join("text.json"), "{}").unwrap();
    let d = package(json!({"snippets":[{"path":"link/text.json"}]}));
    std::os::unix::fs::symlink(other.path(), d.path().join("link")).unwrap();
    assert!(matches!(import(d.path()), Err(Error::Path(_))));
}

#[test]
fn malformed_and_oversized_resources_fail() {
    let d = package(json!({"themes":[{"path":"theme.json"}]}));
    let path = d.path().join("theme.json");
    fs::write(&path, "{ broken").unwrap();
    assert!(matches!(import(d.path()), Err(Error::Json { .. })));
    fs::write(&path, "{}").unwrap();
    assert!(matches!(import(d.path()), Err(Error::Field(_))));
    fs::write(path, vec![b' '; 2 * 1024 * 1024 + 1]).unwrap();
    assert!(matches!(import(d.path()), Err(Error::Limit)));
}

#[test]
fn contrast_palette_imports_explicit_rgb_and_reports_unsupported_overrides()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../parity/contrast");
    let ext = import(&fixture)?;
    assert!(ext.warnings.is_empty());
    assert_eq!(ext.themes[0].colors.len(), 10);

    let d = package(json!({"themes":[{"path":"theme.json"}]}));
    let data = json!({"colors":{
        "editor.selectionForeground":"#000",
        "editor.inactiveSelectionBackground":"#ffffff88",
        "editor.lineHighlightBorder":"#fff"
    }});
    fs::write(d.path().join("theme.json"), data.to_string())?;
    let ext = import(d.path())?;
    let colors = &ext.themes[0].colors;
    assert_eq!(colors["editor.selectionForeground"], [0, 0, 0]);
    assert_eq!(colors["editor.lineHighlightBorder"], [255, 255, 255]);
    assert!(!colors.contains_key("editor.inactiveSelectionBackground"));
    assert_eq!(ext.warnings.len(), 1);
    Ok(())
}
