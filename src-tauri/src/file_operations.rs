use super::{db_err, Database};
use rusqlite::OptionalExtension;
use serde::{Deserialize, Serialize};
use std::{
    collections::{HashMap, HashSet},
    fs,
    path::{Path, PathBuf},
};
use tauri::State;
pub(crate) mod copy;

#[derive(Serialize)]
pub struct PlannedFile {
    asset_id: i64,
    name: String,
    source_path: Option<String>,
    destination_path: Option<String>,
    size_bytes: Option<i64>,
    status: String,
    detail: String,
}

#[derive(Serialize)]
pub struct OrganizationPlan {
    destination_root: String,
    project: Option<String>,
    folder_rule: String,
    items: Vec<PlannedFile>,
    ready: usize,
    blocked: usize,
}

#[derive(Deserialize)]
pub struct OrganizationRules {
    filename: String,
    folder: String,
}

fn folder_component(
    rule: &str,
    project: Option<&str>,
    source: &Path,
) -> Result<Option<String>, String> {
    match rule {
        "flat" => Ok(None),
        "project" => Ok(Some(safe_component(
            project.ok_or("Choose a project for project folders")?,
        ))),
        "format" => Ok(Some(safe_component(
            &source
                .extension()
                .and_then(|s| s.to_str())
                .unwrap_or("other")
                .to_ascii_lowercase(),
        ))),
        _ => Err("Unknown folder rule".into()),
    }
}

fn safe_component(value: &str) -> String {
    let mut component: String = value
        .chars()
        .map(|character| {
            if character.is_control() || "<>:\"/\\|?*".contains(character) {
                '_'
            } else {
                character
            }
        })
        .collect();
    component = component
        .trim_matches(|character| character == ' ' || character == '.')
        .to_owned();

    if component.encode_utf16().count() > 180 {
        if let Some((base, extension)) = component
            .rsplit_once('.')
            .filter(|(_, extension)| !extension.is_empty())
        {
            let extension_units = extension.encode_utf16().count() + 1;
            if extension_units < 40 {
                let base_limit = 180 - extension_units;
                let shortened = truncate_utf16(base, base_limit);
                component = format!("{shortened}.{extension}");
            } else {
                component = truncate_utf16(&component, 180);
            }
        } else {
            component = truncate_utf16(&component, 180);
        }
    }
    component = component
        .trim_matches(|character| character == ' ' || character == '.')
        .to_owned();
    if component.is_empty() {
        component = "model".into();
    }

    let stem = component
        .split('.')
        .next()
        .unwrap_or(&component)
        .trim_matches(' ')
        .trim_matches('.')
        .to_ascii_uppercase();
    if matches!(
        stem.as_str(),
        "CON"
            | "PRN"
            | "AUX"
            | "NUL"
            | "CONIN$"
            | "CONOUT$"
            | "CLOCK$"
            | "COM1"
            | "COM2"
            | "COM3"
            | "COM4"
            | "COM5"
            | "COM6"
            | "COM7"
            | "COM8"
            | "COM9"
            | "LPT1"
            | "LPT2"
            | "LPT3"
            | "LPT4"
            | "LPT5"
            | "LPT6"
            | "LPT7"
            | "LPT8"
            | "LPT9"
            | "COM¹"
            | "COM²"
            | "COM³"
            | "LPT¹"
            | "LPT²"
            | "LPT³"
    ) {
        component.insert(0, '_');
    }
    component
}

fn truncate_utf16(value: &str, limit: usize) -> String {
    let mut used = 0;
    value
        .chars()
        .take_while(|character| {
            let width = character.len_utf16();
            if used + width > limit {
                return false;
            }
            used += width;
            true
        })
        .collect()
}

