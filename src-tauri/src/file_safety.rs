use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
};
pub(crate) struct RemoveOnDrop {
    path: PathBuf,
    active: bool,
}
impl RemoveOnDrop {
    pub(crate) fn new(path: PathBuf) -> Self {
        Self { path, active: true }
    }
    pub(crate) fn disarm(mut self) {
        self.active = false;
    }
}
impl Drop for RemoveOnDrop {
    fn drop(&mut self) {
        if self.active {
            let _ = fs::remove_file(&self.path);
        }
    }
}
pub fn regular(path: &Path) -> Result<fs::Metadata, String> {
    if !path.is_absolute() {
        return Err("Expected absolute path".into());
    }
    for p in path.ancestors() {
        if p.as_os_str().is_empty() {
            continue;
        }
        let m = fs::symlink_metadata(p).map_err(super::db_err)?;
        if m.file_type().is_symlink() {
            return Err("Symbolic links are not supported".into());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if m.file_attributes() & 0x400 != 0 {
                return Err("Reparse points are not supported".into());
            }
        }
    }
    let m = fs::symlink_metadata(path).map_err(super::db_err)?;
    if !m.is_file() {
        return Err("Expected regular file".into());
    }
    Ok(m)
}
pub fn unchanged(a: &fs::Metadata, b: &fs::Metadata) -> bool {
    a.len() == b.len() && a.modified().ok() == b.modified().ok()
}
pub(crate) fn open_stable_read(path: &Path) -> std::io::Result<fs::File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;
        const FILE_SHARE_READ: u32 = 0x0000_0001;
        fs::OpenOptions::new()
            .read(true)
            .share_mode(FILE_SHARE_READ)
            .open(path)
    }
    #[cfg(not(windows))]
    {
        fs::File::open(path)
    }
}
pub(crate) fn write_new_file(path: &Path, bytes: &[u8]) -> Result<(), String> {
    write_new_file_with(path, |file| file.write_all(bytes))
}
fn write_new_file_with(
    path: &Path,
    write: impl FnOnce(&mut fs::File) -> std::io::Result<()>,
) -> Result<(), String> {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(super::db_err)?;
    let cleanup = RemoveOnDrop::new(path.to_path_buf());
    if let Err(error) = write(&mut file).and_then(|()| file.sync_all()) {
        drop(file);
        return Err(error.to_string());
    }
    drop(file);
    cleanup.disarm();
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    fn temp_path() -> PathBuf {
        std::env::temp_dir().join(format!(
            "modelvault-cleanup-{}-{}.tmp",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ))
    }
    #[test]
    fn cleanup_guard_removes_its_temporary_file() {
        let path = temp_path();
        fs::write(&path, b"temporary").unwrap();
        {
            let _cleanup = RemoveOnDrop::new(path.clone());
            assert!(path.exists());
        }
        assert!(!path.exists());
    }
    #[test]
    fn disarmed_cleanup_guard_leaves_committed_file() {
        let path = temp_path();
        fs::write(&path, b"committed").unwrap();
        RemoveOnDrop::new(path.clone()).disarm();
        assert!(path.exists());
        fs::remove_file(path).unwrap();
    }

    #[cfg(windows)]
    #[test]
    fn stable_read_handle_blocks_writes_and_replacement_until_closed() {
        let path = temp_path();
        let _cleanup = RemoveOnDrop::new(path.clone());
        fs::write(&path, b"stable fixture").unwrap();
        let file = open_stable_read(&path).unwrap();

        assert!(fs::OpenOptions::new().write(true).open(&path).is_err());
        assert!(fs::remove_file(&path).is_err());

        drop(file);
        assert!(fs::OpenOptions::new().write(true).open(&path).is_ok());
        fs::remove_file(&path).unwrap();
    }

    #[test]
    fn failed_new_file_write_removes_partial_output() {
        let path = temp_path();
        let result = write_new_file_with(&path, |file| {
            file.write_all(b"partial")?;
            Err(std::io::Error::other("injected write failure"))
        });
        assert!(result.is_err());
        assert!(!path.exists());
    }

    #[test]
    fn new_file_write_never_overwrites_existing_output() {
        let path = temp_path();
        fs::write(&path, b"preserved").unwrap();
        assert!(write_new_file(&path, b"replacement").is_err());
        assert_eq!(fs::read(&path).unwrap(), b"preserved");
        fs::remove_file(path).unwrap();
    }

    #[cfg(windows)]
    #[test]
    fn rejects_windows_directory_junctions() {
        let root = temp_path();
        fs::create_dir(&root).unwrap();
        let target = root.join("target");
        let link = root.join("junction");
        fs::create_dir(&target).unwrap();
        fs::write(target.join("part.stl"), b"mesh").unwrap();
        let result = std::process::Command::new("powershell.exe")
            .args([
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "New-Item -ItemType Junction -Path $env:MV_TEST_LINK -Target $env:MV_TEST_TARGET -ErrorAction Stop | Out-Null",
            ])
            .env("MV_TEST_LINK", &link)
            .env("MV_TEST_TARGET", &target)
            .output()
            .unwrap();
        if !result.status.success() {
            let _ = fs::remove_dir_all(&root);
            let output = format!(
                "{}{}",
                String::from_utf8_lossy(&result.stdout),
                String::from_utf8_lossy(&result.stderr)
            );
            let lower = output.to_ascii_lowercase();
            if lower.contains("access is denied") || lower.contains("access denied") {
                eprintln!("SKIPPED: Windows denied creation of the disposable junction fixture");
                return;
            }
            panic!("Could not create a disposable junction: {output}");
        }
        let rejected = regular(&link.join("part.stl")).is_err();
        fs::remove_dir(&link).unwrap();
        fs::remove_dir_all(&root).unwrap();
        assert!(rejected);
    }
}
