mod guard;

use super::{Document, Error};
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File},
    io::{self, BufRead, BufReader, Write},
    path::{Path, PathBuf},
};
use tempfile::NamedTempFile;

/// Independiente de las revisiones que aún admite el historial de deshacer.
pub(super) struct SavedFile {
    path: PathBuf,
    digest: [u8; 32],
}

impl SavedFile {
    fn verify(&self, file: &File) -> Result<(), Error> {
        let mut input = BufReader::with_capacity(64 * 1024, file);
        let mut hash = Sha256::new();
        loop {
            let chunk = match input.fill_buf() {
                Ok([]) => break,
                Ok(bytes) => bytes,
                Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                Err(e) => return Err(e.into()),
            };
            hash.update(chunk);
            let len = chunk.len();
            input.consume(len);
        }
        if hash.finalize().as_slice() != self.digest {
            return Err(Error::ExternalChange);
        }
        Ok(())
    }
}

fn changed_if_missing(error: io::Error) -> Error {
    if error.kind() == io::ErrorKind::NotFound {
        Error::ExternalChange
    } else {
        error.into()
    }
}

fn parent_dir(path: &Path) -> &Path {
    path.parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."))
}

fn new_file_path(path: &Path) -> Result<PathBuf, Error> {
    let name = path.file_name().ok_or(Error::InvalidTarget)?;
    Ok(parent_dir(path).canonicalize()?.join(name))
}

impl Document {
    /// Identidad para consultar el registro antes de guardar, incluso si
    /// se eliminó el archivo. El guardado vuelve a validar el destino.
    pub fn save_path(path: &Path) -> Result<PathBuf, Error> {
        match path.canonicalize() {
            Ok(full) => Ok(full),
            Err(e) if e.kind() == io::ErrorKind::NotFound => new_file_path(path),
            Err(e) => Err(e.into()),
        }
    }

    pub fn open(path: impl AsRef<Path>) -> Result<Self, Error> {
        let path = path.as_ref().canonicalize()?;
        let mut doc = Self::new(fs::read_to_string(&path)?);
        doc.record_saved(path);
        Ok(doc)
    }

    /// Ruta de la última apertura o escritura correcta.
    pub fn path(&self) -> Option<&Path> {
        self.saved.as_ref().map(|file| file.path.as_path())
    }

    fn record_saved(&mut self, path: PathBuf) {
        self.saved = Some(SavedFile {
            path,
            digest: Sha256::digest(self.text.as_bytes()).into(),
        });
        self.history.mark_saved();
    }

    /// Sincroniza un temporal en el mismo directorio. Al guardar en la ruta
    /// original exige que sigan allí los bytes de la última lectura o escritura.
    /// Si otra instancia de VRS está reemplazando el destino, conserva los
    /// cambios pendientes y devuelve un error sin esperar a que termine.
    pub fn save(&mut self, path: impl AsRef<Path>) -> Result<(), Error> {
        let path = path.as_ref();
        let parent = parent_dir(path);
        let (resolved, permissions) = match fs::symlink_metadata(path) {
            Ok(meta) if meta.is_file() && !meta.permissions().readonly() => {
                (path.canonicalize()?, Some(meta.permissions()))
            }
            Ok(_) => return Err(Error::InvalidTarget),
            Err(e) if e.kind() == io::ErrorKind::NotFound => (new_file_path(path)?, None),
            Err(e) => return Err(e.into()),
        };
        let original = self
            .saved
            .as_ref()
            .filter(|saved| saved.path == resolved || saved.path == path);
        if original.is_some() && permissions.is_none() {
            return Err(Error::ExternalChange);
        }

        let mut temp = NamedTempFile::new_in(parent)?;
        temp.write_all(self.text.as_bytes())?;
        if let Some(mode) = permissions {
            temp.as_file().set_permissions(mode)?;
            temp.as_file().sync_all()?;
            // Mantener la exclusión desde la verificación hasta el reemplazo.
            let guard = guard::acquire(&resolved)?;
            guard.verify_target(path, original)?;
            temp.persist(path).map_err(|e| e.error)?;
        } else {
            temp.as_file().sync_all()?;
            temp.persist_noclobber(path)
                .map_err(|e| match e.error.kind() {
                    io::ErrorKind::AlreadyExists => Error::ExternalChange,
                    _ => e.error.into(),
                })?;
        }
        self.record_saved(resolved);
        Ok(())
    }
}