fn normalized(path: &Path) -> String {
    let text = path.to_string_lossy().replace('/', "\\");
    let text = if let Some(rest) = text.strip_prefix(r"\\?\UNC\") {
        format!(r"\\{rest}")
    } else {
        text.strip_prefix(r"\\?\").unwrap_or(&text).to_owned()
    };
    text.to_lowercase()
}

fn resolve_destination_root(path: &str) -> Result<PathBuf, String> {
    let input = PathBuf::from(path.trim());
    if !input.is_absolute() {
        return Err("Choose an absolute destination folder".into());
    }
    for ancestor in input.ancestors() {
        let metadata = fs::symlink_metadata(ancestor).map_err(db_err)?;
        if metadata.file_type().is_symlink() {
            return Err("Destination folder cannot contain symbolic links".into());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if metadata.file_attributes() & 0x400 != 0 {
                return Err("Destination folder cannot contain reparse points".into());
            }
        }
    }
    let metadata = fs::symlink_metadata(&input).map_err(db_err)?;
    if !metadata.is_dir() {
        return Err("Destination must be an existing folder".into());
    }
    let canonical = fs::canonicalize(input).map_err(db_err)?;
    #[cfg(windows)]
    {
        let text = canonical.to_string_lossy();
        if let Some(rest) = text.strip_prefix(r"\\?\UNC\") {
            return Ok(PathBuf::from(format!(r"\\{rest}")));
        }
        if let Some(rest) = text.strip_prefix(r"\\?\") {
            return Ok(PathBuf::from(rest));
        }
    }
    Ok(canonical)
}

fn source_status(path: &str, size: Option<i64>, modified: Option<&str>) -> (String, String) {
    match super::file_safety::regular(Path::new(path)) {
        Ok(metadata) => {
            let actual_size = i64::try_from(metadata.len()).ok();
            let actual_modified = metadata
                .modified()
                .ok()
                .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
            if actual_size == size && actual_modified.as_deref() == modified {
                ("ready".into(), String::new())
            } else {
                (
                    "source_changed".into(),
                    "Indexed size or modification stamp changed; rescan and review again".into(),
                )
            }
        }
        Err(error) => ("source_unavailable".into(), error),
    }
}

fn collision_keys(rows: &[(PlannedFile, Option<String>)]) -> HashSet<String> {
    let mut counts = HashMap::<String, usize>::new();
    for (item, key) in rows {
        if item.status == "ready" {
            if let Some(key) = key {
                *counts.entry(key.clone()).or_default() += 1;
            }
        }
    }
    counts
        .into_iter()
        .filter_map(|(key, count)| (count > 1).then_some(key))
        .collect()
}

#[tauri::command]
pub fn preview_file_organization(
    ids: Vec<i64>,
    destination_root: String,
    project_id: Option<i64>,
    rules: Option<OrganizationRules>,
    db: State<'_, Database>,
) -> Result<OrganizationPlan, String> {
    plan_organization(ids, destination_root, project_id, rules, &db.0)
}

fn plan_organization(
    ids: Vec<i64>,
    destination_root: String,
    project_id: Option<i64>,
    rules: Option<OrganizationRules>,
    db: &std::sync::Mutex<rusqlite::Connection>,
) -> Result<OrganizationPlan, String> {
    if ids.is_empty()
        || ids.len() > 100
        || ids.iter().copied().collect::<HashSet<_>>().len() != ids.len()
    {
        return Err("Select 1–100 unique models".into());
    }
    let root = resolve_destination_root(&destination_root)?;
    let connection = db.lock().map_err(db_err)?;
    let project = if let Some(id) = project_id {
        Some(
            connection
                .query_row("SELECT name FROM model_sets WHERE id=?1", [id], |row| {
                    row.get::<_, String>(0)
                })
                .optional()
                .map_err(db_err)?
                .ok_or("Project not found")?,
        )
    } else {
        None
    };
    let rules = rules.unwrap_or_else(|| OrganizationRules {
        filename: "original".into(),
        folder: if project.is_some() { "project" } else { "flat" }.into(),
    });
    if !matches!(rules.filename.as_str(), "original" | "id_original" | "id") {
        return Err("Unknown filename rule".into());
    }
    folder_component(&rules.folder, project.as_deref(), Path::new("model.stl"))?;

    let mut raw = Vec::with_capacity(ids.len());
    for asset_id in ids {
        let row: Option<(String, String, Option<i64>, Option<String>)> = connection
            .query_row(
                "SELECT a.display_name,f.path,f.size_bytes,f.modified_at
                 FROM assets a
                 JOIN file_locations f ON f.asset_id=a.id
                 JOIN sources s ON s.id=f.source_id
                 WHERE a.id=?1 AND f.available=1 AND s.enabled=1
                 ORDER BY f.id LIMIT 1",
                [asset_id],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
            )
            .optional()
            .map_err(db_err)?;
        let Some((name, path, size, modified)) = row else {
            raw.push((
                PlannedFile {
                    asset_id,
                    name: format!("Model {asset_id}"),
                    source_path: None,
                    destination_path: None,
                    size_bytes: None,
                    status: "source_unavailable".into(),
                    detail: "No available file location in an enabled source".into(),
                },
                None,
            ));
            continue;
        };

        if let Some(project_id) = project_id {
            let member: bool = connection
                .query_row(
                    "SELECT EXISTS(
                         SELECT 1 FROM model_set_items WHERE set_id=?1 AND asset_id=?2
                     )",
                    rusqlite::params![project_id, asset_id],
                    |row| row.get(0),
                )
                .map_err(db_err)?;
            if !member {
                raw.push((
                    PlannedFile {
                        asset_id,
                        name,
                        source_path: Some(path),
                        destination_path: None,
                        size_bytes: size,
                        status: "not_in_project".into(),
                        detail: "Selected model is not linked to the chosen project".into(),
                    },
                    None,
                ));
                continue;
            }
        }

        let original = Path::new(&path)
            .file_name()
            .and_then(|s| s.to_str())
            .unwrap_or(&name);
        let filename = match rules.filename.as_str() {
            "id_original" => format!("{asset_id}_{original}"),
            "id" => format!(
                "{asset_id}.{}",
                Path::new(&path)
                    .extension()
                    .and_then(|s| s.to_str())
                    .unwrap_or("model")
            ),
            _ => original.to_owned(),
        };
        let safe_name = safe_component(&filename);
        let folder = folder_component(&rules.folder, project.as_deref(), Path::new(&path))?;
        let directory = folder
            .as_ref()
            .map(|part| root.join(part))
            .unwrap_or_else(|| root.clone());
        let destination = directory.join(safe_name);
        let (mut status, mut detail) = source_status(&path, size, modified.as_deref());

        if status == "ready" && normalized(Path::new(&path)) == normalized(&destination) {
            status = "same_path".into();
            detail = "Source and destination are the same path".into();
        }
        if status == "ready" && folder.is_some() {
            match fs::symlink_metadata(&directory) {
                Ok(metadata) => {
                    if metadata.file_type().is_symlink() {
                        status = "unsafe_destination_folder".into();
                        detail = "Destination subfolder is a symbolic link".into();
                    }
                    #[cfg(windows)]
                    {
                        use std::os::windows::fs::MetadataExt;
                        if metadata.file_attributes() & 0x400 != 0 {
                            status = "unsafe_destination_folder".into();
                            detail = "Destination subfolder is a reparse point".into();
                        }
                    }
                    if status == "ready" && !metadata.is_dir() {
                        status = "destination_folder_conflict".into();
                        detail = "The destination folder name is occupied by a file".into();
                    }
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                    detail = "Destination folder would need creation after approval".into();
                }
                Err(error) => {
                    status = "destination_unavailable".into();
                    detail = format!("Cannot inspect destination folder: {error}");
                }
            }
        }

        if status == "ready" {
            match fs::symlink_metadata(&destination) {
                Ok(_) => {
                    status = "destination_exists".into();
                    detail = "Destination already exists; no overwrite is planned".into();
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(error) => {
                    status = "destination_unavailable".into();
                    detail = format!("Cannot inspect destination path: {error}");
                }
            }
        }

        let key = normalized(&destination);
        raw.push((
            PlannedFile {
                asset_id,
                name,
                source_path: Some(path),
                destination_path: Some(destination.to_string_lossy().into_owned()),
                size_bytes: size,
                status,
                detail,
            },
            Some(key),
        ));
    }

    let collisions = collision_keys(&raw);
    let mut items = Vec::with_capacity(raw.len());
    for (mut item, key) in raw {
        if item.status == "ready" && key.as_ref().is_some_and(|key| collisions.contains(key)) {
            item.status = "plan_collision".into();
            item.detail =
                "Multiple selected models map to this destination; revise the plan".into();
        }
        items.push(item);
    }
    let ready = items.iter().filter(|item| item.status == "ready").count();
    let blocked = items.len() - ready;
    Ok(OrganizationPlan {
        destination_root: root.to_string_lossy().into_owned(),
        project,
        folder_rule: rules.folder,
        items,
        ready,
        blocked,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn safe_names_are_windows_path_components() {
        assert_eq!(safe_component("CON"), "_CON");
        assert_eq!(safe_component("CON.txt"), "_CON.txt");
        assert_eq!(safe_component("CONIN$.log"), "_CONIN$.log");
        assert_eq!(safe_component("COM¹"), "_COM¹");
        assert_eq!(safe_component(" .bad/name?.stl. "), "bad_name_.stl");
        assert_eq!(safe_component("..."), "model");
    }

    #[test]
    fn long_names_keep_a_short_extension_within_the_utf16_limit() {
        let value = format!("{}.stl", "x".repeat(220));
        let safe = safe_component(&value);
        assert!(safe.ends_with(".stl"));
        assert!(safe.encode_utf16().count() <= 180);
        assert!(!safe.ends_with('.'));
    }

    #[test]
    fn destination_collisions_are_reported_for_every_selected_model() {
        let item = |id| PlannedFile {
            asset_id: id,
            name: format!("model-{id}"),
            source_path: Some(format!("source-{id}.stl")),
            destination_path: Some("target/model.stl".into()),
            size_bytes: Some(1),
            status: "ready".into(),
            detail: String::new(),
        };
        let rows = vec![
            (item(1), Some("target\\model.stl".into())),
            (item(2), Some("target\\model.stl".into())),
        ];
        assert_eq!(collision_keys(&rows).len(), 1);
    }
}
