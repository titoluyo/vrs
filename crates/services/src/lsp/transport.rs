//! JSON-RPC sobre stdio. Los hilos de E/S nunca reciben acceso al editor.
use process_wrap::std::{ChildWrapper, CommandWrap};
use serde_json::Value;
use std::{
    io::{self, BufRead, BufReader, Read, Write},
    process::{Command, Stdio},
    sync::mpsc::{self, Receiver, SyncSender, TryRecvError},
    thread,
};

fn read(input: &mut impl BufRead) -> io::Result<Value> {
    let mut headers = input.by_ref().take(8192);
    let mut size = None;
    loop {
        let mut line = String::new();
        if headers.read_line(&mut line)? == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "rust-analyzer desconectado",
            ));
        }
        if line == "\r\n" {
            break;
        }
        if let Some((key, val)) = line.split_once(':')
            && key.eq_ignore_ascii_case("Content-Length")
        {
            size = val.trim().parse::<usize>().ok();
        }
    }
    let size = size
        .filter(|n| *n <= 32 * 1024 * 1024)
        .ok_or_else(|| io::Error::other("Longitud LSP inválida"))?;
    let mut bytes = vec![0; size];
    input.read_exact(&mut bytes)?;
    Ok(serde_json::from_slice(&bytes)?)
}
fn write(output: &mut impl Write, message: &Value) -> io::Result<()> {
    let body = serde_json::to_vec(message)?;
    write!(output, "Content-Length: {}\r\n\r\n", body.len())?;
    output.write_all(&body)?;
    output.flush()
}

pub(super) struct Transport {
    child: Option<Box<dyn ChildWrapper>>,
    tx: SyncSender<Value>,
    rx: Receiver<io::Result<Value>>,
}

impl Transport {
    pub fn start(wake: impl Fn() + Clone + Send + 'static) -> io::Result<Self> {
        let program =
            std::env::var_os("VRS_RUST_ANALYZER").unwrap_or_else(|| "rust-analyzer".into());
        Self::spawn(Command::new(program), wake)
    }

    fn spawn(mut command: Command, wake: impl Fn() + Clone + Send + 'static) -> io::Result<Self> {
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit());
        // El servidor puede iniciar Cargo o rustc antes de la primera respuesta.
        // Cada sesión debe incluir a sus auxiliares desde el arranque.
        let mut server = CommandWrap::from(command);
        #[cfg(unix)]
        server.wrap(process_wrap::std::ProcessGroup::leader());
        #[cfg(windows)]
        server
            .wrap(process_wrap::std::JobObject)
            .wrap(process_wrap::std::KillOnDrop);
        let child = server.spawn()?;
        let (tx, outgoing) = mpsc::sync_channel(64);
        let (incoming, rx) = mpsc::sync_channel(64);
        let mut pipe = Self {
            child: Some(child),
            tx,
            rx,
        };
        let child = pipe
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("Proceso LSP ausente"))?;
        let mut input = BufReader::new(
            child
                .stdout()
                .take()
                .ok_or_else(|| io::Error::other("stdout LSP"))?,
        );
        let mut output = child
            .stdin()
            .take()
            .ok_or_else(|| io::Error::other("stdin LSP"))?;
        // Dos productores comparten la señal de disponibilidad, uno por canal de E/S.
        let reader = wake.clone();
        let errors = incoming.clone();
        thread::Builder::new()
            .name("lsp-in".into())
            .spawn(move || {
                loop {
                    let message = read(&mut input);
                    let last = message.is_err();
                    if incoming.send(message).is_err() {
                        break;
                    }
                    reader();
                    if last {
                        break;
                    }
                }
            })?;
        thread::Builder::new()
            .name("lsp-out".into())
            .spawn(move || {
                for message in outgoing {
                    if let Err(err) = write(&mut output, &message) {
                        if errors.send(Err(err)).is_ok() {
                            wake();
                        }
                        break;
                    }
                }
            })?;
        Ok(pipe)
    }
    #[cfg(test)]
    pub(super) fn pair() -> (Self, Receiver<Value>, SyncSender<io::Result<Value>>) {
        let (tx, outgoing) = mpsc::sync_channel(64);
        let (incoming, rx) = mpsc::sync_channel(64);
        (
            Self {
                child: None,
                tx,
                rx,
            },
            outgoing,
            incoming,
        )
    }

    pub fn send(&self, message: Value) -> io::Result<()> {
        self.tx.try_send(message).map_err(io::Error::other)
    }
    pub fn next(&self) -> io::Result<Option<Value>> {
        match self.rx.try_recv() {
            Ok(value) => value.map(Some),
            Err(TryRecvError::Empty) => Ok(None),
            Err(TryRecvError::Disconnected) => Err(io::Error::other("LSP desconectado")),
        }
    }
    pub fn terminate(&mut self) -> io::Result<()> {
        let Some(child) = &mut self.child else {
            return Ok(());
        };
        // El servidor puede haber salido aunque aún queden auxiliares.
        // Detener el grupo antes de recoger el PID de su líder.
        if let Err(error) = child.start_kill()
            && child.try_wait()?.is_none()
        {
            return Err(error);
        }
        child.wait()?;
        self.child = None;
        Ok(())
    }
}

impl Drop for Transport {
    fn drop(&mut self) {
        if let Err(e) = self.terminate() {
            eprintln!("Error al detener rust-analyzer: {e}");
        }
    }
}

#[cfg(test)]
mod lifecycle;

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn framed_utf8() -> io::Result<()> {
        let message = serde_json::json!({"texto":"🌍"});
        let mut data = Vec::new();
        write(&mut data, &message)?;
        write(&mut data, &Value::Null)?;
        let mut input = data.as_slice();
        assert_eq!(read(&mut input)?, message);
        assert_eq!(read(&mut input)?, Value::Null);
        assert!(read(&mut &b"Content-Length: 900000000\r\n\r\n"[..]).is_err());
        assert!(read(&mut &b"Content-Length: 3\r\n\r\n{}"[..]).is_err());
        Ok(())
    }
}
