#![forbid(unsafe_code)]
//! Tiempo del modelo tras seleccionar 10 MiB. No incluye apertura ni repintado.
use std::time::Instant;
use vrs_editor::{Command, Document, Editor};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("line_bytes,round,indent_ms,history_bytes,undo_ms");
    for width in [128, 1024 * 1024] {
        let original =
            ("🌍é".to_string() + &"x".repeat(width - 8) + "\r\n").repeat(10 * 1024 * 1024 / width);
        for n in 1..=3 {
            let mut e = Editor::new(Document::new(original.clone()));
            e.execute(Command::SelectAll)?;
            let start = Instant::now();
            e.execute(Command::Indent)?;
            let indent = start.elapsed().as_secs_f64() * 1000.0;
            let bytes = e.document().history_bytes();
            if !e.selected()?.lines().all(|line| line.starts_with("    🌍")) {
                return Err("falta sangría".into());
            }
            let start = Instant::now();
            e.execute(Command::Undo)?;
            let undo = start.elapsed().as_secs_f64() * 1000.0;
            if e.selected()? != original || e.document().text() != original {
                return Err("deshacer no restauró el bloque original".into());
            }
            println!("{width},{n},{indent:.3},{bytes},{undo:.3}");
        }
    }
    Ok(())
}
