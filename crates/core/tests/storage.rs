#![forbid(unsafe_code)]

use std::fs;
use vrs_core::{Document, Error, Position};

type Result = std::result::Result<(), Box<dyn std::error::Error>>;

#[test]
fn compare_bytes_even_if_length_and_modification_time_match() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("稿.txt");
    let alias = dir.path().join("child").join("..").join("稿.txt");
    fs::create_dir(dir.path().join("child"))?;
    let original = "東".repeat(32 * 1024);
    fs::write(&path, &original)?;
    let stamp = fs::metadata(&path)?.modified()?;
    let mut doc = Document::open(&path)?;
    doc.set_history_limit(0);
    doc.insert(Position(0), "京")?;
    let mut external = original.as_bytes().to_owned();
    *external.last_mut().ok_or("vacío")? = 255;
    fs::write(&path, &external)?;
    fs::File::options()
        .write(true)
        .open(&path)?
        .set_modified(stamp)?;
    assert!(matches!(doc.save(alias), Err(Error::ExternalChange)));
    assert!(doc.is_modified());
    assert_eq!(fs::read(&path)?, external);
    assert_eq!(fs::read_dir(dir.path())?.count(), 2);

    // Restaurar los mismos bytes permite reintentar aunque cambie el sello de tiempo.
    fs::write(&path, &original)?;
    doc.save(&path)?;
    assert_eq!(fs::read_to_string(path)?, doc.text());
    Ok(())
}

#[test]
fn deletion_does_not_recreate_a_file_and_save_as_moves_the_baseline() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("original");
    let copy = dir.path().join("copia");
    let mut doc = Document::new("uno".into());
    doc.save(&path)?;
    doc.insert(Position(3), " dos")?;
    fs::remove_file(&path)?;
    assert!(matches!(doc.save(&path), Err(Error::ExternalChange)));
    assert!(!path.try_exists()? && doc.is_modified());
    doc.save(&copy)?;
    assert_eq!(doc.path(), Some(copy.canonicalize()?.as_path()));
    assert_eq!(fs::read_to_string(&copy)?, "uno dos");
    doc.insert(Position(7), " tres")?;
    doc.save(&copy)?;
    fs::write(&copy, "externo")?;
    doc.insert(Position(0), "!")?;
    assert!(matches!(doc.save(&copy), Err(Error::ExternalChange)));
    assert_eq!(fs::read_to_string(copy)?, "externo");
    assert!(doc.is_modified() && doc.undo() && !doc.is_modified());
    assert_eq!(doc.text(), "uno dos tres");
    Ok(())
}

#[test]
fn simultaneous_saves_accept_one_edit_and_recover_the_other() -> Result {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("同時.txt");
    fs::write(&path, "東京é🦀ab\r\n".repeat(65536))?;
    let mut a = Document::open(&path)?;
    let mut b = Document::open(&path)?;
    a.insert(Position(0), "甲")?;
    b.insert(Position(0), "乙")?;
    let gate = std::sync::Barrier::new(2);
    let (first, second) = std::thread::scope(|scope| {
        let child = scope.spawn(|| {
            gate.wait();
            a.save(&path)
        });
        gate.wait();
        let result = b.save(&path);
        (child.join(), result)
    });
    let first = first.map_err(|_| "falló el proceso de guardado")?;
    let (winner, mut pending, conflict) = if first.is_ok() {
        (a, b, second)
    } else {
        second?;
        (b, a, first)
    };
    assert!(matches!(
        conflict,
        Err(Error::ExternalChange | Error::SaveBusy)
    ));
    assert!(!winner.is_modified() && pending.is_modified());
    assert_ne!(winner.text(), pending.text());
    assert_eq!(fs::read_to_string(&path)?, winner.text());
    assert!(matches!(pending.save(&path), Err(Error::ExternalChange)));
    let copy = dir.path().join("recuperado.txt");
    pending.save(&copy)?;
    assert_eq!(fs::read_to_string(copy)?, pending.text());
    assert_eq!(fs::read_to_string(path)?, winner.text());
    assert_eq!(fs::read_dir(dir.path())?.count(), 2);
    Ok(())
}
