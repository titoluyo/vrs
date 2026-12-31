#![forbid(unsafe_code)]
use std::{
    fs,
    process::{Command, Stdio},
};
fn run(commands: &str, readonly: bool) -> std::io::Result<(std::process::Output, Vec<u8>)> {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("doc");
    fs::write(&path, "a😀\r\n")?;
    if readonly {
        let mut perms = fs::metadata(&path)?.permissions();
        perms.set_readonly(true);
        fs::set_permissions(&path, perms)?;
    }
    let script = dir.path().join("commands");
    fs::write(&script, commands)?;
    let output = Command::new(env!("CARGO_BIN_EXE_vrs"))
        .arg(&path)
        .stdin(Stdio::from(fs::File::open(script)?))
        .output()?;
    Ok((output, fs::read(path)?))
}
#[test]
fn scripted_session() -> std::io::Result<()> {
    let (result, bytes) = run(
        "delete 1 2\ninsert 1 hola mundo\nreplace 0 1 ¡\nundo\nredo\nsave\nprint\n",
        false,
    )?;
    assert!(result.status.success(), "{:?}", result.stderr);
    assert_eq!(result.stdout, "¡hola mundo\r\n".as_bytes());
    assert_eq!(bytes, result.stdout);
    Ok(())
}
#[test]
fn save_failure_reports_error_and_allows_recovery() -> std::io::Result<()> {
    let (result, bytes) = run("insert 1 b\nsave\nprint\n", true)?;
    assert!(!result.status.success());
    assert!(String::from_utf8_lossy(&result.stderr).contains("Error al guardar"));
    assert_eq!(result.stdout, "ab😀\r\n".as_bytes());
    assert_eq!(bytes, "a😀\r\n".as_bytes());
    Ok(())
}

#[test]
fn external_changes_do_not_overwrite_the_original_or_prevent_print() -> std::io::Result<()> {
    use std::io::{Read, Write};

    let dir = tempfile::tempdir()?;
    let path = dir.path().join("original.txt");
    fs::write(&path, "abc")?;
    let mut child = Command::new(env!("CARGO_BIN_EXE_vrs"))
        .arg(&path)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let mut input = child
        .stdin
        .take()
        .ok_or_else(|| std::io::Error::other("stdin"))?;
    input.write_all(b"insert 3 !\nprint\n")?;
    let mut edited = [0; 4];
    child
        .stdout
        .as_mut()
        .ok_or_else(|| std::io::Error::other("stdout"))?
        .read_exact(&mut edited)?;
    fs::write(&path, "xyz")?;
    input.write_all(b"save\nprint\n")?;
    drop(input);
    let result = child.wait_with_output()?;
    assert!(!result.status.success());
    assert!(String::from_utf8_lossy(&result.stderr).contains("print"));
    assert_eq!(&edited, b"abc!");
    assert_eq!(result.stdout, edited);
    assert_eq!(fs::read(path)?, b"xyz");
    Ok(())
}
