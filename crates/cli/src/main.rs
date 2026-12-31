#![forbid(unsafe_code)]

use anyhow::{Context, Result, bail, ensure};
use std::{
    env,
    io::{self, BufRead, Write},
    path::PathBuf,
};
use vrs_core::{Document, Position, Selection};

fn position(value: Option<&str>) -> Result<Position> {
    Ok(Position(
        value
            .context("falta una posición")?
            .parse()
            .context("posición inválida")?,
    ))
}
fn main() -> Result<()> {
    let mut args = env::args_os().skip(1);
    let path = PathBuf::from(args.next().context("uso: vrs ARCHIVO")?);
    ensure!(args.next().is_none(), "uso: vrs ARCHIVO");
    let mut doc = Document::open(&path).with_context(|| format!("al abrir {}", path.display()))?;
    let mut out = io::stdout().lock();
    let mut save_failed = false;
    for line in io::stdin().lock().lines() {
        let line = line?;
        let (command, rest) = line.split_once(' ').unwrap_or((&line, ""));
        match command {
            "print" => {
                out.write_all(doc.text().as_bytes())?;
                out.flush()?;
            }
            "insert" => {
                let (at, text) = rest.split_once(' ').context("insert POS TEXTO")?;
                doc.insert(position(Some(at))?, text)?;
            }
            "delete" | "replace" => {
                let mut fields = rest.splitn(3, ' ');
                let selection = Selection {
                    anchor: position(fields.next())?,
                    head: position(fields.next())?,
                };
                if command == "delete" {
                    ensure!(fields.next().is_none(), "delete INICIO FIN");
                    doc.delete(selection)?;
                } else {
                    doc.replace(
                        selection,
                        fields.next().context("replace INICIO FIN TEXTO")?,
                    )?;
                }
            }
            "undo" => ensure!(doc.undo(), "nada que deshacer"),
            "redo" => ensure!(doc.redo(), "nada que rehacer"),
            "save" if rest.is_empty() => match doc.save(&path) {
                Ok(()) => save_failed = false,
                Err(error) => {
                    save_failed = true;
                    match error {
                        vrs_core::Error::ExternalChange => eprintln!(
                            "Error al guardar {}: el archivo cambió o se eliminó. Usa print para recuperar tu versión.",
                            path.display()
                        ),
                        vrs_core::Error::SaveBusy => eprintln!(
                            "Error al guardar {}: archivo ocupado. Reintenta save o usa print para recuperar tu versión.",
                            path.display()
                        ),
                        _ => eprintln!("Error al guardar {}: {error}", path.display()),
                    }
                }
            },
            _ => bail!("comando inválido: {line}"),
        }
    }
    ensure!(!save_failed, "falló el último guardado");
    ensure!(!doc.is_modified(), "fin de entrada con cambios sin guardar");
    Ok(())
}
