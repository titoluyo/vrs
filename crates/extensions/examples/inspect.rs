#![forbid(unsafe_code)]
use std::{env, path::Path};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = env::args_os()
        .nth(1)
        .ok_or("Indica una carpeta con package.json")?;
    let ext = vrs_extensions::import(Path::new(&path))?;
    println!(
        "{} · {} temas · {} fragmentos · {} comandos inactivos · código declarado: {}",
        ext.id,
        ext.themes.len(),
        ext.snippets.len(),
        ext.commands.len(),
        ext.executable
    );
    for theme in ext.themes {
        println!("{} {:?}", theme.name, theme.colors);
    }
    for s in ext.snippets {
        println!("{:?} {:?} {:?}", s.languages, s.prefixes, s.text);
    }
    for command in ext.commands {
        println!("Inactivo: {command:?}");
    }
    for warning in ext.warnings {
        println!("{warning:?}");
    }
    Ok(())
}
