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
