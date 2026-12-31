#![forbid(unsafe_code)]
//! Copia de 32 filas al formato del puente, sin CXX ni repintado.
use std::{hint::black_box, time::Instant};
use vrs_editor::{Document, Editor};

const BYTES: usize = 10 * 1024 * 1024;
const ROWS: usize = 32;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("line_bytes,round,positions,copies,us_per_window");
    for width in [128, 4096, 65536] {
        let word = "café e\u{301} 東京 🌍 ";
        let mut row = word.repeat((width - 2) / word.len());
        row.push_str(&".".repeat(width - 2 - row.len()));
        let editor = Editor::new(Document::new(format!("{row}\r\n").repeat(BYTES / width)));
        editor.document().advance_index(usize::MAX);
        let first = BYTES / width / 2;
        let copies = 65536 / width;
        for round in 0..=6 {
            for positions in [round % 2 == 0, round % 2 != 0] {
                let mut elapsed = std::time::Duration::ZERO;
                for _ in 0..copies {
                    let rows = first..first + ROWS;
                    let start = Instant::now();
                    let lines: Vec<String> = if positions {
                        editor
                            .visible_lines(rows)
                            .map(|(_, line)| line.text.to_owned())
                            .collect()
                    } else {
                        editor
                            .visible_text(rows)
                            .map(|(_, text)| text.to_owned())
                            .collect()
                    };
                    elapsed += start.elapsed();
                    if black_box(&lines).len() != ROWS || lines.iter().any(|line| line != &row) {
                        return Err("el contenido de la ventana cambió".into());
                    }
                }
                if round > 0 {
                    let us = elapsed.as_secs_f64() * 1e6 / copies as f64;
                    println!("{width},{round},{positions},{copies},{us:.3}");
                }
            }
        }
    }
    Ok(())
}
