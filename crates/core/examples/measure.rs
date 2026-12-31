#![forbid(unsafe_code)]
use std::{env, error::Error, hint::black_box, time::Instant};
use unicode_segmentation::UnicodeSegmentation;
use vrs_core::{Document, Position, Selection};
type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn peak() -> Result<usize> {
    let status = std::fs::read_to_string("/proc/self/status")?;
    Ok(status
        .lines()
        .find_map(|s| s.strip_prefix("VmHWM:"))
        .and_then(|s| s.split_whitespace().next())
        .ok_or("sin VmHWM")?
        .parse()?)
}
fn history() -> Result<()> {
    let n = 128 * 1024;
    let mut doc = Document::new("é".repeat(n));
    let sel = Selection {
        anchor: Position(0),
        head: Position(n),
    };
    let texts = ["ñ".repeat(n), "ø".repeat(n)];
    if env::args().nth(2).as_deref() == Some("unlimited") {
        doc.set_history_limit(usize::MAX);
    }
    let start = Instant::now();
    for i in 0..80 {
        doc.replace(sel, &texts[i % 2])?;
    }
    let duration = start.elapsed();
    let memory = peak()?;
    let mut retained = 0;
    while doc.undo() {
        retained += 1;
    }
    for _ in 0..retained {
        assert!(doc.redo());
    }
    assert_eq!(doc.text(), texts[1]);
    println!("{},{memory},{retained}", duration.as_micros());
    Ok(())
}
fn main() -> Result<()> {
    let path = env::args_os().nth(1).ok_or("falta archivo")?;
    if path == "--history" {
        return history();
    }
    let mode = env::args().nth(2).unwrap_or_default();
    let start = Instant::now();
    let mut doc = Document::open(&path)?;
    let open = start.elapsed();
    let count = doc.text().graphemes(true).count();
    let start = Instant::now();
    if mode == "advance" {
        while doc.advance_index(8) < doc.text().len() {}
    }
    let prep = start.elapsed();
    let repeat = mode == "ascii";
    let n = if repeat { 100 } else { 40 };
    let mut times = Vec::new();
    for i in 0..n {
        let at = if repeat {
            count / 2
        } else if i < 20 {
            count / 2 + i
        } else {
            (i * 7 % 19 + 1) * count / 20
        };
        let start = Instant::now();
        doc.insert(Position(at), "ñ")?;
        times.push(start.elapsed());
        black_box(doc.text());
        if repeat {
            assert!(doc.undo());
        }
    }
    let first = times[0];
    times.sort_unstable();
    if !repeat {
        for _ in 0..n {
            assert!(doc.undo());
        }
    }
    let memory = peak()?;
    assert_eq!(doc.text(), std::fs::read_to_string(path)?);
    println!(
        "{},{},{},{},{memory},{}",
        open.as_micros(),
        first.as_micros(),
        times[n / 2 - 1].as_micros(),
        times[n * 95 / 100 - 1].as_micros(),
        prep.as_micros()
    );
    Ok(())
}
