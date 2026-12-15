use std::{
    fs,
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
}
