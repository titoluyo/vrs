//! Un servidor y su auxiliar por sesión. El bloqueo prueba desde otro
//! proceso si el auxiliar sigue vivo, sin inspeccionar PID ni lanzar un shell.
use super::Transport;
use std::{
    env,
    fs::{self, File, TryLockError},
    io,
    path::Path,
    process::Command,
    thread,
    time::{Duration, Instant},
};

const DIRECTORY: &str = "VRS_TEST_LSP_DIRECTORY";

fn command(dir: &Path) -> io::Result<Command> {
    let mut cmd = Command::new(env::current_exe()?);
    cmd.args([
        "--exact",
        "lsp::transport::lifecycle::shutdown_only_releases_its_own_helpers",
    ])
    .env(DIRECTORY, dir);
    Ok(cmd)
}

fn server_tree(dir: &Path) -> io::Result<()> {
    if env::var_os("VRS_TEST_LSP_AUX").is_none() {
        let status = command(dir)?.env("VRS_TEST_LSP_AUX", "1").status()?;
        assert!(status.success());
    } else {
        let lock = File::create(dir.join("busy"))?;
        lock.lock()?;
        fs::write(dir.join("ready"), "")?;
        let deadline = Instant::now() + Duration::from_secs(30);
        while dir.try_exists()? && Instant::now() < deadline {
            thread::sleep(Duration::from_millis(20));
        }
    }
    Ok(())
}

fn busy(dir: &Path) -> io::Result<bool> {
    let file = File::options().write(true).open(dir.join("busy"))?;
    match file.try_lock() {
        Ok(()) => Ok(false),
        Err(TryLockError::WouldBlock) => Ok(true),
        Err(TryLockError::Error(err)) => Err(err),
    }
}

fn wait_until(condition: impl Fn() -> io::Result<bool>) -> io::Result<()> {
    let deadline = Instant::now() + Duration::from_secs(5);
    while !condition()? {
        if Instant::now() >= deadline {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "Estado del proceso auxiliar",
            ));
        }
        thread::sleep(Duration::from_millis(10));
    }
    Ok(())
}

fn start(dir: &Path) -> io::Result<Transport> {
    let transport = Transport::spawn(command(dir)?, || {})?;
    wait_until(|| dir.join("ready").try_exists())?;
    assert!(busy(dir)?);
    Ok(transport)
}

#[test]
fn shutdown_only_releases_its_own_helpers() -> io::Result<()> {
    if let Some(root) = env::var_os(DIRECTORY) {
        return server_tree(Path::new(&root));
    }
    let first = tempfile::tempdir()?;
    let other = tempfile::tempdir()?;
    let mut a = start(first.path())?;
    let b = start(other.path())?;
    a.terminate()?;
    a.terminate()?;
    wait_until(|| Ok(!busy(first.path())?))?;
    assert!(busy(other.path())?);
    drop(b);
    wait_until(|| Ok(!busy(other.path())?))
}
