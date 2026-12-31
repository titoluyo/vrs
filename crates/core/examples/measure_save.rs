#![forbid(unsafe_code)]
//! Una muestra por proceso, con el archivo recién escrito en el mismo disco.
use std::{env, error::Error, fs, time::Instant};
use vrs_core::{Document, Position};

fn main() -> Result<(), Box<dyn Error>> {
    let mib: usize = env::args().nth(1).ok_or("falta tamaño en MiB")?.parse()?;
    let tmp = tempfile::tempdir()?;
    let path = tmp.path().join("edición.txt");
    let line = "東京é🦀ab\r\n";
    fs::write(&path, line.repeat(mib * 1024 * 1024 / line.len()))?;
    let start = Instant::now();
    let mut doc = Document::open(&path)?;
    let open = start.elapsed();
    doc.insert(Position(0), "x")?;
    let start = Instant::now();
    doc.save(&path)?;
    let save = start.elapsed();
    assert_eq!(fs::read_to_string(path)?, doc.text());
    println!("{mib},{},{}", open.as_micros(), save.as_micros());
    Ok(())
}
