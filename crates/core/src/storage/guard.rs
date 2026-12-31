//! Exclusión breve entre escritores de VRS. No se espera al propietario.
use super::{Error, File, Path, changed_if_missing, fs};
#[cfg(not(windows))]
use std::fs::TryLockError;

pub(super) struct Guard {
    #[cfg(not(windows))]
    file: File,
    #[cfg(windows)]
    _marker: File,
}

#[cfg(not(windows))]
pub(super) fn acquire(path: &Path) -> Result<Guard, Error> {
    let file = File::open(path).map_err(changed_if_missing)?;
    file.try_lock().map_err(|error| match error {
        TryLockError::WouldBlock => Error::SaveBusy,
        TryLockError::Error(e) => e.into(),
    })?;
    Ok(Guard { file })
}

// Windows puede rechazar un reemplazo con el destino abierto. Reservar
// solo un nombre auxiliar del directorio. create_new nunca abre un archivo
// ajeno y el sistema elimina el nuestro al cerrar el último descriptor.
#[cfg(windows)]
pub(super) fn acquire(path: &Path) -> Result<Guard, Error> {
    use std::os::windows::fs::OpenOptionsExt;
    // Win32 CreateFileW, dwFlagsAndAttributes.
    const FILE_FLAG_DELETE_ON_CLOSE: u32 = 0x0400_0000;
    const FILE_ATTRIBUTE_HIDDEN: u32 = 0x2;
    let marker = marker_path(path)?;
    let file = File::options()
        .write(true)
        .create_new(true)
        .attributes(FILE_ATTRIBUTE_HIDDEN)
        .custom_flags(FILE_FLAG_DELETE_ON_CLOSE)
        .share_mode(0)
        .open(marker)
        .map_err(|e| match e.kind() {
            std::io::ErrorKind::AlreadyExists => Error::SaveBusy,
            _ => e.into(),
        })?;
    Ok(Guard { _marker: file })
}

#[cfg(windows)]
fn marker_path(path: &Path) -> Result<std::path::PathBuf, Error> {
    use sha2::{Digest, Sha256};
    // Un nombre de longitud fija incluso para rutas con componentes largos.
    let name = path.file_name().ok_or(Error::InvalidTarget)?;
    let digest = Sha256::digest(name.to_string_lossy().to_uppercase().as_bytes());
    let tag = u128::from_be_bytes(*digest.first_chunk().ok_or(Error::InvalidTarget)?);
    Ok(path.with_file_name(format!(".vrs-save-{tag:032x}.lock")))
}

impl Guard {
    pub(super) fn verify_target(
        &self,
        path: &Path,
        original: Option<&super::SavedFile>,
    ) -> Result<(), Error> {
        if let Some(saved) = original {
            #[cfg(windows)]
            let file = &File::open(path).map_err(changed_if_missing)?;
            #[cfg(not(windows))]
            let file = &self.file;
            saved.verify(file)?;
        }
        let current = fs::symlink_metadata(path).map_err(changed_if_missing)?;
        if !current.is_file() {
            return Err(Error::ExternalChange);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            // El descriptor pudo abrirse antes del reemplazo de otra ventana
            // y adquirir el bloqueo después. Comprobar el nombre bajo bloqueo.
            let locked = self.file.metadata()?;
            if (locked.dev(), locked.ino()) != (current.dev(), current.ino()) {
                return Err(Error::ExternalChange);
            }
        }
        if current.permissions().readonly() {
            return Err(Error::InvalidTarget);
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Document, Position};
    type Result = std::result::Result<(), Box<dyn std::error::Error>>;

    #[cfg(windows)]
    #[test]
    fn never_truncate_or_remove_an_existing_marker() -> Result {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("同時.txt");
        fs::write(&path, "original")?;
        let mut doc = Document::open(&path)?;
        doc.insert(Position(0), "X")?;
        let marker = marker_path(&path.canonicalize()?)?;
        fs::write(&marker, "ajeno")?;
        assert!(matches!(doc.save(&path), Err(Error::SaveBusy)));
        assert_eq!(fs::read_to_string(marker)?, "ajeno");
        assert_eq!(fs::read_to_string(path)?, "original");
        assert!(doc.is_modified());
        Ok(())
    }

    #[cfg(unix)]
    #[test]
    fn obsolete_handle_cannot_replace_the_new_file() -> Result {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("東京.txt");
        fs::write(&path, "original")?;
        let stale = File::open(&path)?;
        let mut first = Document::open(&path)?;
        first.insert(Position(0), "A")?;
        first.save(&path)?;
        stale.try_lock()?;
        let guard = Guard { file: stale };
        assert!(matches!(
            guard.verify_target(&path, None),
            Err(Error::ExternalChange)
        ));
        assert_eq!(fs::read_to_string(&path)?, first.text());
        Ok(())
    }

    #[test]
    fn busy_target_keeps_dirty_text_and_allows_retry_after_unlock() -> Result {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("archivo");
        fs::write(&path, "🌍\r\n")?;
        let mut doc = Document::open(&path)?;
        doc.insert(Position(0), "東京")?;
        let other = acquire(&path.canonicalize()?)?;
        assert!(matches!(doc.save(&path), Err(Error::SaveBusy)));
        assert!(doc.is_modified());
        assert_eq!(doc.text(), "東京🌍\r\n");
        assert_eq!(doc.path(), Some(path.canonicalize()?.as_path()));
        drop(other);
        assert_eq!(fs::read_dir(dir.path())?.count(), 1);
        assert_eq!(fs::read_to_string(&path)?, "🌍\r\n");
        doc.save(&path)?;
        assert!(!doc.is_modified());
        assert_eq!(fs::read_to_string(path)?, doc.text());
        Ok(())
    }
}
