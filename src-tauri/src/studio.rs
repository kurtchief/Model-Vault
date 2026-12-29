use super::{db_err, preview, Database};
use reqwest::blocking::Client;
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{Read, Write},
    path::Path,
    time::Duration,
};
use tauri::State;

const BASE: &str = "http://127.0.0.1:8765/v1";
const STYLE_PROFILES_SETTING: &str = "studio_style_profiles_v1";
const MAX_STYLE_PROFILES: usize = 16;
const MAX_STYLE_PROFILE_STORE_BYTES: usize = 64 * 1024;

#[derive(Clone, Debug, Eq, PartialEq, serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GenerationStyleProfile {
    id: String,
    name: String,
    prompt_suffix: String,
    negative_suffix: String,
}

#[derive(serde::Deserialize, serde::Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct GenerationStyleProfileStore {
    schema_version: u8,
    profiles: Vec<GenerationStyleProfile>,
}

impl GenerationStyleProfile {
    fn valid_id(value: &str) -> bool {
        let mut bytes = value.bytes();
        bytes.next().is_some_and(|first| first.is_ascii_lowercase())
            && value.len() <= 32
            && bytes.all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_')
    }

    fn valid(&self) -> bool {
        let safe_text = |value: &str, max: usize| {
            value.chars().count() <= max
                && value
                    .chars()
                    .all(|c| !c.is_control() || c == '\n' || c == '\t')
        };
        Self::valid_id(&self.id)
            && !self.name.trim().is_empty()
            && self.name.chars().count() <= 48
            && safe_text(&self.name, 48)
            && safe_text(&self.prompt_suffix, 512)
            && safe_text(&self.negative_suffix, 512)
            && (!self.prompt_suffix.trim().is_empty() || !self.negative_suffix.trim().is_empty())
    }
}

fn style_profile_store(connection: &Connection) -> Result<GenerationStyleProfileStore, String> {
    let value: Option<String> = connection
        .query_row(
            "SELECT value FROM app_settings WHERE key=?1",
            [STYLE_PROFILES_SETTING],
            |row| row.get(0),
        )
        .optional()
        .map_err(db_err)?;
    let Some(value) = value else {
        return Ok(GenerationStyleProfileStore {
            schema_version: 1,
            profiles: Vec::new(),
        });
    };
    if value.len() > MAX_STYLE_PROFILE_STORE_BYTES {
        return Err("Saved style profiles exceed the storage limit".into());
    }
    let store: GenerationStyleProfileStore = serde_json::from_str(&value).map_err(db_err)?;
    if store.schema_version != 1
        || store.profiles.len() > MAX_STYLE_PROFILES
        || store.profiles.iter().any(|profile| !profile.valid())
        || store.profiles.iter().enumerate().any(|(index, profile)| {
            store.profiles[..index].iter().any(|previous| {
                previous.id == profile.id || previous.name.eq_ignore_ascii_case(&profile.name)
            })
        })
    {
        return Err("Saved style profile data is invalid".into());
    }
    Ok(store)
}

fn write_style_profile_store(
    connection: &Connection,
    profiles: Vec<GenerationStyleProfile>,
) -> Result<Vec<GenerationStyleProfile>, String> {
    let store = GenerationStyleProfileStore {
        schema_version: 1,
        profiles,
    };
    let encoded = serde_json::to_string(&store).map_err(db_err)?;
    if encoded.len() > MAX_STYLE_PROFILE_STORE_BYTES {
        return Err("Saved style profiles exceed the storage limit".into());
    }
    connection
        .execute(
            "INSERT INTO app_settings(key,value) VALUES(?1,?2) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            params![STYLE_PROFILES_SETTING, encoded],
        )
        .map_err(db_err)?;
    Ok(store.profiles)
}

fn edit_style_profiles(
    connection: &Connection,
    action: &str,
    profile: Option<GenerationStyleProfile>,
) -> Result<Vec<GenerationStyleProfile>, String> {
    let mut store = style_profile_store(connection)?;
    match action {
        "list" if profile.is_none() => Ok(store.profiles),
        "save" => {
            let profile = profile.ok_or("A style profile is required")?;
            if !profile.valid() {
                return Err("Style profile name or prompt text is outside supported bounds".into());
            }
            let existing = store.profiles.iter().position(|item| item.id == profile.id);
            if store.profiles.iter().enumerate().any(|(index, item)| {
                Some(index) != existing && item.name.eq_ignore_ascii_case(&profile.name)
            }) {
                return Err("A style profile already uses that name".into());
            }
            if existing.is_none() && store.profiles.len() >= MAX_STYLE_PROFILES {
                return Err("At most 16 style profiles can be saved".into());
            }
            if let Some(index) = existing {
                store.profiles[index] = profile;
            } else {
                store.profiles.push(profile);
            }
            store.profiles.sort_by_key(|item| item.name.to_lowercase());
            write_style_profile_store(connection, store.profiles)
        }
        "delete" => {
            let profile = profile.ok_or("A style profile is required")?;
            if !GenerationStyleProfile::valid_id(&profile.id) {
                return Err("Invalid style profile ID".into());
            }
            let before = store.profiles.len();
            store.profiles.retain(|item| item.id != profile.id);
            if store.profiles.len() == before {
                return Err("Style profile was not found".into());
            }
            write_style_profile_store(connection, store.profiles)
        }
        _ => Err("Unsupported style profile action".into()),
    }
}

fn append_style_text(base: &str, suffix: &str) -> String {
    match (base.trim(), suffix.trim()) {
        (base, "") => base.to_string(),
        ("", suffix) => suffix.to_string(),
        (base, suffix) => format!("{base}, {suffix}"),
    }
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct TextImageRecipe {
    prompt: String,
    negative: String,
    seed: u32,
    width: u32,
    height: u32,
    steps: u32,
}

impl TextImageRecipe {
    fn valid(&self) -> bool {
        let text = |s: &str| s.chars().all(|c| !c.is_control() || c == '\n' || c == '\t');
        !self.prompt.trim().is_empty()
            && self.prompt.chars().count() <= 2048
            && self.negative.chars().count() <= 1024
            && text(&self.prompt)
            && text(&self.negative)
            && self.seed <= i32::MAX as u32
            && [self.width, self.height]
                .iter()
                .all(|v| (256..=1024).contains(v) && v % 64 == 0)
            && (1..=40).contains(&self.steps)
    }
}

fn apply_style_profile(recipe: &mut TextImageRecipe, profile: &GenerationStyleProfile) -> bool {
    if !profile.valid() {
        return false;
    }
    recipe.prompt = append_style_text(&recipe.prompt, &profile.prompt_suffix);
    recipe.negative = append_style_text(&recipe.negative, &profile.negative_suffix);
    recipe.valid()
}

#[tauri::command]
pub fn studio_style_profiles(
    action: String,
    profile: Option<GenerationStyleProfile>,
    db: State<'_, Database>,
) -> Result<Vec<GenerationStyleProfile>, String> {
    let connection = db.0.lock().map_err(db_err)?;
    edit_style_profiles(&connection, &action, profile)
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct TextMeshSettings {
    device: String,
    resolution: u32,
    seed: u32,
}

impl TextMeshSettings {
    fn valid(&self) -> bool {
        matches!(self.device.as_str(), "cpu" | "cuda:0" | "cuda:1")
            && matches!(self.resolution, 128 | 256)
            && self.seed <= i32::MAX as u32
    }
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct InpaintSettings {
    prompt: String,
    negative: String,
    seed: u32,
    steps: u32,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct ImageTransformSettings {
    prompt: String,
    negative: String,
    seed: u32,
    steps: u32,
    strength: f64,
}

impl ImageTransformSettings {
    fn valid(&self) -> bool {
        InpaintSettings {
            prompt: self.prompt.clone(),
            negative: self.negative.clone(),
            seed: self.seed,
            steps: self.steps,
        }
        .valid()
            && self.strength.is_finite()
            && (0.05..=0.95).contains(&self.strength)
    }
}

impl InpaintSettings {
    fn valid(&self) -> bool {
        TextImageRecipe {
            prompt: self.prompt.clone(),
            negative: self.negative.clone(),
            seed: self.seed,
            width: 512,
            height: 512,
            steps: self.steps,
        }
        .valid()
    }
}

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct EditOptions {
    iterations: u32,
    strength: f64,
    cell_size: Option<f64>,
    target_triangles: Option<u32>,
    compression_level: Option<u8>,
    compact_glb_json: Option<bool>,
    optimize_geometry: Option<bool>,
    simplify_geometry: Option<bool>,
    max_surface_deviation: Option<f64>,
    segmentation_angle_degrees: Option<f64>,
}

fn valid_segmentation_edit_options(options: Option<EditOptions>) -> bool {
    options.is_none_or(|edit| {
        edit.iterations == 1
            && edit.strength == 0.25
            && edit.cell_size.is_none()
            && edit.target_triangles.is_none()
            && edit.compression_level.is_none()
            && edit.compact_glb_json.is_none()
            && edit.optimize_geometry.is_none()
            && edit.simplify_geometry.is_none()
            && edit.max_surface_deviation.is_none()
            && edit
                .segmentation_angle_degrees
                .is_some_and(|angle| angle.is_finite() && (1.0..=90.0).contains(&angle))
    })
}

fn valid_glb_compression_edit_options(options: Option<EditOptions>) -> bool {
    options.is_some_and(|edit| {
        edit.iterations == 1
            && edit.strength == 0.25
            && edit.cell_size.is_none()
            && edit.target_triangles.is_none()
            && edit
                .compression_level
                .is_some_and(|value| (1..=9).contains(&value))
            && edit.compact_glb_json.is_some()
            && edit.optimize_geometry.is_some()
            && match (edit.simplify_geometry, edit.max_surface_deviation) {
                (Some(false), None) => true,
                (Some(true), Some(value)) => {
                    value.is_finite()
                        && (0.000001..=1000.0).contains(&value)
                        && edit.optimize_geometry == Some(false)
                }
                _ => false,
            }
            && edit.segmentation_angle_degrees.is_none()
    })
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeshEngineOptions {
    target_quads: Option<u32>,
    max_surface_deviation: Option<f64>,
    remesher: Option<String>,
    engine_operation: Option<String>,
    engine_parameters: Option<Value>,
}

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct CutterOptions {
    wall_mm: f64,
    tip_mm: f64,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct ImageRecipe {
    operation: String,
    width: u32,
    #[serde(default = "default_scale_factor")]
    scale_factor: u8,
    brightness: f64,
    contrast: f64,
    saturation: f64,
    key_color: String,
    tolerance: u8,
    width_mm: f64,
    base_mm: f64,
    relief_mm: f64,
    resolution: u32,
    invert: bool,
    normal_strength: f64,
    template_id: Option<String>,
    #[serde(default = "default_border_mm")]
    border_mm: f64,
    #[serde(default)]
    mounting_holes: bool,
    #[serde(default = "default_mount_hole_diameter_mm")]
    mount_hole_diameter_mm: f64,
    #[serde(default)]
    enclosure_depth_mm: f64,
    #[serde(default = "default_enclosure_wall_mm")]
    enclosure_wall_mm: f64,
    #[serde(default)]
    cable_exit_width_mm: f64,
    #[serde(default)]
    cable_exit_height_mm: f64,
    #[serde(default)]
    light_strip_width_mm: f64,
    #[serde(default)]
    light_strip_thickness_mm: f64,
    #[serde(default)]
    service_access_width_mm: f64,
    #[serde(default)]
    service_access_height_mm: f64,
    #[serde(default = "default_image_base_color")]
    base_color: String,
    #[serde(default = "default_image_palette")]
    palette: Vec<String>,
    #[serde(default = "default_magnet_diameter_mm")]
    magnet_diameter_mm: f64,
    #[serde(default = "default_magnet_depth_mm")]
    magnet_depth_mm: f64,
    #[serde(default = "default_magnet_count")]
    magnet_count: u8,
    #[serde(default)]
    overlay_text: Option<String>,
    #[serde(default = "default_font_id")]
    overlay_font: String,
    #[serde(default)]
    logo_sha256: Option<String>,
}

fn default_scale_factor() -> u8 {
    2
}

fn default_border_mm() -> f64 {
    6.0
}

fn default_mount_hole_diameter_mm() -> f64 {
    2.4
}

fn default_enclosure_wall_mm() -> f64 {
    2.4
}

fn default_magnet_diameter_mm() -> f64 {
    6.0
}

fn default_magnet_depth_mm() -> f64 {
    1.5
}

fn default_magnet_count() -> u8 {
    2
}

fn default_image_base_color() -> String {
    "#303030".into()
}

fn default_image_palette() -> Vec<String> {
    vec!["#282828".into(), "#E65B3D".into(), "#F4D35E".into()]
}

impl ImageRecipe {
    fn valid(&self) -> bool {
        let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
        let color_valid = |color: &str| {
            color.len() == 7
                && color.as_bytes()[0] == b'#'
                && color.as_bytes()[1..].iter().all(u8::is_ascii_hexdigit)
        };
        let palette_valid = (2..=4).contains(&self.palette.len())
            && color_valid(&self.base_color)
            && self.palette.iter().all(|color| color_valid(color))
            && self.palette.iter().enumerate().all(|(index, color)| {
                !self.palette[..index]
                    .iter()
                    .any(|previous| previous.eq_ignore_ascii_case(color))
            })
            && !self
                .palette
                .iter()
                .any(|color| color.eq_ignore_ascii_case(&self.base_color));
        let template_valid = match self.template_id.as_deref() {
            None => true,
            Some("P11") => self.operation == "relief" && self.invert,
            Some("P15") | Some("T55") => {
                self.operation == "relief"
                    && !self.invert
                    && range(self.width_mm, 20.0, 300.0)
                    && range(self.base_mm, 1.0, 10.0)
                    && range(self.relief_mm, 0.4, 20.0)
                    && (32..=96).contains(&self.resolution)
            }
            Some("P16") => {
                self.operation == "relief"
                    && !self.invert
                    && range(self.width_mm, 30.0, 200.0)
                    && range(self.base_mm, 1.0, 10.0)
                    && range(self.relief_mm, 0.4, 20.0)
                    && (32..=96).contains(&self.resolution)
            }
            Some("X01") => {
                self.operation == "relief"
                    && !self.invert
                    && self.width_mm <= 150.0
                    && range(self.base_mm, 1.0, 10.0)
                    && self.relief_mm <= 5.0
                    && range(self.magnet_diameter_mm, 3.0, 12.0)
                    && range(self.magnet_depth_mm, 0.5, 5.0)
                    && self.magnet_depth_mm < self.base_mm
                    && (1..=4).contains(&self.magnet_count)
                    && self.width_mm
                        >= f64::from(self.magnet_count) * (self.magnet_diameter_mm + 4.0)
                    && self.logo_sha256.as_deref().is_none_or(valid_digest)
                    && self.overlay_text.as_ref().is_none_or(|text| {
                        valid_font_id(&self.overlay_font)
                            && valid_text_characters(text, 24)
                            && self.resolution >= 24
                    })
                    && (self.overlay_text.is_some() || self.overlay_font == "aileron_regular")
            }
            Some("X06") => {
                self.operation == "relief"
                    && self.invert
                    && range(self.width_mm, 80.0, 300.0)
                    && range(self.base_mm, 1.0, 10.0)
                    && range(self.relief_mm, 0.2, 3.0)
                    && range(self.border_mm, 3.0, 20.0)
                    && self.width_mm > 2.0 * self.border_mm + 10.0
                    && self.resolution >= 32
                    && (!self.mounting_holes
                        || (range(self.mount_hole_diameter_mm, 2.0, 4.0)
                            && self.border_mm >= self.mount_hole_diameter_mm + 1.0))
                    && range(self.enclosure_depth_mm, 0.0, 80.0)
                    && range(self.enclosure_wall_mm, 1.2, 5.0)
                    && (self.enclosure_depth_mm == 0.0
                        || self.enclosure_depth_mm >= self.enclosure_wall_mm + 3.0)
                    && range(self.cable_exit_width_mm, 0.0, 25.0)
                    && range(self.cable_exit_height_mm, 0.0, 20.0)
                    && ((self.cable_exit_width_mm == 0.0) == (self.cable_exit_height_mm == 0.0))
                    && (self.cable_exit_width_mm == 0.0
                        || (self.enclosure_depth_mm > 0.0
                            && self.cable_exit_width_mm >= 2.0
                            && self.cable_exit_height_mm >= 2.0
                            && self.cable_exit_height_mm
                                <= self.enclosure_depth_mm - self.enclosure_wall_mm - 1.0))
                    && range(self.light_strip_width_mm, 0.0, 15.0)
                    && range(self.light_strip_thickness_mm, 0.0, 4.0)
                    && ((self.light_strip_width_mm == 0.0)
                        == (self.light_strip_thickness_mm == 0.0))
                    && (self.light_strip_width_mm == 0.0
                        || (self.light_strip_width_mm >= 2.0
                            && self.light_strip_thickness_mm >= 0.5
                            && self.enclosure_depth_mm > 0.0
                            && self.light_strip_thickness_mm + 0.4 <= self.enclosure_wall_mm - 0.8))
                    && range(self.service_access_width_mm, 0.0, 100.0)
                    && range(self.service_access_height_mm, 0.0, 40.0)
                    && ((self.service_access_width_mm == 0.0)
                        == (self.service_access_height_mm == 0.0))
                    && (self.service_access_width_mm == 0.0
                        || (self.service_access_width_mm >= 10.0
                            && self.service_access_height_mm >= 5.0
                            && self.enclosure_depth_mm > 0.0
                            && self.service_access_height_mm
                                <= self.enclosure_depth_mm - self.enclosure_wall_mm - 1.0))
            }
            Some("X07") => {
                self.operation == "relief"
                    && !self.invert
                    && range(self.width_mm, 20.0, 200.0)
                    && range(self.base_mm, 1.0, 10.0)
                    && range(self.relief_mm, 0.4, 20.0)
                    && (32..=64).contains(&self.resolution)
                    && palette_valid
            }
            Some("X13") => {
                self.operation == "relief"
                    && !self.invert
                    && range(self.width_mm, 20.0, 200.0)
                    && range(self.base_mm, 1.0, 10.0)
                    && range(self.relief_mm, 0.4, 3.0)
                    && (32..=96).contains(&self.resolution)
                    && palette_valid
            }
            Some(_) => false,
        };
        matches!(
            self.operation.as_str(),
            "resize"
                | "adjust"
                | "chroma_key"
                | "relief"
                | "texture"
                | "remove_background"
                | "upscale"
        ) && (2..=2048).contains(&self.width)
            && matches!(self.scale_factor, 2 | 4)
            && (self.operation != "texture" || (16..=1024).contains(&self.width))
            && range(self.normal_strength, 0.1, 5.0)
            && template_valid
            && range(self.border_mm, 3.0, 20.0)
            && range(self.mount_hole_diameter_mm, 2.0, 4.0)
            && range(self.enclosure_depth_mm, 0.0, 80.0)
            && range(self.enclosure_wall_mm, 1.2, 5.0)
            && range(self.magnet_diameter_mm, 3.0, 12.0)
            && range(self.magnet_depth_mm, 0.5, 5.0)
            && (1..=4).contains(&self.magnet_count)
            && (self.template_id.as_deref() == Some("X06")
                || (!self.mounting_holes
                    && self.mount_hole_diameter_mm == 2.4
                    && self.enclosure_depth_mm == 0.0
                    && self.enclosure_wall_mm == 2.4))
            && (self.template_id.as_deref() == Some("X06")
                || (self.cable_exit_width_mm == 0.0 && self.cable_exit_height_mm == 0.0))
            && (self.template_id.as_deref() == Some("X06")
                || (self.light_strip_width_mm == 0.0 && self.light_strip_thickness_mm == 0.0))
            && (self.template_id.as_deref() == Some("X06")
                || (self.service_access_width_mm == 0.0 && self.service_access_height_mm == 0.0))
            && (self.template_id.as_deref() == Some("X01")
                || (self.magnet_diameter_mm == 6.0
                    && self.magnet_depth_mm == 1.5
                    && self.magnet_count == 2
                    && self.overlay_text.is_none()
                    && self.overlay_font == "aileron_regular"
                    && self.logo_sha256.is_none()))
            && [self.brightness, self.contrast, self.saturation]
                .iter()
                .all(|v| range(*v, 0.1, 3.0))
            && self.key_color.len() == 7
            && self.key_color.as_bytes()[0] == b'#'
            && self.key_color.as_bytes()[1..]
                .iter()
                .all(u8::is_ascii_hexdigit)
            && range(self.width_mm, 1.0, 500.0)
            && range(self.base_mm, 0.1, 50.0)
            && range(self.relief_mm, 0.1, 50.0)
            && (2..=96).contains(&self.resolution)
    }
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(deny_unknown_fields)]
pub struct LayerMaterials {
    base_color: String,
    top_color: String,
    top_height: f64,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
#[serde(tag = "shape", rename_all = "lowercase", deny_unknown_fields)]
pub enum PrintRecipe {
    Plate {
        width: f64,
        depth: f64,
        height: f64,
        materials: Option<LayerMaterials>,
    },
    Disc {
        diameter: f64,
        height: f64,
        hole_diameter: f64,
        materials: Option<LayerMaterials>,
    },
    Coaster {
        diameter: f64,
        height: f64,
        rim_height: f64,
        rim_width: f64,
        #[serde(default)]
        text: Option<String>,
        #[serde(default = "default_font_id")]
        font: String,
        #[serde(default = "default_text_height")]
        text_height: f64,
        #[serde(default = "raised_text_style")]
        text_style: String,
        #[serde(default)]
        image_sha256: Option<String>,
        #[serde(default = "default_art_relief")]
        art_relief: f64,
    },
    Token {
        diameter: f64,
        height: f64,
        rim_height: f64,
        rim_width: f64,
        #[serde(default)]
        text: Option<String>,
        #[serde(default = "default_font_id")]
        font: String,
        #[serde(default = "default_text_height")]
        text_height: f64,
        #[serde(default = "raised_text_style")]
        text_style: String,
        #[serde(default)]
        image_sha256: Option<String>,
        #[serde(default = "default_art_relief")]
        art_relief: f64,
    },
    #[serde(rename = "phone_stand")]
    PhoneStand {
        width: f64,
        depth: f64,
        height: f64,
        slot: f64,
        base: f64,
        wall: f64,
        lip: f64,
        tilt: f64,
        #[serde(default)]
        device_width: Option<f64>,
        #[serde(default)]
        device_thickness: Option<f64>,
        #[serde(default = "default_phone_fit_clearance")]
        fit_clearance: f64,
        #[serde(default)]
        cable_channel_width: Option<f64>,
    },
    Nameplate {
        text: String,
        width: f64,
        depth: f64,
        base: f64,
        relief: f64,
        #[serde(default = "default_font_id")]
        font: String,
        #[serde(default)]
        recessed: bool,
    },
    Keychain {
        width: f64,
        depth: f64,
        height: f64,
        hole_diameter: f64,
        edge: f64,
        #[serde(default)]
        text: Option<String>,
        #[serde(default = "default_font_id")]
        font: String,
        #[serde(default = "default_text_height")]
        text_height: f64,
        #[serde(default = "raised_text_style")]
        text_style: String,
        #[serde(default)]
        image_sha256: Option<String>,
        #[serde(default = "default_art_relief")]
        art_relief: f64,
    },
    #[serde(rename = "text_3d")]
    Text3d {
        text: String,
        width: f64,
        depth: f64,
        base: f64,
        relief: f64,
        #[serde(default = "default_font_id")]
        font: String,
    },
    #[serde(rename = "multicolor_sign")]
    MulticolorSign {
        text: String,
        width: f64,
        depth: f64,
        base: f64,
        relief: f64,
        base_color: String,
        text_color: String,
        #[serde(default = "default_font_id")]
        font: String,
    },
    Trophy {
        #[serde(default = "default_trophy_base_diameter")]
        base_diameter: f64,
        #[serde(default = "default_trophy_base_height")]
        base_height: f64,
        #[serde(default = "default_trophy_stem_diameter")]
        stem_diameter: f64,
        #[serde(default = "default_trophy_stem_height")]
        stem_height: f64,
        #[serde(default = "default_trophy_cup_diameter")]
        cup_diameter: f64,
        #[serde(default = "default_trophy_cup_height")]
        cup_height: f64,
        #[serde(default = "default_trophy_wall_thickness")]
        wall_thickness: f64,
        #[serde(default)]
        handles: bool,
        #[serde(default = "default_trophy_handle_projection")]
        handle_projection: f64,
        #[serde(default = "default_trophy_handle_tube_diameter")]
        handle_tube_diameter: f64,
        #[serde(default)]
        inscription: String,
        #[serde(default = "default_font_id")]
        inscription_font: String,
        #[serde(default = "raised_text_style")]
        inscription_style: String,
        #[serde(default = "default_trophy_inscription_height")]
        inscription_height: f64,
    },
    Spacer {
        outer_diameter: f64,
        nominal_bore: f64,
        clearance: f64,
        height: f64,
        #[serde(default)]
        flange_diameter: f64,
        #[serde(default = "default_spacer_flange_height")]
        flange_height: f64,
        #[serde(default)]
        profile_svg_sha256: Option<String>,
        #[serde(default)]
        profile_step_sha256: Option<String>,
        #[serde(default = "default_step_profile_axis")]
        profile_step_axis: String,
    },
    #[serde(rename = "decorative_insert")]
    DecorativeInsert {
        opening_width: f64,
        opening_depth: f64,
        clearance: f64,
        base: f64,
        relief: f64,
        pattern: String,
        repeats: u8,
    },
    Gridfinity {
        #[serde(default = "default_grid_cells")]
        cells_x: u8,
        #[serde(default = "default_grid_cells")]
        cells_y: u8,
        #[serde(default = "default_grid_height_units")]
        height_units: u8,
        #[serde(default = "default_grid_clearance")]
        xy_clearance_mm: f64,
        #[serde(default)]
        include_stacking_lip: bool,
        #[serde(default)]
        include_screw_holes: bool,
        #[serde(default = "default_grid_cells")]
        compartments_x: u8,
        #[serde(default = "default_grid_cells")]
        compartments_y: u8,
        #[serde(default = "default_grid_wall")]
        wall_mm: f64,
        #[serde(default = "default_grid_floor")]
        floor_mm: f64,
    },
    #[serde(rename = "dice_tray")]
    DiceTray {
        #[serde(default = "default_dice_tray_width")]
        width: f64,
        #[serde(default = "default_dice_tray_depth")]
        depth: f64,
        #[serde(default = "default_dice_tray_height")]
        height: f64,
        #[serde(default = "default_dice_tray_floor")]
        floor_mm: f64,
        #[serde(default = "default_dice_tray_wall")]
        wall_mm: f64,
        #[serde(default = "default_dice_tray_cells")]
        compartments_x: u8,
        #[serde(default = "default_dice_tray_cells")]
        compartments_y: u8,
        #[serde(default = "default_dice_tray_theme")]
        theme: String,
        #[serde(default)]
        theme_prompt: Option<String>,
        #[serde(default)]
        text: Option<String>,
        #[serde(default = "default_font_id")]
        font: String,
        #[serde(default = "default_text_height")]
        text_height: f64,
        #[serde(default = "raised_text_style")]
        text_style: String,
    },
}

fn default_text_height() -> f64 {
    0.8
}

fn raised_text_style() -> String {
    "raised".into()
}

fn default_art_relief() -> f64 {
    1.0
}

fn default_spacer_flange_height() -> f64 {
    2.0
}

fn default_step_profile_axis() -> String {
    "automatic".into()
}

fn default_phone_fit_clearance() -> f64 {
    0.4
}

fn default_font_id() -> String {
    "aileron_regular".into()
}

fn default_trophy_inscription_height() -> f64 {
    0.6
}

fn default_trophy_base_diameter() -> f64 {
    48.0
}

fn default_trophy_base_height() -> f64 {
    4.0
}

fn default_trophy_stem_diameter() -> f64 {
    9.0
}

fn default_trophy_stem_height() -> f64 {
    24.0
}

fn default_trophy_cup_diameter() -> f64 {
    38.0
}

fn default_trophy_cup_height() -> f64 {
    28.0
}

fn default_trophy_wall_thickness() -> f64 {
    1.6
}

fn default_trophy_handle_projection() -> f64 {
    14.0
}

fn default_trophy_handle_tube_diameter() -> f64 {
    4.0
}

fn default_grid_cells() -> u8 {
    1
}

fn default_grid_height_units() -> u8 {
    3
}

fn default_grid_clearance() -> f64 {
    0.25
}

fn default_grid_wall() -> f64 {
    1.2
}

fn default_grid_floor() -> f64 {
    0.8
}

fn default_dice_tray_width() -> f64 {
    120.0
}

fn default_dice_tray_depth() -> f64 {
    90.0
}

fn default_dice_tray_height() -> f64 {
    16.0
}

fn default_dice_tray_floor() -> f64 {
    2.0
}

fn default_dice_tray_wall() -> f64 {
    2.0
}

fn default_dice_tray_cells() -> u8 {
    2
}

fn default_dice_tray_theme() -> String {
    "plain".into()
}

fn valid_font_id(font: &str) -> bool {
    matches!(
        font,
        "aileron_regular"
            | "ibm_plex_sans_regular"
            | "ibm_plex_sans_medium"
            | "ibm_plex_sans_semibold"
            | "ibm_plex_sans_bold"
    )
}

fn valid_text_characters(text: &str, maximum: usize) -> bool {
    let supported_letter_or_digit = |character: char| {
        character.is_ascii_alphanumeric()
            || (character.is_alphabetic()
                && matches!(
                    u32::from(character),
                    0x00c0..=0x017f
                        | 0x0370..=0x03ff
                        | 0x0400..=0x052f
                        | 0x1f00..=0x1fff
                        | 0x2de0..=0x2dff
                        | 0xa640..=0xa69f
                ))
    };
    let mut characters = text.chars();
    let count = characters.clone().count();
    (1..=maximum).contains(&count)
        && characters.clone().any(supported_letter_or_digit)
        && characters.all(|character| {
            supported_letter_or_digit(character) || matches!(character, ' ' | '.' | '_' | '-')
        })
}

fn valid_multiline_text_characters(text: &str) -> bool {
    let lines: Vec<_> = text.split('\n').collect();
    (1..=4).contains(&lines.len()) && lines.iter().all(|line| valid_text_characters(line, 24))
}

fn valid_dice_tray_theme_prompt(theme: &str, prompt: Option<&str>) -> bool {
    let Some(prompt) = prompt else {
        return matches!(
            theme,
            "plain" | "brick" | "rune" | "panel" | "chevron" | "scales" | "wave" | "rivets"
        );
    };
    if theme != "plain"
        || prompt.trim().is_empty()
        || prompt.chars().count() > 160
        || prompt.chars().any(char::is_control)
    {
        return false;
    }
    let words: Vec<String> = prompt
        .to_lowercase()
        .split(|character: char| !character.is_alphanumeric())
        .filter(|word| !word.is_empty())
        .map(str::to_owned)
        .collect();
    let groups: [(&str, &[&str]); 8] = [
        ("plain", &["plain", "smooth", "unadorned"]),
        ("brick", &["brick", "masonry", "castle", "stonework"]),
        ("rune", &["rune", "runic", "glyph", "sigil"]),
        ("panel", &["panel", "sci-fi", "science fiction", "starship"]),
        ("chevron", &["chevron", "arrow", "zigzag", "v-shaped"]),
        ("scales", &["scale", "scales", "dragon", "reptile", "fish"]),
        ("wave", &["wave", "waves", "ocean", "water", "current"]),
        (
            "rivets",
            &[
                "rivet",
                "rivets",
                "bolt",
                "bolts",
                "industrial",
                "mechanical",
            ],
        ),
    ];
    let matches = groups
        .iter()
        .filter(|(_, terms)| {
            terms.iter().any(|term| {
                let term_words: Vec<_> = term
                    .split(|character: char| !character.is_alphanumeric())
                    .filter(|word| !word.is_empty())
                    .collect();
                words.windows(term_words.len()).any(|window| {
                    window
                        .iter()
                        .map(String::as_str)
                        .eq(term_words.iter().copied())
                })
            })
        })
        .count();
    matches == 1
}

fn valid_color(color: &str) -> bool {
    color.len() == 7
        && color.as_bytes()[0] == b'#'
        && color.as_bytes()[1..].iter().all(u8::is_ascii_hexdigit)
}

fn valid_print_text(text: &Option<String>, font: &str, height: f64, style: &str) -> bool {
    match text {
        None => font == "aileron_regular" && height == 0.8 && style == "raised",
        Some(value) => {
            valid_font_id(font)
                && valid_text_characters(value, 24)
                && height.is_finite()
                && (0.4..=2.0).contains(&height)
                && matches!(style, "raised" | "recessed")
        }
    }
}

impl PrintRecipe {
    fn valid(self) -> bool {
        let dimension = |v: f64| v.is_finite() && v > 0.0 && v <= 500.0;
        let height = |v: f64| v.is_finite() && v > 0.0 && v <= 100.0;
        let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
        let layers = |m: Option<LayerMaterials>, h: f64| {
            m.is_none_or(|m| {
                let color = |c: &str| {
                    c.len() == 7
                        && c.as_bytes()[0] == b'#'
                        && c.as_bytes()[1..].iter().all(u8::is_ascii_hexdigit)
                };
                color(&m.base_color)
                    && color(&m.top_color)
                    && !m.base_color.eq_ignore_ascii_case(&m.top_color)
                    && height(m.top_height)
                    && m.top_height < h
            })
        };
        match self {
            Self::Plate {
                width,
                depth,
                height: h,
                materials,
            } => dimension(width) && dimension(depth) && height(h) && layers(materials, h),
            Self::Disc {
                diameter,
                height: h,
                hole_diameter,
                materials,
            } => {
                dimension(diameter)
                    && height(h)
                    && hole_diameter.is_finite()
                    && hole_diameter >= 0.0
                    && hole_diameter < diameter
                    && layers(materials, h)
            }
            Self::Coaster {
                diameter,
                height: h,
                rim_height,
                rim_width,
                text,
                font,
                text_height,
                text_style,
                image_sha256,
                art_relief,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                range(diameter, 50.0, 150.0)
                    && range(h, 2.0, 8.0)
                    && range(rim_height, 0.0, 3.0)
                    && range(rim_width, 1.0, 12.0)
                    && h + rim_height <= 10.0
                    && valid_print_text(&text, &font, text_height, &text_style)
                    && image_sha256.as_deref().is_none_or(valid_digest)
                    && if image_sha256.is_some() {
                        range(art_relief, 0.4, 2.0)
                    } else {
                        art_relief == 1.0
                    }
            }
            Self::Token {
                diameter,
                height: h,
                rim_height,
                rim_width,
                text,
                font,
                text_height,
                text_style,
                image_sha256,
                art_relief,
            } => {
                range(diameter, 20.0, 100.0)
                    && range(h, 2.0, 6.0)
                    && range(rim_height, 0.3, 2.0)
                    && range(rim_width, 0.8, 6.0)
                    && h + rim_height <= 8.0
                    && valid_print_text(&text, &font, text_height, &text_style)
                    && image_sha256.as_deref().is_none_or(valid_digest)
                    && !(image_sha256.is_some() && text.is_some())
                    && if image_sha256.is_some() {
                        range(art_relief, 0.4, 2.0)
                    } else {
                        art_relief == 1.0
                    }
            }
            Self::PhoneStand {
                width,
                depth,
                height: h,
                slot,
                base,
                wall,
                lip,
                tilt,
                device_width,
                device_thickness,
                fit_clearance,
                cable_channel_width,
            } => {
                dimension(width)
                    && dimension(depth)
                    && height(h)
                    && dimension(slot)
                    && height(base)
                    && height(wall)
                    && height(lip)
                    && base < lip
                    && lip < h
                    && tilt.is_finite()
                    && (0.0..=30.0).contains(&tilt)
                    && match (device_width, device_thickness) {
                        (None, None) => range(fit_clearance, 0.0, 2.0),
                        (Some(device_width), Some(device_thickness)) => {
                            dimension(device_width)
                                && range(device_thickness, f64::MIN_POSITIVE, 40.0)
                                && range(fit_clearance, 0.0, 2.0)
                                && device_width + 2.0 * fit_clearance <= width
                                && device_thickness + 2.0 * fit_clearance <= slot
                        }
                        _ => false,
                    }
                    && cable_channel_width.is_none_or(|channel_width| {
                        range(channel_width, 6.0, 24.0)
                            && channel_width <= width - 10.0
                            && lip - base >= 3.0
                    })
                    && wall * 2.0 + slot + (h - base) * tilt.to_radians().tan() < depth
            }
            Self::Nameplate {
                text,
                width,
                depth,
                base,
                relief,
                font,
                ..
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                valid_font_id(&font)
                    && valid_multiline_text_characters(&text)
                    && range(width, 10.0, 300.0)
                    && range(depth, 8.0, 150.0)
                    && range(base, 0.8, 20.0)
                    && range(relief, 0.4, 10.0)
            }
            Self::Text3d {
                text,
                width,
                depth,
                base,
                relief,
                font,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                valid_font_id(&font)
                    && valid_multiline_text_characters(&text)
                    && range(width, 10.0, 300.0)
                    && range(depth, 8.0, 150.0)
                    && range(base, 0.8, 20.0)
                    && range(relief, 0.4, 10.0)
            }
            Self::MulticolorSign {
                text,
                width,
                depth,
                base,
                relief,
                base_color,
                text_color,
                font,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                valid_font_id(&font)
                    && valid_multiline_text_characters(&text)
                    && range(width, 30.0, 300.0)
                    && range(depth, 15.0, 150.0)
                    && range(base, 0.8, 10.0)
                    && range(relief, 0.4, 3.0)
                    && valid_color(&base_color)
                    && valid_color(&text_color)
                    && !base_color.eq_ignore_ascii_case(&text_color)
            }
            Self::Trophy {
                base_diameter,
                base_height,
                stem_diameter,
                stem_height,
                cup_diameter,
                cup_height,
                wall_thickness,
                handles: _,
                handle_projection,
                handle_tube_diameter,
                inscription,
                inscription_font,
                inscription_style,
                inscription_height,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                let inscription_valid = if inscription.is_empty() {
                    inscription_font == "aileron_regular"
                        && inscription_style == "raised"
                        && inscription_height == 0.6
                } else {
                    valid_font_id(&inscription_font)
                        && valid_multiline_text_characters(&inscription)
                        && matches!(inscription_style.as_str(), "raised" | "recessed")
                        && range(inscription_height, 0.4, 1.0)
                        && base_diameter >= 44.0
                };
                range(base_diameter, 30.0, 80.0)
                    && range(base_height, 2.0, 8.0)
                    && range(stem_diameter, 5.0, 18.0)
                    && range(stem_height, 8.0, 50.0)
                    && range(cup_diameter, 24.0, 100.0)
                    && range(cup_height, 12.0, 60.0)
                    && range(wall_thickness, 1.0, 4.0)
                    && range(handle_projection, 8.0, 24.0)
                    && range(handle_tube_diameter, 3.0, 6.0)
                    && stem_diameter + 2.0 * wall_thickness < base_diameter.min(cup_diameter)
                    && cup_height > 3.0 * wall_thickness
                    && base_height + stem_height + cup_height <= 120.0
                    && inscription_valid
            }
            Self::Keychain {
                width,
                depth,
                height,
                hole_diameter,
                edge,
                text,
                font,
                text_height,
                text_style,
                image_sha256,
                art_relief,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                range(width, 15.0, 150.0)
                    && range(depth, 8.0, 80.0)
                    && range(height, 1.0, 15.0)
                    && range(hole_diameter, 2.0, 12.0)
                    && range(edge, 0.8, 10.0)
                    && hole_diameter + 2.0 * edge < depth
                    && hole_diameter + 2.0 * edge < width
                    && valid_print_text(&text, &font, text_height, &text_style)
                    && image_sha256.as_deref().is_none_or(valid_digest)
                    && if image_sha256.is_some() {
                        text.is_none()
                            && range(art_relief, 0.4, 2.0)
                            && width - (hole_diameter + 2.0 * edge + 4.0) >= 8.0
                            && depth - 2.0 * (edge + 2.0) >= 5.0
                    } else {
                        art_relief == 1.0
                    }
            }
            Self::Spacer {
                outer_diameter,
                nominal_bore,
                clearance,
                height,
                flange_diameter,
                flange_height,
                profile_svg_sha256,
                profile_step_sha256,
                profile_step_axis,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                let bore = nominal_bore + clearance;
                range(outer_diameter, 4.0, 150.0)
                    && range(nominal_bore, 1.0, 100.0)
                    && range(clearance, -0.2, 1.5)
                    && range(height, 1.0, 100.0)
                    && range(flange_diameter, 0.0, 200.0)
                    && range(flange_height, 0.8, 10.0)
                    && bore >= 1.0
                    && (outer_diameter - bore) / 2.0 >= 0.8
                    && (flange_diameter == 0.0
                        || (flange_diameter >= outer_diameter + 2.0
                            && (flange_diameter - bore) / 2.0 >= 1.0))
                    && profile_svg_sha256.as_deref().is_none_or(valid_digest)
                    && profile_step_sha256.as_deref().is_none_or(valid_digest)
                    && matches!(profile_step_axis.as_str(), "automatic" | "x" | "y" | "z")
                    && !(profile_svg_sha256.is_some() && profile_step_sha256.is_some())
                    && ((profile_svg_sha256.is_none() && profile_step_sha256.is_none())
                        || flange_diameter == 0.0)
            }
            Self::DecorativeInsert {
                opening_width,
                opening_depth,
                clearance,
                base,
                relief,
                pattern,
                repeats,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                range(opening_width, 10.0, 300.0)
                    && range(opening_depth, 10.0, 300.0)
                    && range(clearance, 0.1, 2.0)
                    && range(base, 1.0, 20.0)
                    && range(relief, 0.4, 5.0)
                    && matches!(pattern.as_str(), "diamond" | "ribs")
                    && (2..=10).contains(&repeats)
            }
            Self::Gridfinity {
                cells_x,
                cells_y,
                height_units,
                xy_clearance_mm,
                include_stacking_lip: _,
                include_screw_holes: _,
                compartments_x,
                compartments_y,
                wall_mm,
                floor_mm,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                let width = cells_x as f64 * 42.0 - 0.5;
                let depth = cells_y as f64 * 42.0 - 0.5;
                (1..=3).contains(&cells_x)
                    && (1..=3).contains(&cells_y)
                    && cells_x * cells_y <= 9
                    && (2..=8).contains(&height_units)
                    && range(xy_clearance_mm, 0.1, 0.5)
                    && (1..=3).contains(&compartments_x)
                    && (1..=3).contains(&compartments_y)
                    && compartments_x <= cells_x
                    && compartments_y <= cells_y
                    && range(wall_mm, 1.0, 3.0)
                    && range(floor_mm, 0.8, 3.0)
                    && width > (compartments_x as f64 + 1.0) * wall_mm
                    && depth > (compartments_y as f64 + 1.0) * wall_mm
                    && floor_mm < height_units as f64 * 7.0
            }
            Self::DiceTray {
                width,
                depth,
                height: tray_height,
                floor_mm,
                wall_mm,
                compartments_x,
                compartments_y,
                theme,
                theme_prompt,
                text,
                font,
                text_height,
                text_style,
            } => {
                let range = |v: f64, min: f64, max: f64| v.is_finite() && (min..=max).contains(&v);
                let cell_width =
                    (width - 2.0 * wall_mm - compartments_x.saturating_sub(1) as f64 * wall_mm)
                        / compartments_x.max(1) as f64;
                let cell_depth =
                    (depth - 2.0 * wall_mm - compartments_y.saturating_sub(1) as f64 * wall_mm)
                        / compartments_y.max(1) as f64;
                let text_valid = if text.is_none() {
                    font == "aileron_regular" && text_height == 0.8 && text_style == "raised"
                } else {
                    valid_font_id(&font)
                        && text.as_deref().is_some_and(valid_multiline_text_characters)
                        && range(text_height, 0.4, 1.5)
                        && matches!(text_style.as_str(), "raised" | "recessed")
                        && compartments_x == 1
                        && compartments_y == 1
                        && cell_width >= 28.0
                        && cell_depth >= 24.0
                        && (text_style != "recessed" || floor_mm - text_height >= 0.8)
                };
                range(width, 60.0, 240.0)
                    && range(depth, 60.0, 240.0)
                    && range(tray_height, 8.0, 35.0)
                    && range(floor_mm, 1.2, 6.0)
                    && range(wall_mm, 1.2, 6.0)
                    && (1..=4).contains(&compartments_x)
                    && (1..=4).contains(&compartments_y)
                    && valid_dice_tray_theme_prompt(&theme, theme_prompt.as_deref())
                    && tray_height - floor_mm >= 4.0
                    && cell_width >= 20.0
                    && cell_depth >= 20.0
                    && text_valid
            }
        }
    }
}

fn client(token: &str) -> Result<Client, String> {
    if token.len() < 32 || token.len() > 512 || token.chars().any(char::is_control) {
        return Err("Enter a valid Studio service token".into());
    }
    Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .timeout(Duration::from_secs(60))
        .build()
        .map_err(|_| "Could not initialize the Studio connection".into())
}

fn response_json(response: reqwest::blocking::Response) -> Result<Value, String> {
    if !response.status().is_success() {
        return Err(format!(
            "Studio service returned HTTP {}",
            response.status().as_u16()
        ));
    }
    let mut body = Vec::new();
    response
        .take(1024 * 1024 + 1)
        .read_to_end(&mut body)
        .map_err(|_| "Could not read Studio response".to_string())?;
    if body.len() > 1024 * 1024 {
        return Err("Studio response exceeds the size limit".into());
    }
    serde_json::from_slice(&body).map_err(|_| "Invalid Studio response".into())
}

fn send_error(_: reqwest::Error) -> String {
    "Could not reach the local Studio service".into()
}

fn valid_id(id: &str) -> bool {
    id.len() == 32
        && id
            .bytes()
            .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
}

fn valid_workflow_step_id(id: &str) -> bool {
    let mut bytes = id.bytes();
    bytes.next().is_some_and(|first| first.is_ascii_lowercase())
        && id.len() <= 32
        && bytes.all(|value| value.is_ascii_lowercase() || value.is_ascii_digit() || value == b'_')
}

fn valid_digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
}

fn valid_checkpoint(value: &str) -> bool {
    value.len() >= 13
        && value.len() <= 128
        && value.ends_with(".safetensors")
        && value.as_bytes()[0].is_ascii_alphanumeric()
        && value
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b" ._-".contains(&c))
}

fn print_format(value: Option<String>) -> Result<&'static str, String> {
    match value.as_deref().unwrap_or("stl") {
        "stl" => Ok("stl"),
        "3mf" => Ok("3mf"),
        _ => Err("Unsupported print format".into()),
    }
}

fn write_new_model(path: &Path, bytes: &[u8], format: &str) -> Result<(), String> {
    if !path.is_absolute()
        || !path
            .extension()
            .is_some_and(|v| v.eq_ignore_ascii_case(format))
    {
        return Err(format!("Choose an absolute {format} destination"));
    }
    for parent in path
        .parent()
        .ok_or("Missing destination folder")?
        .ancestors()
    {
        let meta = fs::symlink_metadata(parent).map_err(db_err)?;
        if !meta.is_dir() || meta.file_type().is_symlink() {
            return Err("Unsafe destination folder".into());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if meta.file_attributes() & 0x400 != 0 {
                return Err("Reparse destination folder rejected".into());
            }
        }
    }
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(db_err)?;
    let cleanup = super::file_safety::RemoveOnDrop::new(path.to_path_buf());
    let written = file
        .write_all(bytes)
        .and_then(|_| file.sync_all())
        .map_err(db_err);
    drop(file);
    written?;
    cleanup.disarm();
    Ok(())
}

#[cfg(test)]
fn write_new_stl(path: &Path, bytes: &[u8]) -> Result<(), String> {
    write_new_model(path, bytes, "stl")
}

fn save_result(
    db: &mut Connection,
    path: &Path,
    bytes: &[u8],
    job_id: &str,
    digest: &str,
    source_hash: &str,
    import: bool,
    format: &str,
) -> Result<Option<i64>, String> {
    if !import {
        write_new_model(path, bytes, format)?;
        return Ok(None);
    }
    let parent = path
        .parent()
        .ok_or("Missing destination folder")?
        .canonicalize()
        .map_err(db_err)?;
    let filename = path.file_name().ok_or("Missing destination filename")?;
    let canonical = parent.join(filename);
    let canonical_text = canonical.to_str().ok_or("Unsupported destination path")?;
    let tx = db.transaction().map_err(db_err)?;
    let linked: bool = tx.query_row("SELECT EXISTS(SELECT 1 FROM studio_runs WHERE job_id=?1 AND source_sha256=?2 AND (source_asset_id IS NOT NULL OR operation IN ('image_to_3d','photo_bust','text_to_3d','create_print','image_relief','svg_extrude','cookie_cutter','raster_stencil')) AND operation IN ('transform_stl','workflow','image_to_3d','photo_bust','text_to_3d','smooth_stl','fill_triangle_holes','cluster_stl','orient_stl','compress_glb_batch','stl_to_obj','obj_to_stl','stl_to_ply','ply_to_stl','obj_to_ply','ply_to_obj','simplify_stl','create_print','image_relief','svg_extrude','cookie_cutter','raster_stencil'))", params![job_id,source_hash], |r| r.get(0)).map_err(db_err)?;
    if !linked {
        return Err("This job has no linked source".into());
    }
    let mut statement = tx.prepare("SELECT id,path,include_subfolders FROM sources WHERE enabled=1 ORDER BY length(path) DESC").map_err(db_err)?;
    let sources = statement
        .query_map([], |r| {
            Ok((
                r.get::<_, i64>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, bool>(2)?,
            ))
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    drop(statement);
    let source = sources
        .into_iter()
        .find_map(|(id, root, recursive)| {
            let root = Path::new(&root).canonicalize().ok()?;
            (parent == root || (recursive && parent.starts_with(&root))).then_some(id)
        })
        .ok_or(
            "Choose a destination inside an enabled library source with matching folder scope",
        )?;
    let exists: bool = tx
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM file_locations WHERE path=?1)",
            [canonical_text],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if exists {
        return Err("Destination is already cataloged".into());
    }
    write_new_model(path, bytes, format)?;
    let registration = (|| -> Result<i64, String> {
        let meta = fs::metadata(path).map_err(db_err)?;
        let modified = meta
            .modified()
            .ok()
            .map(|v| chrono::DateTime::<chrono::Utc>::from(v).to_rfc3339());
        let name = filename.to_str().ok_or("Unsupported filename")?;
        tx.execute("INSERT INTO assets(display_name) VALUES(?1)", [name])
            .map_err(db_err)?;
        let asset = tx.last_insert_rowid();
        tx.execute("INSERT INTO file_locations(asset_id,source_id,path,size_bytes,modified_at,format,sha256,available,seen_job) VALUES(?1,?2,?3,?4,?5,?7,?6,1,(SELECT id FROM scan_jobs WHERE source_id=?2 AND status IN ('running','cancelling') ORDER BY id DESC LIMIT 1))",
            params![asset,source,canonical_text,meta.len() as i64,modified,digest,format]).map_err(db_err)?;
        tx.execute(
            "INSERT INTO studio_derivations(derived_asset_id,job_id,sha256) VALUES(?1,?2,?3)",
            params![asset, job_id, digest],
        )
        .map_err(db_err)?;
        Ok(asset)
    })();
    let asset = registration.map_err(|e| {
        format!("STL saved but catalog import failed. Scan the source to add it. {e}")
    })?;
    tx.commit().map_err(|e| {
        format!("STL saved but catalog import failed. Scan the source to add it. {e}")
    })?;
    Ok(Some(asset))
}

#[tauri::command]
pub async fn studio_status(
    token: String,
    list_jobs: bool,
    offset: Option<u32>,
) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let endpoint = if list_jobs {
            format!(
                "jobs?limit=25&offset={}",
                offset.unwrap_or(0).min(1_000_000)
            )
        } else {
            "health".to_string()
        };
        response_json(
            client
                .get(format!("{BASE}/{endpoint}"))
                .bearer_auth(token)
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn studio_templates(token: String) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        response_json(
            client
                .get(format!("{BASE}/templates"))
                .bearer_auth(token)
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn studio_recipes(
    token: String,
    action: String,
    recipe_id: Option<String>,
    version: Option<u8>,
    document: Option<Value>,
) -> Result<Value, String> {
    let endpoint = match action.as_str() {
        "list" if recipe_id.is_none() => "recipes".to_string(),
        "create" if recipe_id.is_none() => "recipes".to_string(),
        "get" | "version" => {
            let id = recipe_id
                .filter(|id| valid_id(id))
                .ok_or("Invalid recipe ID")?;
            if action == "version" {
                format!("recipes/{id}/versions")
            } else if let Some(v) = version {
                if !(1..=32).contains(&v) {
                    return Err("Invalid recipe version".into());
                }
                format!("recipes/{id}?version={v}")
            } else {
                format!("recipes/{id}")
            }
        }
        _ => return Err("Invalid recipe action".into()),
    };
    if matches!(action.as_str(), "create" | "version")
        && !document
            .as_ref()
            .is_some_and(|v| v.is_object() && v.to_string().len() <= 32768)
    {
        return Err("Invalid recipe document".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let request = if matches!(action.as_str(), "create" | "version") {
            client.post(format!("{BASE}/{endpoint}")).json(&document)
        } else {
            client.get(format!("{BASE}/{endpoint}"))
        };
        response_json(request.bearer_auth(token).send().map_err(send_error)?)
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn studio_schedules(
    token: String,
    action: String,
    schedule_id: Option<String>,
    asset_id: Option<i64>,
    steps: Option<Value>,
    interval_seconds: Option<u32>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if action == "create" {
        let asset = asset_id.ok_or("Choose a source model")?;
        let steps = steps
            .filter(|v| {
                v.as_array().is_some_and(|a| (1..=16).contains(&a.len()))
                    && v.to_string().len() <= 32768
            })
            .ok_or("Invalid workflow steps")?;
        let interval = interval_seconds
            .filter(|v| (60..=86400).contains(v))
            .ok_or("Invalid interval")?;
        let path = preview::model_path(asset, &db)?;
        if !path.to_ascii_lowercase().ends_with(".stl") {
            return Err("Schedules require standalone binary STL models".into());
        }
        let parameters = json!({"steps":steps,"interval_seconds":interval}).to_string();
        let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
            let client = client(&token)?;
            let bytes = preview::read_preview(&path)?;
            let hash = format!("{:x}", Sha256::digest(&bytes));
            response_json(
                client
                    .put(format!("{BASE}/artifacts/{hash}"))
                    .bearer_auth(&token)
                    .body(bytes)
                    .send()
                    .map_err(send_error)?,
            )?;
            let result = response_json(
                client
                    .post(format!("{BASE}/schedules"))
                    .bearer_auth(token)
                    .json(&json!({"sha256":hash,"steps":steps,"interval_seconds":interval}))
                    .send()
                    .map_err(send_error)?,
            )?;
            Ok::<_, String>((result, hash))
        })
        .await
        .map_err(db_err)??;
        let id = result["id"]
            .as_str()
            .filter(|s| valid_id(s))
            .ok_or("Invalid schedule ID")?;
        db.0.lock().map_err(db_err)?.execute(
            "INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,'workflow',?4)",
            params![id,asset,hash,parameters]).map_err(db_err)?;
        return Ok(result);
    }
    let endpoint = match action.as_str() {
        "list" if schedule_id.is_none() => "schedules".to_string(),
        "pause" | "resume" | "delete" => {
            let id = schedule_id
                .filter(|s| valid_id(s))
                .ok_or("Invalid schedule ID")?;
            format!("schedules/{id}/{action}")
        }
        _ => return Err("Invalid schedule action".into()),
    };
    tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let request = if action == "list" {
            client.get(format!("{BASE}/{endpoint}"))
        } else {
            client.post(format!("{BASE}/{endpoint}"))
        };
        response_json(request.bearer_auth(token).send().map_err(send_error)?)
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn studio_job_action(
    token: String,
    job_id: String,
    action: String,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !valid_id(&job_id) || !matches!(action.as_str(), "cancel" | "retry" | "resume") {
        return Err("Invalid Studio job action".into());
    }
    let retry = action == "retry";
    let old_id = job_id.clone();
    let result = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        response_json(
            client
                .post(format!("{BASE}/jobs/{job_id}/{action}"))
                .bearer_auth(token)
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)??;
    if retry {
        let new_id = result["id"]
            .as_str()
            .filter(|id| valid_id(id))
            .ok_or("Invalid Studio job response")?;
        db.0.lock().map_err(db_err)?.execute(
            "INSERT OR IGNORE INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) SELECT ?1,source_asset_id,source_sha256,operation,parameters FROM studio_runs WHERE job_id=?2",
            params![new_id,old_id]).map_err(db_err)?;
    }
    Ok(result)
}

fn studio_job_contains_workflow_stl_artifact(job: &Value, digest: &str) -> bool {
    job["request"]["operation"] == "workflow"
        && job["result"]["steps"].as_array().is_some_and(|steps| {
            steps.iter().any(|step| {
                let result = &step["result"];
                let direct_output = result["sha256"].as_str() == Some(digest)
                    && result["format"].as_str().unwrap_or("stl") == "stl";
                let lod_output = step["operation"] == "generate_lods"
                    && result["lods"]
                        .as_array()
                        .is_some_and(|levels| levels.iter().any(|level| level["sha256"] == digest));
                direct_output || lod_output
            })
        })
}

#[tauri::command]
pub async fn studio_export(
    token: String,
    job_id: String,
    destination: String,
    import: bool,
    intermediate: Option<bool>,
    artifact_sha256: Option<String>,
    db: State<'_, Database>,
) -> Result<Option<i64>, String> {
    if !valid_id(&job_id) {
        return Err("Invalid Studio job ID".into());
    }
    let id = job_id.clone();
    let (bytes, digest, source_hash, format, schedule_id) =
        tauri::async_runtime::spawn_blocking(move || {
            let client = client(&token)?;
            let job = response_json(
                client
                    .get(format!("{BASE}/jobs/{job_id}"))
                    .bearer_auth(&token)
                    .send()
                    .map_err(send_error)?,
            )?;
            if job["status"] != "completed" {
                return Err("Only completed jobs can be exported".into());
            }
            let source_hash = job["request"]["sha256"]
                .as_str()
                .filter(|s| valid_digest(s))
                .ok_or("Invalid Studio source checksum")?
                .to_string();
            let intermediate = intermediate.unwrap_or(false);
            if intermediate
                && (job["request"]["operation"] != "text_to_3d" || artifact_sha256.is_some())
            {
                return Err("This job has no intermediate image".into());
            }
            let digest = if let Some(requested) = artifact_sha256.as_deref() {
                if !valid_digest(requested)
                    || !studio_job_contains_workflow_stl_artifact(&job, requested)
                {
                    return Err(
                        "The requested intermediate STL does not belong to this completed workflow"
                            .into(),
                    );
                }
                requested
            } else {
                job["result"][if intermediate {
                    "intermediate_image_sha256"
                } else {
                    "sha256"
                }]
                .as_str()
                .filter(|s| valid_digest(s))
                .ok_or("This job has no exportable model")?
            };
            let response = client
                .get(format!("{BASE}/artifacts/{digest}"))
                .bearer_auth(token)
                .send()
                .map_err(send_error)?;
            if !response.status().is_success() {
                return Err("Could not download Studio artifact".into());
            }
            let mut bytes = Vec::new();
            response
                .take(64 * 1024 * 1024 + 1)
                .read_to_end(&mut bytes)
                .map_err(db_err)?;
            if bytes.len() > 64 * 1024 * 1024 || format!("{:x}", Sha256::digest(&bytes)) != digest {
                return Err("Studio artifact checksum or size is invalid".into());
            }
            let format = if intermediate {
                "png"
            } else if artifact_sha256.is_some() {
                "stl"
            } else if matches!(
                job["request"]["operation"].as_str(),
                Some("image_to_3d" | "text_to_3d")
            ) {
                "glb"
            } else if matches!(
                job["request"]["operation"].as_str(),
                Some("text_to_image" | "image_inpaint" | "image_transform")
            ) {
                "png"
            } else if job["request"]["operation"] == "image_edit" {
                if job["result"]["format"] == "zip" {
                    "zip"
                } else {
                    "png"
                }
            } else if job["result"]["format"] == "zip" {
                "zip"
            } else if job["result"]["format"] == "3mf" {
                "3mf"
            } else if job["result"]["format"] == "obj" {
                "obj"
            } else if job["result"]["format"] == "ply" {
                "ply"
            } else if job["request"]["operation"] == "raster_vectorize"
                && job["result"]["format"] == "svg"
            {
                "svg"
            } else {
                "stl"
            };
            if format == "glb" && (bytes.len() < 12 || &bytes[..4] != b"glTF") {
                return Err("Invalid generated GLB".into());
            }
            if matches!(format, "3mf" | "zip") && !bytes.starts_with(b"PK\x03\x04") {
                return Err("Invalid generated package".into());
            }
            if format == "png" && !bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
                return Err("Invalid generated PNG".into());
            }
            if format == "obj"
                && !bytes.starts_with(b"# Meshory OBJ export from validated binary STL\n")
            {
                return Err("Invalid generated OBJ".into());
            }
            if format == "ply" && !bytes.starts_with(b"ply\nformat binary_little_endian 1.0\n") {
                return Err("Invalid generated PLY".into());
            }
            if format == "svg" && !(bytes.starts_with(b"<?xml") || bytes.starts_with(b"<svg")) {
                return Err("Invalid generated SVG".into());
            }
            let schedule_id = if job["request"]["operation"] == "workflow" {
                job["schedule_id"]
                    .as_str()
                    .filter(|s| valid_id(s))
                    .map(str::to_owned)
            } else {
                None
            };
            Ok::<_, String>((bytes, digest.to_string(), source_hash, format, schedule_id))
        })
        .await
        .map_err(db_err)??;
    if import && matches!(format, "png" | "zip" | "svg") {
        return Err(
            "Image, vector and texture outputs can be saved as files. Model import requires a mesh"
                .into(),
        );
    }
    let mut connection = db.0.lock().map_err(db_err)?;
    if let Some(schedule) = schedule_id {
        connection.execute(
            "INSERT OR IGNORE INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) SELECT ?1,source_asset_id,source_sha256,operation,parameters FROM studio_runs WHERE job_id=?2 AND source_sha256=?3 AND operation='workflow'",
            params![id,schedule,source_hash]).map_err(db_err)?;
    }
    save_result(
        &mut connection,
        Path::new(&destination),
        &bytes,
        &id,
        &digest,
        &source_hash,
        import,
        format,
    )
}

#[tauri::command]
pub async fn studio_generate_text(
    token: String,
    mut recipe: TextImageRecipe,
    checkpoint: String,
    style_profile: Option<GenerationStyleProfile>,
    mesh: Option<TextMeshSettings>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !recipe.valid()
        || !valid_checkpoint(&checkpoint)
        || style_profile
            .as_ref()
            .is_some_and(|profile| !profile.valid())
        || mesh.as_ref().is_some_and(|m| !m.valid())
    {
        return Err("Invalid text generation settings".into());
    }
    if let Some(profile) = &style_profile {
        if !apply_style_profile(&mut recipe, profile) {
            return Err(
                "The style profile makes the combined prompt exceed supported bounds".into(),
            );
        }
    }
    let style_profile_provenance = style_profile.clone();
    let operation = if mesh.is_some() {
        "text_to_3d"
    } else {
        "text_to_image"
    };
    let body = match mesh {
        Some(settings) => {
            json!({"image":recipe,"device":settings.device,"resolution":settings.resolution,"seed":settings.seed,"checkpoint":checkpoint})
        }
        None => json!({"prompt":recipe.prompt,"negative":recipe.negative,"seed":recipe.seed,
            "width":recipe.width,"height":recipe.height,"steps":recipe.steps,"checkpoint":checkpoint}),
    };
    let result = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let route = if operation == "text_to_3d" {
            "text-mesh"
        } else {
            "text-image"
        };
        response_json(
            client
                .post(format!("{BASE}/generation/{route}"))
                .bearer_auth(token)
                .json(&body)
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let hash = result["request"]["sha256"]
        .as_str()
        .filter(|s| valid_digest(s))
        .ok_or("Invalid Studio recipe checksum")?;
    let job_recipe = result["request"]["recipe"]
        .as_object()
        .ok_or("Invalid Studio recipe")?;
    let parameters =
        json!({"recipe":job_recipe,"styleProfile":style_profile_provenance}).to_string();
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,?4)",
        params![job_id,hash,operation,parameters]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_generate(
    token: String,
    image_path: String,
    device: String,
    resolution: u32,
    seed: u32,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !matches!(device.as_str(), "cpu" | "cuda:0" | "cuda:1")
        || !matches!(resolution, 128 | 256)
        || seed > i32::MAX as u32
    {
        return Err("Invalid generation settings".into());
    }
    let path = Path::new(&image_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 64 * 1024 * 1024
        || !path.extension().is_some_and(|v| {
            v.eq_ignore_ascii_case("png")
                || v.eq_ignore_ascii_case("jpg")
                || v.eq_ignore_ascii_case("jpeg")
        })
    {
        return Err("Choose a PNG or JPEG image up to 64 MiB".into());
    }
    let name = path
        .file_name()
        .and_then(|v| v.to_str())
        .ok_or("Invalid image filename")?
        .to_string();
    let parameters = json!({"engine":"triposr","device":device,"resolution":resolution,"seed":seed,"input_name":name}).to_string();
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut bytes = Vec::new();
        fs::File::open(image_path)
            .map_err(db_err)?
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 64 * 1024 * 1024
            || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n") || bytes.starts_with(&[0xff, 0xd8, 0xff]))
        {
            return Err("Invalid PNG or JPEG image".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        let result = response_json(
            client
                .post(format!("{BASE}/generation/triposr"))
                .bearer_auth(token)
                .json(&json!({"sha256":hash,"device":device,"resolution":resolution,"seed":seed}))
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,NULL,?2,'image_to_3d',?3)",
        params![job_id,hash,parameters]).map_err(db_err)?;
    Ok(result)
}

fn photo_bust_template_id(requested: Option<&str>) -> Result<&'static str, String> {
    match requested.unwrap_or("X08") {
        "X08" => Ok("X08"),
        "P22" => Ok("P22"),
        _ => Err("Unsupported photo-generation template".into()),
    }
}

#[tauri::command]
pub async fn studio_generate_photo_bust(
    token: String,
    image_path: String,
    device: String,
    seed: u32,
    width_mm: f64,
    base_width_mm: f64,
    base_height_mm: f64,
    output_format: String,
    template_id: Option<String>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    let template_id = photo_bust_template_id(template_id.as_deref())?;
    let max_base_width_mm = if template_id == "P22" { 100.0 } else { 130.0 };
    if !matches!(device.as_str(), "cpu" | "cuda:0" | "cuda:1")
        || seed > i32::MAX as u32
        || !width_mm.is_finite()
        || !(30.0..=100.0).contains(&width_mm)
        || !base_width_mm.is_finite()
        || !(40.0..=max_base_width_mm).contains(&base_width_mm)
        || base_width_mm < width_mm * 1.05
        || !base_height_mm.is_finite()
        || !(2.0..=10.0).contains(&base_height_mm)
        || !matches!(output_format.as_str(), "stl" | "3mf")
    {
        return Err("Invalid photo-bust settings".into());
    }
    let path = Path::new(&image_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 64 * 1024 * 1024
        || !path.file_name().and_then(|name| name.to_str()).is_some()
        || !path.extension().is_some_and(|value| {
            value.eq_ignore_ascii_case("png")
                || value.eq_ignore_ascii_case("jpg")
                || value.eq_ignore_ascii_case("jpeg")
        })
    {
        return Err("Choose a PNG or JPEG image up to 64 MiB".into());
    }
    let name = path
        .file_name()
        .and_then(|value| value.to_str())
        .ok_or("Invalid image filename")?
        .to_string();
    let parameters = json!({"template":template_id,"engine":"triposr","device":device,"seed":seed,
        "width_mm":width_mm,"base_width_mm":base_width_mm,"base_height_mm":base_height_mm,
        "output_format":output_format,"input_name":name})
    .to_string();
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut bytes = Vec::new();
        fs::File::open(image_path)
            .map_err(db_err)?
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 64 * 1024 * 1024
            || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n") || bytes.starts_with(&[0xff, 0xd8, 0xff]))
        {
            return Err("Invalid PNG or JPEG image".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        let result = response_json(
            client
                .post(format!("{BASE}/print/photo-bust"))
                .bearer_auth(token)
                .json(
                    &json!({"sha256":hash,"device":device,"seed":seed,"width_mm":width_mm,
                "base_width_mm":base_width_mm,"base_height_mm":base_height_mm,
                "output_format":output_format,"template_id":template_id}),
                )
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,NULL,?2,'photo_bust',?3)",
        params![job_id,hash,parameters]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub fn studio_read_svg(svg_path: String) -> Result<String, String> {
    let path = Path::new(&svg_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 256 * 1024
        || !path
            .extension()
            .is_some_and(|value| value.eq_ignore_ascii_case("svg"))
    {
        return Err("Choose an SVG up to 256 KiB".into());
    }
    let mut bytes = Vec::new();
    fs::File::open(path)
        .map_err(db_err)?
        .take(256 * 1024 + 1)
        .read_to_end(&mut bytes)
        .map_err(db_err)?;
    if bytes.len() > 256 * 1024 {
        return Err("SVG exceeds 256 KiB".into());
    }
    String::from_utf8(bytes).map_err(|_| "SVG must be valid UTF-8".into())
}

fn validate_edited_svg_source(source: Option<&str>) -> Result<(), String> {
    if source.is_some_and(|value| value.len() > 256 * 1024) {
        return Err("Edited SVG exceeds 256 KiB".into());
    }
    Ok(())
}

fn validate_t54_stamp_settings(
    composition: &str,
    width_mm: f64,
    relief_height_mm: f64,
    head_thickness_mm: f64,
    handle_height_mm: f64,
) -> Result<(), String> {
    if composition == "stamp" {
        if !width_mm.is_finite()
            || !(10.0..=150.0).contains(&width_mm)
            || !relief_height_mm.is_finite()
            || !(0.2..=2.0).contains(&relief_height_mm)
            || !head_thickness_mm.is_finite()
            || !(3.0..=10.0).contains(&head_thickness_mm)
            || !handle_height_mm.is_finite()
            || !(8.0..=40.0).contains(&handle_height_mm)
        {
            return Err("Stamp width, relief, head and handle are outside supported bounds".into());
        }
    } else if head_thickness_mm != 4.0 || handle_height_mm != 18.0 {
        return Err("Stamp dimensions are only configurable for T54 stamps".into());
    }
    Ok(())
}

fn validate_t54_backed_bridge(composition: &str, bridge_width_mm: f64) -> Result<(), String> {
    if matches!(composition, "plaque" | "stamp") && bridge_width_mm != 0.0 {
        return Err("Island bridges cannot be combined with backed T54 compositions".into());
    }
    Ok(())
}

fn validate_svg_preview_input(source: &str, width_mm: f64) -> Result<(), String> {
    if !width_mm.is_finite() || !(1.0..=500.0).contains(&width_mm) {
        return Err("SVG preview width must be between 1 and 500 mm".into());
    }
    validate_edited_svg_source(Some(source))?;
    if source.is_empty() {
        return Err("SVG preview source cannot be empty".into());
    }
    Ok(())
}

#[tauri::command]
pub async fn studio_preview_svg(
    token: String,
    svg_source: String,
    width_mm: f64,
) -> Result<Value, String> {
    validate_svg_preview_input(&svg_source, width_mm)?;
    tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let bytes = svg_source.into_bytes();
        if bytes.len() > 256 * 1024 {
            return Err("SVG exceeds 256 KiB".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        response_json(
            client
                .post(format!("{BASE}/print/svg/preview"))
                .bearer_auth(token)
                .json(&json!({"sha256":hash,"width_mm":width_mm}))
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn studio_extrude_svg(
    token: String,
    svg_path: String,
    width_mm: f64,
    height_mm: f64,
    bridge_width_mm: f64,
    template_id: Option<String>,
    minimum_feature_width_mm: Option<f64>,
    composition: Option<String>,
    svg_source: Option<String>,
    plaque_base_thickness_mm: Option<f64>,
    stamp_head_thickness_mm: Option<f64>,
    stamp_handle_height_mm: Option<f64>,
    cutter: Option<CutterOptions>,
    output_format: Option<String>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    let format = print_format(output_format)?;
    let template_id = template_id.unwrap_or_else(|| "X12".into());
    let composition = composition.unwrap_or_else(|| "stencil".into());
    let plaque_base_thickness_mm = plaque_base_thickness_mm.unwrap_or(1.6);
    let stamp_head_thickness_mm = stamp_head_thickness_mm.unwrap_or(4.0);
    let stamp_handle_height_mm = stamp_handle_height_mm.unwrap_or(18.0);
    validate_t54_stamp_settings(
        &composition,
        width_mm,
        height_mm,
        stamp_head_thickness_mm,
        stamp_handle_height_mm,
    )?;
    if !matches!(template_id.as_str(), "X12" | "T27" | "T54")
        || !matches!(
            composition.as_str(),
            "stencil" | "keychain" | "plaque" | "stamp"
        )
        || (template_id == "T54"
            && !minimum_feature_width_mm
                .is_some_and(|v| v.is_finite() && (0.2..=10.0).contains(&v)))
        || (template_id != "T54" && minimum_feature_width_mm.is_some())
        || (composition != "stencil" && template_id != "T54")
        || (cutter.is_some() && template_id == "T54")
    {
        return Err("Invalid SVG template or minimum feature width".into());
    }
    if !width_mm.is_finite()
        || !(1.0..=500.0).contains(&width_mm)
        || !height_mm.is_finite()
        || !(0.1..=100.0).contains(&height_mm)
        || !bridge_width_mm.is_finite()
        || !(0.0..=10.0).contains(&bridge_width_mm)
    {
        return Err("Invalid extrusion dimensions".into());
    }
    validate_t54_backed_bridge(&composition, bridge_width_mm)?;
    if composition == "keychain"
        && width_mm < 2.0 * (2.5 + minimum_feature_width_mm.unwrap_or(0.2).max(3.0)) + 2.0
    {
        return Err(
            "T54 keychain width must leave 1 mm clearance around its attachment loop".into(),
        );
    }
    if composition == "plaque"
        && (!(0.8..=5.0).contains(&plaque_base_thickness_mm)
            || !(0.2..=5.0).contains(&height_mm)
            || plaque_base_thickness_mm + height_mm > 10.0)
    {
        return Err("Plaque base and relief heights exceed supported bounds".into());
    }
    if cutter.is_some_and(|c| {
        width_mm > 490.0
            || !(3.0..=50.0).contains(&height_mm)
            || !c.wall_mm.is_finite()
            || !(0.6..=5.0).contains(&c.wall_mm)
            || !c.tip_mm.is_finite()
            || !(0.2..=c.wall_mm).contains(&c.tip_mm)
    }) {
        return Err("Invalid cutter dimensions".into());
    }
    if svg_source.is_none() {
        let path = Path::new(&svg_path);
        let metadata = super::file_safety::regular(path)?;
        if metadata.len() > 256 * 1024
            || !path
                .extension()
                .is_some_and(|v| v.eq_ignore_ascii_case("svg"))
        {
            return Err("Choose an SVG up to 256 KiB".into());
        }
    }
    let requested_template = template_id.clone();
    let requested_composition = composition.clone();
    validate_edited_svg_source(svg_source.as_deref())?;
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let bytes = if let Some(source) = svg_source {
            source.into_bytes()
        } else {
            let mut bytes = Vec::new();
            fs::File::open(svg_path)
                .map_err(db_err)?
                .take(256 * 1024 + 1)
                .read_to_end(&mut bytes)
                .map_err(db_err)?;
            bytes
        };
        if bytes.len() > 256 * 1024 {
            return Err("SVG exceeds 256 KiB".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        let (endpoint, payload) = if let Some(c) = cutter {
            ("print/cookie-cutter", json!({"sha256":hash,"width_mm":width_mm,"height_mm":height_mm,"wall_mm":c.wall_mm,"tip_mm":c.tip_mm}))
        } else { ("print/svg", json!({"sha256":hash,"width_mm":width_mm,"height_mm":height_mm,
                                       "bridge_mm":bridge_width_mm,"template_id":requested_template,
                                       "minimum_feature_width_mm":minimum_feature_width_mm,
                                       "composition":requested_composition,
                                       "plaque_base_thickness_mm":plaque_base_thickness_mm,
                                       "stamp_head_thickness_mm":stamp_head_thickness_mm,
                                       "stamp_handle_height_mm":stamp_handle_height_mm})) };
        let result = response_json(
            client
                .post(format!("{BASE}/{endpoint}?format={format}"))
                .bearer_auth(token)
                .json(&payload)
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let parameters =
        json!({"width_mm":width_mm,"height_mm":height_mm,"bridge_width_mm":bridge_width_mm,
               "template_id":template_id,"minimum_feature_width_mm":minimum_feature_width_mm,
               "composition":composition,"plaque_base_thickness_mm":plaque_base_thickness_mm,
               "stamp_head_thickness_mm":stamp_head_thickness_mm,
               "stamp_handle_height_mm":stamp_handle_height_mm,
               "cutter":cutter,"format":format})
        .to_string();
    let operation = if cutter.is_some() {
        "cookie_cutter"
    } else {
        "svg_extrude"
    };
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,?4)",
        params![job_id,hash,operation,parameters]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_submit_svg_workflow(
    token: String,
    svg_path: String,
    steps: Value,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !steps
        .as_array()
        .is_some_and(|items| (1..=16).contains(&items.len()))
        || steps.to_string().len() > 32768
        || steps
            .as_array()
            .and_then(|items| items.first())
            .and_then(|item| item.get("operation"))
            .and_then(Value::as_str)
            != Some("svg_extrude")
    {
        return Err("Invalid SVG workflow".into());
    }
    let stored_steps = steps.clone();
    let path = Path::new(&svg_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 256 * 1024
        || !path
            .extension()
            .is_some_and(|value| value.eq_ignore_ascii_case("svg"))
    {
        return Err("Choose an SVG up to 256 KiB".into());
    }
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut bytes = Vec::new();
        fs::File::open(svg_path)
            .map_err(db_err)?
            .take(256 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 256 * 1024 {
            return Err("SVG exceeds 256 KiB".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        let result = response_json(
            client
                .post(format!("{BASE}/workflows/run"))
                .bearer_auth(token)
                .json(&json!({"sha256":hash,"steps":steps}))
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,NULL,?2,'workflow',?3)",
        params![job_id,hash,json!({"steps":stored_steps,"source":"svg"}).to_string()]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_rerun_workflow_step(
    token: String,
    job_id: String,
    step_id: String,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !valid_id(&job_id) || !valid_workflow_step_id(&step_id) {
        return Err("Invalid workflow step reference".into());
    }
    let parent_job_id = job_id.clone();
    let requested_step_id = step_id.clone();
    let result = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        response_json(
            client
                .post(format!("{BASE}/workflows/{job_id}/steps/{step_id}/rerun"))
                .bearer_auth(token)
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)??;
    let rerun_job_id = result["id"]
        .as_str()
        .filter(|value| valid_id(value))
        .ok_or("Invalid Studio rerun job response")?;
    let input_sha256 = result["request"]["sha256"]
        .as_str()
        .filter(|value| valid_digest(value))
        .ok_or("Invalid Studio rerun input")?;
    let parameters = json!({
        "parent_job_id": parent_job_id,
        "step_id": requested_step_id,
        "operand_sha256": result["request"]["operand_sha256"],
        "steps": result["request"]["steps"],
    })
    .to_string();
    db.0.lock()
        .map_err(db_err)?
        .execute(
            "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,'workflow_step_rerun',?3)",
            params![rerun_job_id, input_sha256, parameters],
        )
        .map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_raster_vectorize(
    token: String,
    image_path: String,
    threshold: u8,
    min_area_px: u32,
    simplify_px: f64,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !(1..=254).contains(&threshold)
        || !(1..=10_000).contains(&min_area_px)
        || !simplify_px.is_finite()
        || !(0.0..=5.0).contains(&simplify_px)
    {
        return Err("Invalid raster vectorization settings".into());
    }
    let path = Path::new(&image_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 64 * 1024 * 1024
        || !path.extension().is_some_and(|v| {
            v.eq_ignore_ascii_case("png")
                || v.eq_ignore_ascii_case("jpg")
                || v.eq_ignore_ascii_case("jpeg")
        })
    {
        return Err("Choose a PNG or JPEG image up to 64 MiB".into());
    }
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut bytes = Vec::new();
        fs::File::open(&image_path)
            .map_err(db_err)?
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 64 * 1024 * 1024
            || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n") || bytes.starts_with(&[0xff, 0xd8, 0xff]))
        {
            return Err("Invalid PNG or JPEG image".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        let result = response_json(
            client
                .post(format!("{BASE}/print/raster-vectorize"))
                .bearer_auth(&token)
                .json(&json!({"sha256":hash,"threshold":threshold,
                              "min_area_px":min_area_px,"simplify_px":simplify_px}))
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let parameters = json!({"threshold":threshold,"min_area_px":min_area_px,
                            "simplify_px":simplify_px,"format":"svg"})
    .to_string();
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,?4)",
        params![job_id, hash, "raster_vectorize", parameters],
    ).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_raster_stencil(
    token: String,
    image_path: String,
    threshold: u8,
    min_area_px: u32,
    simplify_px: f64,
    width_mm: f64,
    height_mm: f64,
    bridge_mm: f64,
    template_id: Option<String>,
    minimum_feature_width_mm: Option<f64>,
    composition: Option<String>,
    plaque_base_thickness_mm: Option<f64>,
    stamp_head_thickness_mm: Option<f64>,
    stamp_handle_height_mm: Option<f64>,
    output_format: Option<String>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    let format = print_format(output_format)?;
    let template_id = template_id.unwrap_or_else(|| "X12".into());
    let composition = composition.unwrap_or_else(|| "stencil".into());
    let plaque_base_thickness_mm = plaque_base_thickness_mm.unwrap_or(1.6);
    let stamp_head_thickness_mm = stamp_head_thickness_mm.unwrap_or(4.0);
    let stamp_handle_height_mm = stamp_handle_height_mm.unwrap_or(18.0);
    validate_t54_stamp_settings(
        &composition,
        width_mm,
        height_mm,
        stamp_head_thickness_mm,
        stamp_handle_height_mm,
    )?;
    if !matches!(template_id.as_str(), "X12" | "T54")
        || !matches!(
            composition.as_str(),
            "stencil" | "keychain" | "plaque" | "stamp"
        )
        || (template_id == "T54"
            && !minimum_feature_width_mm
                .is_some_and(|v| v.is_finite() && (0.2..=10.0).contains(&v)))
        || (template_id != "T54" && minimum_feature_width_mm.is_some())
        || (composition != "stencil" && template_id != "T54")
    {
        return Err("Invalid raster stencil template or minimum feature width".into());
    }
    if !(1..=254).contains(&threshold)
        || !(1..=10_000).contains(&min_area_px)
        || !simplify_px.is_finite()
        || !(0.0..=5.0).contains(&simplify_px)
        || !width_mm.is_finite()
        || !(1.0..=500.0).contains(&width_mm)
        || !height_mm.is_finite()
        || !(0.1..=100.0).contains(&height_mm)
        || !bridge_mm.is_finite()
        || !(0.0..=10.0).contains(&bridge_mm)
    {
        return Err("Invalid raster stencil settings".into());
    }
    validate_t54_backed_bridge(&composition, bridge_mm)?;
    if composition == "keychain"
        && width_mm < 2.0 * (2.5 + minimum_feature_width_mm.unwrap_or(0.2).max(3.0)) + 2.0
    {
        return Err(
            "T54 keychain width must leave 1 mm clearance around its attachment loop".into(),
        );
    }
    if composition == "plaque"
        && (!(0.8..=5.0).contains(&plaque_base_thickness_mm)
            || !(0.2..=5.0).contains(&height_mm)
            || plaque_base_thickness_mm + height_mm > 10.0)
    {
        return Err("Plaque base and relief heights exceed supported bounds".into());
    }
    let path = Path::new(&image_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 64 * 1024 * 1024
        || !path.extension().is_some_and(|v| {
            v.eq_ignore_ascii_case("png")
                || v.eq_ignore_ascii_case("jpg")
                || v.eq_ignore_ascii_case("jpeg")
        })
    {
        return Err("Choose a PNG or JPEG image up to 64 MiB".into());
    }
    let image_copy = image_path.clone();
    let requested_template = template_id.clone();
    let requested_composition = composition.clone();
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut bytes = Vec::new();
        fs::File::open(image_copy)
            .map_err(db_err)?
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 64 * 1024 * 1024
            || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n") || bytes.starts_with(&[0xff, 0xd8, 0xff]))
        {
            return Err("Invalid PNG or JPEG image".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        let result = response_json(
            client
                .post(format!("{BASE}/print/raster-stencil?format={format}"))
                .bearer_auth(&token)
                .json(&json!({"sha256":hash,"threshold":threshold,
                              "min_area_px":min_area_px,"simplify_px":simplify_px,
                              "width_mm":width_mm,"height_mm":height_mm,"bridge_mm":bridge_mm,
                              "template_id":requested_template,
                              "minimum_feature_width_mm":minimum_feature_width_mm,
                              "composition":requested_composition,
                              "plaque_base_thickness_mm":plaque_base_thickness_mm,
                              "stamp_head_thickness_mm":stamp_head_thickness_mm,
                              "stamp_handle_height_mm":stamp_handle_height_mm}))
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let parameters = json!({"threshold":threshold,"min_area_px":min_area_px,
        "simplify_px":simplify_px,"width_mm":width_mm,"height_mm":height_mm,
        "bridge_mm":bridge_mm,"template_id":template_id,
        "minimum_feature_width_mm":minimum_feature_width_mm,"composition":composition,
        "plaque_base_thickness_mm":plaque_base_thickness_mm,
        "stamp_head_thickness_mm":stamp_head_thickness_mm,
        "stamp_handle_height_mm":stamp_handle_height_mm,
        "format":format})
    .to_string();
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,?4)",
        params![job_id, hash, "raster_stencil", parameters],
    ).map_err(db_err)?;
    Ok(result)
}

fn batch_workflow_source_format(path: &str) -> Result<&'static str, String> {
    match Path::new(path)
        .extension()
        .and_then(|extension| extension.to_str())
        .map(str::to_ascii_lowercase)
        .as_deref()
    {
        Some("stl") => Ok("stl"),
        Some("obj") => Ok("obj"),
        Some("ply") => Ok("ply"),
        _ => Err("Batch workflows support standalone STL, OBJ and PLY models".into()),
    }
}

#[tauri::command]
pub async fn studio_submit_batch(
    token: String,
    asset_ids: Vec<i64>,
    steps: Value,
    db: State<'_, Database>,
) -> Result<Value, String> {
    let unique: std::collections::HashSet<_> = asset_ids.iter().collect();
    if asset_ids.is_empty()
        || asset_ids.len() > 32
        || unique.len() != asset_ids.len()
        || !steps
            .as_array()
            .is_some_and(|s| (1..=16).contains(&s.len()))
        || steps.to_string().len() > 32768
    {
        return Err("Choose 1 to 32 distinct models and a valid workflow".into());
    }
    let mut sources = Vec::new();
    for id in &asset_ids {
        let path = preview::model_path(*id, &db)?;
        let source_format = batch_workflow_source_format(&path)?;
        sources.push((path, source_format));
    }
    let parameters_steps = steps.clone();
    let (response, hashes, source_formats) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut hashes = Vec::new();
        let mut source_formats = Vec::new();
        for (path, source_format) in sources {
            let bytes = preview::read_preview(&path)?;
            let hash = format!("{:x}", Sha256::digest(&bytes));
            response_json(
                client
                    .put(format!("{BASE}/artifacts/{hash}"))
                    .bearer_auth(&token)
                    .body(bytes)
                    .send()
                    .map_err(send_error)?,
            )?;
            hashes.push(hash);
            source_formats.push(source_format);
        }
        let response = response_json(
            client
                .post(format!("{BASE}/workflows/batch"))
                .bearer_auth(token)
                .json(&json!({"sources":&hashes,"source_formats":&source_formats,"steps":steps}))
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((response, hashes, source_formats))
    })
    .await
    .map_err(db_err)??;
    let batch_id = response["id"]
        .as_str()
        .filter(|s| valid_id(s))
        .ok_or("Invalid batch ID")?;
    let jobs = response["job_ids"]
        .as_array()
        .filter(|v| v.len() == asset_ids.len())
        .ok_or("Invalid batch jobs")?;
    let job_ids: Vec<&str> = jobs
        .iter()
        .map(|v| {
            v.as_str()
                .filter(|s| valid_id(s))
                .ok_or("Invalid batch job ID")
        })
        .collect::<Result<_, _>>()?;
    let parameters = json!({"batch_id":batch_id,"steps":parameters_steps,
                            "source_formats":source_formats})
    .to_string();
    let mut connection = db.0.lock().map_err(db_err)?;
    let tx = connection.transaction().map_err(db_err)?;
    for ((asset_id, hash), job_id) in asset_ids.iter().zip(hashes.iter()).zip(job_ids) {
        tx.execute("INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,'workflow',?4)",
            params![job_id,asset_id,hash,parameters]).map_err(db_err)?;
    }
    tx.commit().map_err(db_err)?;
    Ok(response)
}

#[tauri::command]
pub async fn studio_transform_image(
    token: String,
    image_path: String,
    checkpoint: String,
    settings: ImageTransformSettings,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !settings.valid() || !valid_checkpoint(&checkpoint) {
        return Err("Invalid image generation settings".into());
    }
    let path = Path::new(&image_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 64 * 1024 * 1024
        || !path.extension().is_some_and(|v| {
            v.eq_ignore_ascii_case("png")
                || v.eq_ignore_ascii_case("jpg")
                || v.eq_ignore_ascii_case("jpeg")
        })
    {
        return Err("Choose a PNG or JPEG image up to 64 MiB".into());
    }
    let parameters = serde_json::to_string(&settings).map_err(db_err)?;
    let strength = settings.strength;
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut bytes = Vec::new();
        fs::File::open(image_path)
            .map_err(db_err)?
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 64 * 1024 * 1024
            || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n") || bytes.starts_with(&[0xff, 0xd8, 0xff]))
        {
            return Err("Invalid PNG or JPEG image".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        let settings_payload = json!({"prompt":settings.prompt,"negative":settings.negative,
            "seed":settings.seed,"steps":settings.steps});
        let result = response_json(
            client
                .post(format!("{BASE}/images/transform"))
                .bearer_auth(token)
                .json(&json!({"sha256":hash,"settings":settings_payload,"strength":strength,"checkpoint":checkpoint}))
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let parameters = json!({"settings":serde_json::from_str::<Value>(&parameters).map_err(db_err)?,
        "checkpoint":result["request"]["checkpoint"]})
    .to_string();
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,'image_transform',?3)",
        params![job_id,hash,parameters]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_inpaint(
    token: String,
    image_path: String,
    mask_path: String,
    checkpoint: String,
    settings: InpaintSettings,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !settings.valid() || !valid_checkpoint(&checkpoint) {
        return Err("Invalid inpainting settings".into());
    }
    for path in [&image_path, &mask_path] {
        let path = Path::new(path);
        let metadata = super::file_safety::regular(path)?;
        if metadata.len() > 64 * 1024 * 1024
            || !path.extension().is_some_and(|v| {
                v.eq_ignore_ascii_case("png")
                    || v.eq_ignore_ascii_case("jpg")
                    || v.eq_ignore_ascii_case("jpeg")
            })
        {
            return Err("Choose PNG or JPEG input and mask files up to 64 MiB".into());
        }
    }
    let recorded_settings = settings.clone();
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let mut digests = Vec::new();
        for path in [&image_path, &mask_path] {
            let mut bytes = Vec::new();
            fs::File::open(path)
                .map_err(db_err)?
                .take(64 * 1024 * 1024 + 1)
                .read_to_end(&mut bytes)
                .map_err(db_err)?;
            if bytes.len() > 64 * 1024 * 1024
                || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n")
                    || bytes.starts_with(&[0xff, 0xd8, 0xff]))
            {
                return Err("Input and mask must be valid PNG or JPEG files".into());
            }
            let digest = format!("{:x}", Sha256::digest(&bytes));
            response_json(
                client
                    .put(format!("{BASE}/artifacts/{digest}"))
                    .bearer_auth(&token)
                    .body(bytes)
                    .send()
                    .map_err(send_error)?,
            )?;
            digests.push(digest);
        }
        let body = json!({"sha256":digests[0],"mask_sha256":digests[1],"settings":settings,"checkpoint":checkpoint});
        let result = response_json(
            client
                .post(format!("{BASE}/images/inpaint"))
                .bearer_auth(token)
                .json(&body)
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, digests[0].clone()))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let mask_hash = result["request"]["mask_sha256"]
        .as_str()
        .filter(|s| valid_digest(s))
        .ok_or("Invalid Studio mask checksum")?;
    let parameters = json!({"settings":recorded_settings,"mask_sha256":mask_hash,
        "checkpoint":result["request"]["checkpoint"]})
    .to_string();
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,'image_inpaint',?3)",
        params![job_id,hash,parameters]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_process_image(
    token: String,
    image_path: String,
    logo_path: Option<String>,
    recipe: ImageRecipe,
    output_format: Option<String>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    let format = print_format(output_format)?;
    if format == "3mf" && recipe.operation != "relief" {
        return Err("3MF output requires relief".into());
    }
    if matches!(recipe.template_id.as_deref(), Some("X07" | "X13")) && format != "3mf" {
        return Err("Multicolor image templates require 3MF output".into());
    }
    if !recipe.valid() {
        return Err("Invalid image processing settings".into());
    }
    if logo_path.is_some() && recipe.template_id.as_deref() != Some("X01") {
        return Err("Logo image composition is supported only by X01".into());
    }
    let path = Path::new(&image_path);
    let metadata = super::file_safety::regular(path)?;
    if metadata.len() > 64 * 1024 * 1024
        || !path.extension().is_some_and(|v| {
            v.eq_ignore_ascii_case("png")
                || v.eq_ignore_ascii_case("jpg")
                || v.eq_ignore_ascii_case("jpeg")
        })
    {
        return Err("Choose a PNG or JPEG image up to 64 MiB".into());
    }
    if let Some(logo_path) = &logo_path {
        let path = Path::new(logo_path);
        let metadata = super::file_safety::regular(path)?;
        if metadata.len() > 64 * 1024 * 1024
            || !path.extension().is_some_and(|extension| {
                extension.eq_ignore_ascii_case("png")
                    || extension.eq_ignore_ascii_case("jpg")
                    || extension.eq_ignore_ascii_case("jpeg")
            })
        {
            return Err("Choose a PNG or JPEG logo up to 64 MiB".into());
        }
    }
    let operation = if recipe.operation == "relief" {
        "image_relief"
    } else {
        "image_edit"
    };
    let (result, hash, recipe) = tauri::async_runtime::spawn_blocking(move || {
        let mut recipe = recipe;
        let client = client(&token)?;
        let mut bytes = Vec::new();
        fs::File::open(image_path)
            .map_err(db_err)?
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 64 * 1024 * 1024
            || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n") || bytes.starts_with(&[0xff, 0xd8, 0xff]))
        {
            return Err("Invalid PNG or JPEG image".into());
        }
        let hash = format!("{:x}", Sha256::digest(&bytes));
        response_json(
            client
                .put(format!("{BASE}/artifacts/{hash}"))
                .bearer_auth(&token)
                .body(bytes)
                .send()
                .map_err(send_error)?,
        )?;
        if let Some(logo_path) = logo_path {
            let mut logo_bytes = Vec::new();
            fs::File::open(logo_path)
                .map_err(db_err)?
                .take(64 * 1024 * 1024 + 1)
                .read_to_end(&mut logo_bytes)
                .map_err(db_err)?;
            if logo_bytes.len() > 64 * 1024 * 1024
                || !(logo_bytes.starts_with(b"\x89PNG\r\n\x1a\n")
                    || logo_bytes.starts_with(&[0xff, 0xd8, 0xff]))
            {
                return Err("Invalid PNG or JPEG logo".into());
            }
            let logo_hash = format!("{:x}", Sha256::digest(&logo_bytes));
            response_json(
                client
                    .put(format!("{BASE}/artifacts/{logo_hash}"))
                    .bearer_auth(&token)
                    .body(logo_bytes)
                    .send()
                    .map_err(send_error)?,
            )?;
            recipe.logo_sha256 = Some(logo_hash);
        }
        let result = response_json(
            client
                .post(format!("{BASE}/images/process?format={format}"))
                .bearer_auth(token)
                .json(&json!({"sha256":hash,"recipe":recipe}))
                .send()
                .map_err(send_error)?,
        )?;
        Ok::<_, String>((result, hash, recipe))
    })
    .await
    .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let parameters = json!({"recipe":recipe,"format":format}).to_string();
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,?4)",
        params![job_id,hash,operation,parameters]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub async fn studio_create_print(
    token: String,
    recipe: PrintRecipe,
    output_format: Option<String>,
    image_path: Option<String>,
    profile_svg_path: Option<String>,
    profile_step_path: Option<String>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    let requested_format = print_format(output_format)?;
    let format = if matches!(&recipe, PrintRecipe::MulticolorSign { .. })
        || matches!(
            &recipe,
            PrintRecipe::Plate {
                materials: Some(_),
                ..
            } | PrintRecipe::Disc {
                materials: Some(_),
                ..
            }
        ) {
        "3mf"
    } else {
        requested_format
    };
    if !recipe.clone().valid() {
        return Err("Invalid print dimensions".into());
    }
    if image_path.is_some() && (profile_svg_path.is_some() || profile_step_path.is_some()) {
        return Err("Choose either print artwork or a custom spacer profile".into());
    }
    if profile_svg_path.is_some() && profile_step_path.is_some() {
        return Err("Choose either an SVG or STEP spacer profile".into());
    }
    let submitted_recipe = recipe.clone();
    let (result, image_sha256, profile_svg_sha256, profile_step_sha256, submitted_recipe) =
        tauri::async_runtime::spawn_blocking(move || {
            let client = client(&token)?;
            let mut submitted_recipe = submitted_recipe;
            let image_sha256 = if let Some(image_path) = image_path {
                if !matches!(
                    &submitted_recipe,
                    PrintRecipe::Coaster { .. }
                        | PrintRecipe::Token { .. }
                        | PrintRecipe::Keychain { .. }
                ) {
                    return Err(
                        "Artwork relief is supported only for X02 keychains, X05 coasters and P22 tokens"
                            .into(),
                    );
                }
                if matches!(
                    &submitted_recipe,
                    PrintRecipe::Token { text: Some(_), .. }
                ) {
                    return Err("Choose either token artwork or an inscription".into());
                }
                let image_path = Path::new(&image_path);
                let metadata = super::file_safety::regular(image_path)?;
                if metadata.len() > 64 * 1024 * 1024
                    || !image_path.extension().is_some_and(|extension| {
                        extension.eq_ignore_ascii_case("png")
                            || extension.eq_ignore_ascii_case("jpg")
                            || extension.eq_ignore_ascii_case("jpeg")
                    })
                {
                    return Err("Choose a PNG or JPEG image up to 64 MiB".into());
                }
                let mut bytes = Vec::new();
                fs::File::open(image_path)
                    .map_err(db_err)?
                    .take(64 * 1024 * 1024 + 1)
                    .read_to_end(&mut bytes)
                    .map_err(db_err)?;
                if bytes.len() > 64 * 1024 * 1024
                    || !(bytes.starts_with(b"\x89PNG\r\n\x1a\n")
                        || bytes.starts_with(&[0xff, 0xd8, 0xff]))
                {
                    return Err("Invalid PNG or JPEG image".into());
                }
                let digest = format!("{:x}", Sha256::digest(&bytes));
                response_json(
                    client
                        .put(format!("{BASE}/artifacts/{digest}"))
                        .bearer_auth(&token)
                        .body(bytes)
                        .send()
                        .map_err(send_error)?,
                )?;
                match &mut submitted_recipe {
                    PrintRecipe::Coaster { image_sha256, .. }
                    | PrintRecipe::Token { image_sha256, .. }
                    | PrintRecipe::Keychain { image_sha256, .. } => {
                        *image_sha256 = Some(digest.clone())
                    }
                    _ => unreachable!("recipe kind checked above"),
                }
                Some(digest)
            } else {
                None
            };
            if let PrintRecipe::Token {
                text, image_sha256, ..
            } = &submitted_recipe
            {
                if text.is_none() && image_sha256.is_none() {
                    return Err("Choose token artwork or add a short inscription".into());
                }
            }
            let profile_svg_sha256 = if let Some(profile_svg_path) = profile_svg_path {
                if !matches!(&submitted_recipe, PrintRecipe::Spacer { .. }) {
                    return Err("SVG profiles are supported only for X10 spacers".into());
                }
                let profile_path = Path::new(&profile_svg_path);
                let metadata = super::file_safety::regular(profile_path)?;
                if metadata.len() > 256 * 1024
                    || !profile_path
                        .extension()
                        .is_some_and(|extension| extension.eq_ignore_ascii_case("svg"))
                {
                    return Err("Choose an SVG profile up to 256 KiB".into());
                }
                let mut bytes = Vec::new();
                fs::File::open(profile_path)
                    .map_err(db_err)?
                    .take(256 * 1024 + 1)
                    .read_to_end(&mut bytes)
                    .map_err(db_err)?;
                if bytes.len() > 256 * 1024 {
                    return Err("SVG profile exceeds 256 KiB".into());
                }
                let digest = format!("{:x}", Sha256::digest(&bytes));
                response_json(
                    client
                        .put(format!("{BASE}/artifacts/{digest}"))
                        .bearer_auth(&token)
                        .body(bytes)
                        .send()
                        .map_err(send_error)?,
                )?;
                match &mut submitted_recipe {
                    PrintRecipe::Spacer {
                        profile_svg_sha256, ..
                    } => *profile_svg_sha256 = Some(digest.clone()),
                    _ => unreachable!("recipe kind checked above"),
                }
                Some(digest)
            } else {
                None
            };
            let profile_step_sha256 = if let Some(profile_step_path) = profile_step_path {
                if !matches!(&submitted_recipe, PrintRecipe::Spacer { .. }) {
                    return Err("STEP profiles are supported only for X10 spacers".into());
                }
                let profile_path = Path::new(&profile_step_path);
                let metadata = super::file_safety::regular(profile_path)?;
                if !(128..=64 * 1024 * 1024).contains(&metadata.len())
                    || !profile_path.extension().is_some_and(|extension| {
                        extension.eq_ignore_ascii_case("step")
                            || extension.eq_ignore_ascii_case("stp")
                    })
                {
                    return Err("Choose a STEP/STP profile from 128 bytes to 64 MiB".into());
                }
                let mut bytes = Vec::new();
                fs::File::open(profile_path)
                    .map_err(db_err)?
                    .take(64 * 1024 * 1024 + 1)
                    .read_to_end(&mut bytes)
                    .map_err(db_err)?;
                if !(128..=64 * 1024 * 1024).contains(&bytes.len()) {
                    return Err("STEP profile size is outside the supported range".into());
                }
                let digest = format!("{:x}", Sha256::digest(&bytes));
                response_json(
                    client
                        .put(format!("{BASE}/artifacts/{digest}"))
                        .bearer_auth(&token)
                        .body(bytes)
                        .send()
                        .map_err(send_error)?,
                )?;
                match &mut submitted_recipe {
                    PrintRecipe::Spacer {
                        profile_step_sha256,
                        ..
                    } => *profile_step_sha256 = Some(digest.clone()),
                    _ => unreachable!("recipe kind checked above"),
                }
                Some(digest)
            } else {
                None
            };
            let response = response_json(
                client
                    .post(format!("{BASE}/print/primitives?format={format}"))
                    .bearer_auth(token)
                    .json(&submitted_recipe)
                    .send()
                    .map_err(send_error)?,
            )?;
            Ok::<_, String>((
                response,
                image_sha256,
                profile_svg_sha256,
                profile_step_sha256,
                submitted_recipe,
            ))
        })
        .await
        .map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    let source_hash = result["request"]["sha256"]
        .as_str()
        .filter(|s| valid_digest(s))
        .ok_or("Invalid recipe checksum")?;
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,'create_print',?3)",
        params![job_id,source_hash,json!({"recipe":submitted_recipe,"format":format,
            "image_sha256":image_sha256,"profile_svg_sha256":profile_svg_sha256,
            "profile_step_sha256":profile_step_sha256}).to_string()]).map_err(db_err)?;
    Ok(result)
}

#[tauri::command]
pub fn studio_lineage(id: i64, db: State<'_, Database>) -> Result<Vec<Value>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut stmt = c.prepare("SELECT 'source',a.id,a.display_name,r.operation,r.parameters,r.source_sha256 FROM studio_derivations d JOIN studio_runs r ON r.job_id=d.job_id JOIN assets a ON a.id=r.source_asset_id WHERE d.derived_asset_id=?1 UNION ALL SELECT 'source',0,CASE WHEN r.operation='create_print' THEN 'Print recipe' WHEN r.operation='text_to_3d' THEN 'Text recipe' WHEN r.operation IN ('svg_extrude','cookie_cutter') THEN 'SVG input' ELSE 'Image input' END,r.operation,r.parameters,r.source_sha256 FROM studio_derivations d JOIN studio_runs r ON r.job_id=d.job_id WHERE d.derived_asset_id=?1 AND r.source_asset_id IS NULL AND r.operation IN ('image_to_3d','photo_bust','text_to_3d','create_print','image_relief','svg_extrude','cookie_cutter','raster_stencil') UNION ALL SELECT 'derived',a.id,a.display_name,r.operation,r.parameters,d.sha256 FROM studio_runs r JOIN studio_derivations d ON d.job_id=r.job_id JOIN assets a ON a.id=d.derived_asset_id WHERE r.source_asset_id=?1 ORDER BY 1,2").map_err(db_err)?;
    let rows = stmt.query_map([id], |r| Ok(json!({"relationship":r.get::<_,String>(0)?,"id":r.get::<_,i64>(1)?,
        "name":r.get::<_,String>(2)?,"operation":r.get::<_,String>(3)?,"parameters":r.get::<_,String>(4)?,"sha256":r.get::<_,String>(5)?}))).map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

#[tauri::command]
pub async fn studio_submit(
    token: String,
    asset_id: i64,
    operation: String,
    scale: f64,
    translation: [f64; 3],
    template_id: Option<String>,
    steps: Option<Value>,
    edit_options: Option<EditOptions>,
    mesh_options: Option<MeshEngineOptions>,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !studio_operation_allowed(&operation)
        || !scale.is_finite()
        || scale <= 0.0
        || scale > 1_000_000.0
        || translation
            .iter()
            .any(|v| !v.is_finite() || v.abs() > 1_000_000.0)
        || (operation == "analyze_stl" && (scale != 1.0 || translation != [0.0; 3]))
        || (operation == "inspect_print" && translation != [0.0; 3])
        || (studio_operation_forbids_transform(&operation)
            && (scale != 1.0 || translation != [0.0; 3]))
        || (operation == "smooth_stl"
            && !edit_options.is_some_and(|e| {
                (1..=10).contains(&e.iterations)
                    && e.strength.is_finite()
                    && e.strength > 0.0
                    && e.strength <= 1.0
                    && e.cell_size.is_none()
                    && e.target_triangles.is_none()
                    && e.compression_level.is_none()
                    && e.compact_glb_json.is_none()
                    && e.optimize_geometry.is_none()
                    && e.simplify_geometry.is_none()
                    && e.max_surface_deviation.is_none()
                    && e.segmentation_angle_degrees.is_none()
            }))
        || (operation == "cluster_stl"
            && !edit_options.is_some_and(|e| {
                e.iterations == 1
                    && e.strength == 0.25
                    && e.cell_size
                        .is_some_and(|v| v.is_finite() && (0.000001..=1_000_000.0).contains(&v))
                    && e.target_triangles.is_none()
                    && e.compression_level.is_none()
                    && e.compact_glb_json.is_none()
                    && e.optimize_geometry.is_none()
                    && e.simplify_geometry.is_none()
                    && e.max_surface_deviation.is_none()
                    && e.segmentation_angle_degrees.is_none()
            }))
        || (operation == "simplify_stl"
            && !edit_options.is_some_and(|e| {
                e.iterations == 1
                    && e.strength == 0.25
                    && e.cell_size.is_none()
                    && e.target_triangles
                        .is_some_and(|v| (1..=49_999).contains(&v))
                    && e.compression_level.is_none()
                    && e.compact_glb_json.is_none()
                    && e.optimize_geometry.is_none()
                    && e.simplify_geometry.is_none()
                    && e.max_surface_deviation.is_none()
                    && e.segmentation_angle_degrees.is_none()
            }))
        || (operation == "compress_glb_batch" && !valid_glb_compression_edit_options(edit_options))
        || (operation == "split_stl" && !valid_segmentation_edit_options(edit_options))
        || (!matches!(
            operation.as_str(),
            "smooth_stl" | "cluster_stl" | "simplify_stl" | "compress_glb_batch" | "split_stl"
        ) && edit_options.is_some())
        || (operation == "quad_remesh"
            && !mesh_options.as_ref().is_some_and(|o| {
                o.target_quads.is_some_and(|n| (4..=25_000).contains(&n))
                    && o.remesher
                        .as_deref()
                        .is_some_and(|v| matches!(v, "autoremesher" | "instant_meshes"))
                    && o.max_surface_deviation.is_none_or(|v| {
                        v.is_finite() && (0.0..=1_000_000.0).contains(&v) && v > 0.0
                    })
                    && o.engine_operation.is_none()
                    && o.engine_parameters.is_none()
            }))
        || (operation == "blender_mesh"
            && !mesh_options.as_ref().is_some_and(|o| {
                o.target_quads.is_none()
                    && o.remesher.is_none()
                    && o.max_surface_deviation.is_none_or(|v| {
                        v.is_finite() && (0.0..=1_000_000.0).contains(&v) && v > 0.0
                    })
                    && o.engine_operation.as_deref().is_some_and(|v| {
                        matches!(
                            v,
                            "quad_remesh"
                                | "decimate"
                                | "smooth"
                                | "transform"
                                | "uv_unwrap"
                                | "cleanup"
                        )
                    })
                    && o.engine_parameters
                        .as_ref()
                        .is_none_or(|v| v.to_string().len() <= 8192)
            }))
        || (!matches!(operation.as_str(), "quad_remesh" | "blender_mesh") && mesh_options.is_some())
    {
        return Err("Invalid Studio operation parameters".into());
    }
    if template_id.as_ref().is_some_and(|id| {
        !matches!(
            id.as_str(),
            "inspect_stl" | "transform_stl" | "transform_inspect"
        )
    }) || (template_id.is_some() && steps.is_some())
        || ((template_id.is_some() || steps.is_some())
            && !matches!(operation.as_str(), "analyze_stl" | "transform_stl"))
        || steps.as_ref().is_some_and(|v| {
            !v.as_array().is_some_and(|a| (1..=16).contains(&a.len()))
                || v.to_string().len() > 32768
        })
    {
        return Err("Invalid Studio workflow".into());
    }
    let path = preview::model_path(asset_id, &db)?;
    let workflow_source_format = if steps.is_some() {
        Some(batch_workflow_source_format(&path)?)
    } else {
        None
    };
    if workflow_source_format.is_none() && !studio_source_path_allowed(&operation, &path) {
        return Err("Mesh workflows accept STL, OBJ or PLY; conversion tools validate their source format; batch compression accepts GLB or ZIP".into());
    }
    let parameters = json!({"scale":scale,"translation":translation,"template":template_id,
              "steps":steps,"edit_options":edit_options,"source_format":workflow_source_format})
    .to_string();
    let operation_copy = if template_id.is_some() || steps.is_some() {
        "workflow".to_string()
    } else {
        operation.clone()
    };
    let source_format = if operation == "split_stl" {
        match batch_workflow_source_format(&path)? {
            "obj" => Some("obj"),
            "ply" => Some("ply"),
            _ => None,
        }
    } else if path.to_ascii_lowercase().ends_with(".zip") {
        Some("zip")
    } else if path.to_ascii_lowercase().ends_with(".glb") {
        Some("glb")
    } else {
        None
    };
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let bytes = preview::read_preview(&path)?;
        let hash = format!("{:x}", Sha256::digest(&bytes));
        let upload = client.put(format!("{BASE}/artifacts/{hash}")).bearer_auth(&token)
            .body(bytes).send().map_err(send_error)?;
        response_json(upload)?;
        let (endpoint, payload) = if let Some(id) = template_id {
            (format!("templates/{id}/run"), json!({"sha256":hash,"scale":scale,"translation":translation}))
        } else if let Some(steps) = steps {
            ("workflows/run".to_string(), json!({"sha256":hash,
                "source_format":workflow_source_format.unwrap_or("stl"),"steps":steps}))
        } else {
            ("jobs".to_string(), json!({"operation":operation,"sha256":hash,"scale":scale,"translation":translation,
                "iterations":edit_options.map_or(1,|e|e.iterations),"strength":edit_options.map_or(0.25,|e|e.strength),
                "cell_size":edit_options.and_then(|e|e.cell_size).unwrap_or(0.0),
                "target_triangles":edit_options.and_then(|e|e.target_triangles),
                "segmentation_angle_degrees":edit_options.and_then(|e|e.segmentation_angle_degrees),
                "compression_level":edit_options.and_then(|e|e.compression_level).unwrap_or(6),
                "compact_glb_json":edit_options.and_then(|e|e.compact_glb_json).unwrap_or(false),
                "optimize_geometry":edit_options.and_then(|e|e.optimize_geometry).unwrap_or(false),
                "simplify_geometry":edit_options.and_then(|e|e.simplify_geometry).unwrap_or(false),
                "target_quads":mesh_options.as_ref().and_then(|o|o.target_quads),
                "max_surface_deviation":edit_options.and_then(|e|e.max_surface_deviation)
                    .or_else(||mesh_options.as_ref().and_then(|o|o.max_surface_deviation)),
                "remesher":mesh_options.as_ref().and_then(|o|o.remesher.clone()).unwrap_or_else(||"autoremesher".into()),
                "engine_operation":mesh_options.as_ref().and_then(|o|o.engine_operation.clone()),
                "engine_parameters":mesh_options.as_ref().and_then(|o|o.engine_parameters.clone()).unwrap_or_else(||json!({})),
                "source_format":source_format}))
        };
        let result = response_json(client.post(format!("{BASE}/{endpoint}")).bearer_auth(token)
            .json(&payload)
            .send().map_err(send_error)?)?;
        Ok::<_,String>((result,hash))
    }).await.map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,?4,?5)",
        params![job_id,asset_id,hash,operation_copy,parameters]).map_err(db_err)?;
    Ok(result)
}

fn studio_operation_allowed(operation: &str) -> bool {
    matches!(
        operation,
        "analyze_stl"
            | "transform_stl"
            | "inspect_print"
            | "smooth_stl"
            | "fill_triangle_holes"
            | "cluster_stl"
            | "orient_stl"
            | "compress_stl"
            | "compress_glb_batch"
            | "stl_to_obj"
            | "obj_to_stl"
            | "stl_to_ply"
            | "ply_to_stl"
            | "obj_to_ply"
            | "ply_to_obj"
            | "simplify_stl"
            | "split_stl"
            | "quad_remesh"
            | "blender_mesh"
    )
}

fn studio_source_path_allowed(operation: &str, path: &str) -> bool {
    let lower_path = path.to_ascii_lowercase();
    if operation == "compress_glb_batch" {
        lower_path.ends_with(".glb") || lower_path.ends_with(".zip")
    } else if operation == "split_stl" {
        lower_path.ends_with(".stl") || lower_path.ends_with(".obj") || lower_path.ends_with(".ply")
    } else if matches!(operation, "ply_to_stl" | "ply_to_obj") {
        lower_path.ends_with(".ply")
    } else if matches!(operation, "obj_to_stl" | "obj_to_ply") {
        lower_path.ends_with(".obj")
    } else {
        lower_path.ends_with(".stl")
    }
}

fn studio_operation_forbids_transform(operation: &str) -> bool {
    matches!(
        operation,
        "smooth_stl"
            | "fill_triangle_holes"
            | "cluster_stl"
            | "orient_stl"
            | "compress_stl"
            | "compress_glb_batch"
            | "stl_to_obj"
            | "obj_to_stl"
            | "stl_to_ply"
            | "ply_to_stl"
            | "obj_to_ply"
            | "ply_to_obj"
            | "simplify_stl"
            | "split_stl"
            | "quad_remesh"
            | "blender_mesh"
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn photo_generation_defaults_to_x08_and_allows_p22_only() {
        assert_eq!(photo_bust_template_id(None).unwrap(), "X08");
        assert_eq!(photo_bust_template_id(Some("X08")).unwrap(), "X08");
        assert_eq!(photo_bust_template_id(Some("P22")).unwrap(), "P22");
        assert!(photo_bust_template_id(Some("X03")).is_err());
    }

    #[test]
    fn segmentation_options_allow_exact_edges_or_a_bounded_crease_angle() {
        assert!(valid_segmentation_edit_options(None));
        let options = |angle| EditOptions {
            iterations: 1,
            strength: 0.25,
            cell_size: None,
            target_triangles: None,
            compression_level: None,
            compact_glb_json: None,
            optimize_geometry: None,
            simplify_geometry: None,
            max_surface_deviation: None,
            segmentation_angle_degrees: Some(angle),
        };
        assert!(valid_segmentation_edit_options(Some(options(30.0))));
        assert!(!valid_segmentation_edit_options(Some(options(0.0))));
        assert!(!valid_segmentation_edit_options(Some(options(90.1))));
        assert!(!valid_segmentation_edit_options(Some(options(f64::NAN))));
    }

    #[test]
    fn glb_compression_options_keep_exact_and_lossy_geometry_modes_separate() {
        let options = |optimize, simplify, deviation| EditOptions {
            iterations: 1,
            strength: 0.25,
            cell_size: None,
            target_triangles: None,
            compression_level: Some(6),
            compact_glb_json: Some(false),
            optimize_geometry: Some(optimize),
            simplify_geometry: Some(simplify),
            max_surface_deviation: deviation,
            segmentation_angle_degrees: None,
        };
        assert!(valid_glb_compression_edit_options(Some(options(
            true, false, None
        ))));
        assert!(valid_glb_compression_edit_options(Some(options(
            false, false, None
        ))));
        assert!(valid_glb_compression_edit_options(Some(options(
            false,
            true,
            Some(0.25)
        ))));
        assert!(!valid_glb_compression_edit_options(Some(options(
            true,
            true,
            Some(0.25)
        ))));
        assert!(!valid_glb_compression_edit_options(Some(options(
            true, true, None
        ))));
        assert!(!valid_glb_compression_edit_options(Some(options(
            false,
            true,
            Some(1000.1)
        ))));
        assert!(!valid_glb_compression_edit_options(None));
    }

    #[test]
    fn segmentation_source_paths_accept_only_stl_obj_and_ply() {
        assert!(studio_source_path_allowed("split_stl", "part.stl"));
        assert!(studio_source_path_allowed("split_stl", "part.OBJ"));
        assert!(studio_source_path_allowed("split_stl", "part.Ply"));
        assert!(!studio_source_path_allowed("split_stl", "part.glb"));
        assert!(!studio_source_path_allowed("split_stl", "part.3mf"));
    }

    #[test]
    fn batch_workflow_source_formats_are_case_insensitive_and_bounded() {
        assert_eq!(batch_workflow_source_format("part.STL").unwrap(), "stl");
        assert_eq!(batch_workflow_source_format("part.obj").unwrap(), "obj");
        assert_eq!(batch_workflow_source_format("part.Ply").unwrap(), "ply");
        assert!(batch_workflow_source_format("part.3mf").is_err());
        assert!(batch_workflow_source_format("part.obj.zip").is_err());
    }

    #[test]
    fn studio_export_only_accepts_listed_intermediate_stl_outputs() {
        let digest = "a".repeat(64);
        let obj_digest = "c".repeat(64);
        let lod_digest = "d".repeat(64);
        let job = json!({"request":{"operation":"workflow"},"result":{"steps":[
            {"id":"repair","operation":"repair_stl","result":{"sha256":digest,"format":"stl"}},
            {"id":"uv","operation":"blender_mesh","result":{"sha256":obj_digest,"format":"obj"}},
            {"operation":"generate_lods","result":{"lods":[{"sha256":lod_digest}]}}
        ]}});
        assert!(studio_job_contains_workflow_stl_artifact(&job, &digest));
        assert!(studio_job_contains_workflow_stl_artifact(&job, &lod_digest));
        assert!(!studio_job_contains_workflow_stl_artifact(
            &job,
            &obj_digest
        ));
        assert!(!studio_job_contains_workflow_stl_artifact(
            &job,
            &"b".repeat(64)
        ));
        let direct_step = json!({"request":{"operation":"workflow"},"result":{"steps":[
            {"operation":"transform_stl","result":{"sha256":digest}}
        ]}});
        assert!(studio_job_contains_workflow_stl_artifact(
            &direct_step,
            &digest
        ));
        let not_workflow = json!({"request":{"operation":"transform_stl"},"result":{"steps":[
            {"operation":"repair_stl","result":{"sha256":digest,"format":"stl"}}
        ]}});
        assert!(!studio_job_contains_workflow_stl_artifact(
            &not_workflow,
            &digest
        ));
    }

    #[test]
    fn edited_svg_source_size_is_bounded_by_utf8_bytes() {
        let at_limit = "x".repeat(256 * 1024);
        let over_limit = "x".repeat(256 * 1024 + 1);
        let multibyte_over_limit = "é".repeat(131_073);
        assert!(validate_edited_svg_source(None).is_ok());
        assert!(validate_edited_svg_source(Some(&at_limit)).is_ok());
        assert!(validate_edited_svg_source(Some(&over_limit)).is_err());
        assert!(validate_edited_svg_source(Some(&multibyte_over_limit)).is_err());
    }

    #[test]
    fn svg_contour_preview_checks_source_bytes_and_width() {
        assert!(validate_svg_preview_input("<svg/>", 1.0).is_ok());
        assert!(validate_svg_preview_input("<svg/>", 500.0).is_ok());
        assert!(validate_svg_preview_input("<svg/>", 0.99).is_err());
        assert!(validate_svg_preview_input("<svg/>", f64::NAN).is_err());
        assert!(validate_svg_preview_input("", 10.0).is_err());
        assert!(validate_svg_preview_input(&"x".repeat(256 * 1024 + 1), 10.0).is_err());
    }

    #[test]
    fn t54_stamp_settings_are_finite_and_bounded() {
        assert!(validate_t54_stamp_settings("stamp", 10.0, 0.2, 3.0, 8.0).is_ok());
        assert!(validate_t54_stamp_settings("stamp", 150.0, 2.0, 10.0, 40.0).is_ok());
        assert!(validate_t54_stamp_settings("stamp", 9.9, 0.8, 4.0, 18.0).is_err());
        assert!(validate_t54_stamp_settings("stamp", 40.0, f64::NAN, 4.0, 18.0).is_err());
        assert!(validate_t54_stamp_settings("stencil", 40.0, 0.8, 4.1, 18.0).is_err());
    }

    #[test]
    fn t54_backed_compositions_reject_island_bridges() {
        assert!(validate_t54_backed_bridge("plaque", 0.0).is_ok());
        assert!(validate_t54_backed_bridge("stamp", 0.0).is_ok());
        assert!(validate_t54_backed_bridge("plaque", 0.6).is_err());
        assert!(validate_t54_backed_bridge("stamp", 0.6).is_err());
        assert!(validate_t54_backed_bridge("stencil", 0.6).is_ok());
    }

    #[test]
    fn svg_editor_reads_bounded_utf8_without_modifying_the_selected_file() {
        let stamp = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "modelvault-svg-editor-{}-{stamp}.svg",
            std::process::id()
        ));
        fs::write(&path, b"<svg/>").unwrap();
        let source_path = path.to_string_lossy().into_owned();
        assert_eq!(studio_read_svg(source_path.clone()).unwrap(), "<svg/>");
        assert_eq!(fs::read(&path).unwrap(), b"<svg/>");

        fs::write(&path, [0xff, 0xfe]).unwrap();
        assert!(studio_read_svg(source_path.clone()).is_err());
        fs::write(&path, vec![b'x'; 256 * 1024 + 1]).unwrap();
        assert!(studio_read_svg(source_path).is_err());
        fs::remove_file(path).unwrap();
    }

    #[test]
    fn mesh_engine_options_accept_optional_surface_deviation_gate() {
        let options: MeshEngineOptions = serde_json::from_value(json!({
            "target_quads":100, "max_surface_deviation":0.25,
            "remesher":"blender"
        }))
        .unwrap();
        assert_eq!(options.max_surface_deviation, Some(0.25));
        let legacy: MeshEngineOptions = serde_json::from_value(json!({
            "target_quads":100, "remesher":"blender"
        }))
        .unwrap();
        assert_eq!(legacy.max_surface_deviation, None);
    }

    #[test]
    fn print_bridge_accepts_coaster_and_recessed_keychain_recipes() {
        let coaster: PrintRecipe = serde_json::from_value(json!({
            "shape":"coaster", "diameter":70, "height":4,
            "rim_height":1, "rim_width":2.5, "text":"A7",
            "text_height":0.8, "text_style":"recessed",
            "image_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "art_relief":1.2
        }))
        .unwrap();
        assert!(coaster.clone().valid());

        let keychain: PrintRecipe = serde_json::from_value(json!({
            "shape":"keychain", "width":50, "depth":20, "height":3,
            "hole_diameter":4, "edge":2, "text":"A7",
            "text_height":0.8, "text_style":"recessed"
        }))
        .unwrap();
        assert!(keychain.clone().valid());

        let logo_keychain: PrintRecipe = serde_json::from_value(json!({
            "shape":"keychain", "width":50, "depth":20, "height":3,
            "hole_diameter":4, "edge":2,
            "image_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "art_relief":1.1
        }))
        .unwrap();
        assert!(logo_keychain.valid());

        let token: PrintRecipe = serde_json::from_value(json!({
            "shape":"token", "diameter":50, "height":3,
            "rim_height":0.6, "rim_width":1.5, "text":"Goblin",
            "font":"ibm_plex_sans_medium", "text_height":0.8
        }))
        .unwrap();
        assert!(token.clone().valid());
        assert_eq!(serde_json::to_value(token).unwrap()["shape"], "token");

        let image_token: PrintRecipe = serde_json::from_value(json!({
            "shape":"token", "diameter":50, "height":3,
            "rim_height":0.6, "rim_width":1.5,
            "image_sha256":"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
            "art_relief":1.2
        }))
        .unwrap();
        assert!(image_token.valid());

        let oversized_token: PrintRecipe = serde_json::from_value(json!({
            "shape":"token", "diameter":100.1, "height":3,
            "rim_height":0.6, "rim_width":1.5, "text":"Goblin"
        }))
        .unwrap();
        assert!(!oversized_token.valid());

        let mixed_token: PrintRecipe = serde_json::from_value(json!({
            "shape":"token", "diameter":50, "height":3,
            "rim_height":0.6, "rim_width":1.5, "text":"Goblin",
            "image_sha256":"cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
        }))
        .unwrap();
        assert!(!mixed_token.valid());

        let invalid: PrintRecipe = serde_json::from_value(json!({
            "shape":"coaster", "diameter":70, "height":4,
            "rim_height":1, "rim_width":2.5, "text_style":"recessed"
        }))
        .unwrap();
        assert!(!invalid.valid());

        let invalid_hash: PrintRecipe = serde_json::from_value(json!({
            "shape":"coaster", "diameter":70, "height":4,
            "rim_height":1, "rim_width":2.5,
            "image_sha256":"not-a-digest"
        }))
        .unwrap();
        assert!(!invalid_hash.valid());

        let invalid_logo_fit: PrintRecipe = serde_json::from_value(json!({
            "shape":"keychain", "width":15, "depth":20, "height":3,
            "hole_diameter":6, "edge":4,
            "image_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        }))
        .unwrap();
        assert!(!invalid_logo_fit.valid());
    }

    #[test]
    fn spacer_recipe_keeps_legacy_defaults_and_validates_sketch_profiles() {
        let legacy: PrintRecipe = serde_json::from_value(json!({
            "shape":"spacer", "outer_diameter":12, "nominal_bore":6,
            "clearance":0.2, "height":8
        }))
        .unwrap();
        assert!(legacy.clone().valid());
        assert_eq!(
            serde_json::to_value(legacy.clone()).unwrap()["profile_step_axis"],
            "automatic"
        );

        let profile: PrintRecipe = serde_json::from_value(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8, "flange_diameter":0,
            "flange_height":2,
            "profile_svg_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        }))
        .unwrap();
        assert!(profile.valid());

        let step_profile: PrintRecipe = serde_json::from_value(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8, "flange_diameter":0,
            "profile_step_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "profile_step_axis":"x"
        }))
        .unwrap();
        assert!(step_profile.clone().valid());
        assert_eq!(
            serde_json::to_value(step_profile.clone()).unwrap()["profile_step_axis"],
            "x"
        );
        assert_eq!(
            serde_json::to_value(step_profile.clone()).unwrap()["profile_step_sha256"],
            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        );
        assert!(!serde_json::from_value::<PrintRecipe>(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8,
            "profile_step_sha256":"not-a-digest"
        }))
        .unwrap()
        .valid());
        assert!(!serde_json::from_value::<PrintRecipe>(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8,
            "profile_step_axis":"oblique"
        }))
        .unwrap()
        .valid());
        assert!(!serde_json::from_value::<PrintRecipe>(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8,
            "profile_svg_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "profile_step_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        }))
        .unwrap()
        .valid());

        let bad_digest: PrintRecipe = serde_json::from_value(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8, "profile_svg_sha256":"not-a-digest"
        }))
        .unwrap();
        assert!(!bad_digest.valid());

        let profile_with_flange: PrintRecipe = serde_json::from_value(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8, "flange_diameter":44,
            "profile_svg_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        }))
        .unwrap();
        assert!(!profile_with_flange.valid());
        let step_with_flange: PrintRecipe = serde_json::from_value(json!({
            "shape":"spacer", "outer_diameter":36, "nominal_bore":5.8,
            "clearance":0.2, "height":8, "flange_diameter":44,
            "profile_step_sha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
        }))
        .unwrap();
        assert!(!step_with_flange.valid());
    }

    #[test]
    fn phone_stand_fit_fields_are_optional_and_bounded() {
        let recipe: PrintRecipe = serde_json::from_value(json!({
            "shape":"phone_stand", "width":80, "depth":110, "height":45,
            "slot":14, "base":4, "wall":4, "lip":10, "tilt":12,
            "device_width":74, "device_thickness":12, "fit_clearance":0.5,
            "cable_channel_width":12
        }))
        .unwrap();
        assert!(recipe.clone().valid());
        let old: PrintRecipe = serde_json::from_value(json!({
            "shape":"phone_stand", "width":60, "depth":120, "height":55,
            "slot":12, "base":4, "wall":4, "lip":10, "tilt":15
        }))
        .unwrap();
        assert!(old.valid());
        let too_wide: PrintRecipe = serde_json::from_value(json!({
            "shape":"phone_stand", "width":80, "depth":110, "height":45,
            "slot":14, "base":4, "wall":4, "lip":10, "tilt":12,
            "device_width":80, "device_thickness":12
        }))
        .unwrap();
        assert!(!too_wide.valid());
        let cable_channel_too_wide: PrintRecipe = serde_json::from_value(json!({
            "shape":"phone_stand", "width":20, "depth":110, "height":45,
            "slot":14, "base":4, "wall":4, "lip":10, "tilt":12,
            "cable_channel_width":12
        }))
        .unwrap();
        assert!(!cable_channel_too_wide.valid());
    }

    #[test]
    fn licensed_font_recipes_accept_unicode_and_preserve_selected_font() {
        let recipes = [
            json!({"shape":"nameplate","text":"Café Γειά\nПривет","width":100,
                "depth":30,"base":2,"relief":1,"font":"ibm_plex_sans_semibold"}),
            json!({"shape":"text_3d","text":"Μοντέλο\nПример","width":80,
                "depth":24,"base":2,"relief":1,"font":"ibm_plex_sans_regular"}),
            json!({"shape":"multicolor_sign","text":"Γειά\nПривет","width":80,
                "depth":24,"base":2,"relief":1,"base_color":"#25324A",
                "text_color":"#F3C969","font":"ibm_plex_sans_bold"}),
            json!({"shape":"dice_tray","width":100,"depth":80,"height":16,
                "floor_mm":2,"wall_mm":2,"compartments_x":1,"compartments_y":1,
                "text":"RULE\nKEEPER","font":"ibm_plex_sans_medium"}),
            json!({"shape":"coaster","text":"Γειά","font":"ibm_plex_sans_medium",
                "diameter":100,"height":4,"rim_height":1.2,"rim_width":2.5}),
            json!({"shape":"keychain","text":"Привет","font":"ibm_plex_sans_regular",
                "width":35,"depth":18,"height":3,"hole_diameter":4,"edge":2}),
            json!({"shape":"trophy","handles":false,"handle_projection":14,
                "handle_tube_diameter":4,"inscription":"Γειά\nПривет",
                "inscription_font":"ibm_plex_sans_semibold","inscription_style":"raised",
                "inscription_height":0.6}),
        ];
        let expected_fonts = [
            "ibm_plex_sans_semibold",
            "ibm_plex_sans_regular",
            "ibm_plex_sans_bold",
            "ibm_plex_sans_medium",
            "ibm_plex_sans_medium",
            "ibm_plex_sans_regular",
            "ibm_plex_sans_semibold",
        ];
        let expected_shapes = [
            "nameplate",
            "text_3d",
            "multicolor_sign",
            "dice_tray",
            "coaster",
            "keychain",
            "trophy",
        ];
        for ((payload, expected_font), expected_shape) in
            recipes.into_iter().zip(expected_fonts).zip(expected_shapes)
        {
            let recipe: PrintRecipe = serde_json::from_value(payload).unwrap();
            assert!(recipe.clone().valid());
            let serialized = serde_json::to_value(recipe).unwrap();
            assert_eq!(serialized["shape"], expected_shape);
            assert_eq!(
                serialized["font"]
                    .as_str()
                    .or_else(|| serialized["inscription_font"].as_str()),
                Some(expected_font)
            );
        }
        assert!(valid_text_characters("Γειά Привет", 16));
        assert!(!valid_text_characters("name🙂", 24));
        assert!(!valid_text_characters("漢字", 24));
        assert!(!valid_text_characters(&"a".repeat(25), 24));
        assert!(valid_multiline_text_characters("Line one\nЛиния два"));
        assert!(!valid_multiline_text_characters("Line one\n\nLine three"));
        assert!(!valid_multiline_text_characters(
            "Line one\nLine two\nLine three\nLine four\nLine five"
        ));
        assert!(!valid_multiline_text_characters(&format!(
            "{}\nLine",
            "a".repeat(25)
        )));

        let trophy: PrintRecipe = serde_json::from_value(json!({
            "shape":"trophy", "handles":false, "handle_projection":14,
            "handle_tube_diameter":4, "inscription":"Γειά\nПривет",
            "inscription_font":"ibm_plex_sans_semibold",
            "inscription_style":"raised", "inscription_height":0.6
        }))
        .unwrap();
        assert!(trophy.clone().valid());
        let trophy_payload = serde_json::to_value(trophy).unwrap();
        assert_eq!(trophy_payload["base_diameter"], 48.0);
        assert_eq!(trophy_payload["base_height"], 4.0);
        assert_eq!(trophy_payload["stem_diameter"], 9.0);
        assert_eq!(trophy_payload["stem_height"], 24.0);
        assert_eq!(trophy_payload["cup_diameter"], 38.0);
        assert_eq!(trophy_payload["cup_height"], 28.0);
        assert_eq!(trophy_payload["wall_thickness"], 1.6);
        assert_eq!(trophy_payload["inscription"], "Γειά\nПривет");
    }

    #[test]
    fn gridfinity_recipe_matches_service_bounds_and_defaults() {
        let recipe: PrintRecipe = serde_json::from_value(json!({
            "shape":"gridfinity", "cells_x":2, "cells_y":3, "height_units":4,
            "xy_clearance_mm":0.25, "include_stacking_lip":true,
            "include_screw_holes":false, "compartments_x":2,
            "compartments_y":3, "wall_mm":1.2, "floor_mm":0.8
        }))
        .unwrap();
        assert!(recipe.clone().valid());
        let serialized = serde_json::to_value(recipe).unwrap();
        assert_eq!(serialized["shape"], "gridfinity");
        assert_eq!(serialized["cells_x"], 2);
        assert_eq!(serialized["cells_y"], 3);
        assert_eq!(serialized["include_stacking_lip"], true);

        let defaults: PrintRecipe = serde_json::from_value(json!({"shape":"gridfinity"})).unwrap();
        assert!(defaults.clone().valid());
        let serialized_defaults = serde_json::to_value(defaults).unwrap();
        assert_eq!(serialized_defaults["cells_x"], 1);
        assert_eq!(serialized_defaults["height_units"], 3);
        assert_eq!(serialized_defaults["xy_clearance_mm"], 0.25);
        assert_eq!(serialized_defaults["wall_mm"], 1.2);
        assert_eq!(serialized_defaults["floor_mm"], 0.8);

        for invalid in [
            json!({"shape":"gridfinity","cells_x":1,"cells_y":1,
                "height_units":3,"xy_clearance_mm":0.25,"compartments_x":2,
                "compartments_y":1,"wall_mm":1.2,"floor_mm":0.8}),
            json!({"shape":"gridfinity","cells_x":1,"cells_y":1,
                "height_units":3,"xy_clearance_mm":0.05,"compartments_x":1,
                "compartments_y":1,"wall_mm":1.2,"floor_mm":0.8}),
            json!({"shape":"gridfinity","cells_x":1,"cells_y":1,
                "height_units":1,"xy_clearance_mm":0.25,"compartments_x":1,
                "compartments_y":1,"wall_mm":1.2,"floor_mm":3.0}),
        ] {
            let recipe: PrintRecipe = serde_json::from_value(invalid).unwrap();
            assert!(!recipe.valid());
        }
    }

    #[test]
    fn dice_tray_recipe_matches_service_bounds_and_preserves_font_selection() {
        let defaults: PrintRecipe = serde_json::from_value(json!({"shape":"dice_tray"})).unwrap();
        assert!(defaults.clone().valid());
        let serialized = serde_json::to_value(defaults).unwrap();
        assert_eq!(serialized["shape"], "dice_tray");
        assert_eq!(serialized["width"], 120.0);
        assert_eq!(serialized["compartments_x"], 2);
        assert_eq!(serialized["compartments_y"], 2);
        assert_eq!(serialized["floor_mm"], 2.0);
        assert_eq!(serialized["theme"], "plain");

        let labeled: PrintRecipe = serde_json::from_value(json!({
            "shape":"dice_tray", "width":100, "depth":80, "height":16,
            "floor_mm":2, "wall_mm":2, "compartments_x":1, "compartments_y":1,
            "theme":"rune",
            "text":"A7", "font":"ibm_plex_sans_medium",
            "text_height":0.8, "text_style":"recessed"
        }))
        .unwrap();
        assert!(labeled.clone().valid());
        let serialized = serde_json::to_value(labeled).unwrap();
        assert_eq!(serialized["text"], "A7");
        assert_eq!(serialized["font"], "ibm_plex_sans_medium");
        assert_eq!(serialized["theme"], "rune");

        let chevron: PrintRecipe = serde_json::from_value(json!({
            "shape":"dice_tray", "theme":"chevron", "width":120, "depth":90,
            "height":16, "floor_mm":2, "wall_mm":2
        }))
        .unwrap();
        assert!(chevron.valid());

        let prompted: PrintRecipe = serde_json::from_value(json!({
            "shape":"dice_tray", "theme_prompt":"Dragon scale armor on the outside",
            "width":100, "depth":80, "height":16, "wall_mm":2,
            "compartments_x":1, "compartments_y":1
        }))
        .unwrap();
        assert!(prompted.clone().valid());
        assert_eq!(
            serde_json::to_value(prompted).unwrap()["theme_prompt"],
            "Dragon scale armor on the outside"
        );

        for invalid in [
            json!({"shape":"dice_tray", "compartments_x":5}),
            json!({"shape":"dice_tray", "width":60, "compartments_x":4,
                   "compartments_y":4}),
            json!({"shape":"dice_tray", "theme":"unknown"}),
            json!({"shape":"dice_tray", "text":"A7", "compartments_x":2}),
            json!({"shape":"dice_tray", "text":"A7", "compartments_x":1,
                   "compartments_y":1, "floor_mm":1.2, "text_height":0.8,
                   "text_style":"recessed"}),
            json!({"shape":"dice_tray", "theme_prompt":""}),
            json!({"shape":"dice_tray", "theme_prompt":"a mysterious fantasy design"}),
            json!({"shape":"dice_tray", "theme_prompt":"wave with dragon scales"}),
            json!({"shape":"dice_tray", "theme":"panel", "theme_prompt":"dragon scales"}),
            json!({"shape":"dice_tray", "theme_prompt":"dragon\nscales"}),
            json!({"shape":"dice_tray", "theme_prompt":"a".repeat(161)}),
        ] {
            let recipe: PrintRecipe = serde_json::from_value(invalid).unwrap();
            assert!(!recipe.valid());
        }
    }

    #[test]
    fn exposes_mesh_orientation_and_archive_operations_without_transforms() {
        assert!(studio_operation_allowed("orient_stl"));
        assert!(studio_operation_allowed("compress_stl"));
        assert!(studio_operation_allowed("compress_glb_batch"));
        assert!(studio_operation_allowed("stl_to_obj"));
        assert!(studio_operation_allowed("obj_to_stl"));
        assert!(studio_operation_allowed("stl_to_ply"));
        assert!(studio_operation_allowed("ply_to_stl"));
        assert!(studio_operation_allowed("obj_to_ply"));
        assert!(studio_operation_allowed("ply_to_obj"));
        assert!(studio_operation_allowed("simplify_stl"));
        assert!(studio_operation_forbids_transform("orient_stl"));
        assert!(studio_operation_forbids_transform("compress_stl"));
        assert!(studio_operation_forbids_transform("compress_glb_batch"));
        assert!(studio_operation_forbids_transform("stl_to_obj"));
        assert!(studio_operation_forbids_transform("obj_to_stl"));
        assert!(studio_operation_forbids_transform("stl_to_ply"));
        assert!(studio_operation_forbids_transform("ply_to_stl"));
        assert!(studio_operation_forbids_transform("obj_to_ply"));
        assert!(studio_operation_forbids_transform("ply_to_obj"));
        assert!(studio_operation_forbids_transform("simplify_stl"));
        assert!(!studio_operation_allowed("arbitrary_operation"));
        assert!(studio_source_path_allowed("analyze_stl", "part.STL"));
        assert!(studio_source_path_allowed(
            "compress_glb_batch",
            "parts.glb"
        ));
        assert!(studio_source_path_allowed(
            "compress_glb_batch",
            "parts.zip"
        ));
        assert!(!studio_source_path_allowed("analyze_stl", "part.glb"));
        assert!(!studio_source_path_allowed(
            "compress_glb_batch",
            "part.stl"
        ));
        assert!(!studio_source_path_allowed(
            "compress_glb_batch",
            "part.zip.exe"
        ));
        assert!(studio_source_path_allowed("ply_to_stl", "mesh.PLY"));
        assert!(studio_source_path_allowed("ply_to_obj", "mesh.PLY"));
        assert!(studio_source_path_allowed("obj_to_stl", "mesh.OBJ"));
        assert!(studio_source_path_allowed("obj_to_ply", "mesh.OBJ"));
        assert!(!studio_source_path_allowed("analyze_stl", "mesh.ply"));
        assert!(!studio_source_path_allowed("obj_to_ply", "mesh.ply"));
        assert!(!studio_source_path_allowed("ply_to_obj", "mesh.obj"));
    }

    #[test]
    fn rejects_invalid_credentials_and_job_ids() {
        assert!(client("short").is_err());
        assert!(client(&format!("{}\n", "x".repeat(32))).is_err());
        assert!(valid_id(&"a1".repeat(16)));
        assert!(!valid_id(&"A".repeat(32)));
        assert!(!valid_id("../health"));
        assert!(!valid_digest("abc"));
        assert!(valid_checkpoint("safe-model.safetensors"));
        assert!(!valid_checkpoint("../model.safetensors"));
        assert!(!valid_checkpoint("model.ckpt"));
    }

    #[test]
    fn workflow_step_ids_match_the_service_path_bounds() {
        assert!(valid_workflow_step_id("analyze_1"));
        assert!(valid_workflow_step_id(&format!("a{}", "b".repeat(31))));
        assert!(!valid_workflow_step_id(""));
        assert!(!valid_workflow_step_id("1step"));
        assert!(!valid_workflow_step_id("step-name"));
        assert!(!valid_workflow_step_id(&format!("a{}", "b".repeat(32))));
    }

    #[test]
    fn style_profiles_save_update_list_and_delete_through_catalog_settings() {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch("CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);")
            .unwrap();
        let profile = GenerationStyleProfile {
            id: "style_product_photo".into(),
            name: "Product photo".into(),
            prompt_suffix: "isolated product, softbox light".into(),
            negative_suffix: "text, watermark".into(),
        };
        assert_eq!(
            edit_style_profiles(&connection, "save", Some(profile.clone()))
                .unwrap()
                .len(),
            1
        );
        assert_eq!(
            edit_style_profiles(&connection, "list", None).unwrap(),
            vec![profile.clone()]
        );
        let updated = GenerationStyleProfile {
            prompt_suffix: "isolated product, neutral studio light".into(),
            ..profile.clone()
        };
        assert_eq!(
            edit_style_profiles(&connection, "save", Some(updated.clone())).unwrap(),
            vec![updated]
        );
        assert!(edit_style_profiles(&connection, "delete", Some(profile))
            .unwrap()
            .is_empty());
        assert!(edit_style_profiles(&connection, "list", None)
            .unwrap()
            .is_empty());
    }

    #[test]
    fn style_profiles_reject_duplicates_and_out_of_bounds_prompt_text() {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch("CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);")
            .unwrap();
        let profile = GenerationStyleProfile {
            id: "style_game_prop".into(),
            name: "Game prop".into(),
            prompt_suffix: "three-quarter game asset".into(),
            negative_suffix: String::new(),
        };
        edit_style_profiles(&connection, "save", Some(profile.clone())).unwrap();
        let duplicate = GenerationStyleProfile {
            id: "style_game_prop_alt".into(),
            name: "GAME PROP".into(),
            ..profile.clone()
        };
        assert!(edit_style_profiles(&connection, "save", Some(duplicate)).is_err());
        let oversized = GenerationStyleProfile {
            prompt_suffix: "x".repeat(513),
            ..profile
        };
        assert!(!oversized.valid());
        assert_eq!(
            append_style_text("a small bowl", "neutral studio view"),
            "a small bowl, neutral studio view"
        );
        assert_eq!(append_style_text("a small bowl", "  "), "a small bowl");
    }

    #[test]
    fn style_profile_application_checks_the_combined_prompt_limit() {
        let profile = GenerationStyleProfile {
            id: "style_studio".into(),
            name: "Studio".into(),
            prompt_suffix: "neutral studio view".into(),
            negative_suffix: "watermark".into(),
        };
        let mut recipe = TextImageRecipe {
            prompt: "x".repeat(2040),
            negative: "y".repeat(1010),
            seed: 0,
            width: 512,
            height: 512,
            steps: 20,
        };
        assert!(!apply_style_profile(&mut recipe, &profile));
    }

    #[test]
    fn validates_text_generation_bounds() {
        let recipe = TextImageRecipe {
            prompt: "cube".into(),
            negative: String::new(),
            seed: 0,
            width: 512,
            height: 512,
            steps: 20,
        };
        assert!(recipe.valid());
        let mut invalid = recipe.clone();
        invalid.width = 513;
        assert!(!invalid.valid());
        invalid = recipe;
        invalid.prompt.push('\0');
        assert!(!invalid.valid());
        assert!(!TextMeshSettings {
            device: "cuda:2".into(),
            resolution: 128,
            seed: 0
        }
        .valid());
        assert!(InpaintSettings {
            prompt: "fill".into(),
            negative: String::new(),
            seed: 0,
            steps: 20
        }
        .valid());
        assert!(!InpaintSettings {
            prompt: "fill".into(),
            negative: String::new(),
            seed: 0,
            steps: 41
        }
        .valid());
        assert!(ImageTransformSettings {
            prompt: "paint".into(),
            negative: String::new(),
            seed: 0,
            steps: 20,
            strength: 0.5
        }
        .valid());
        assert!(!ImageTransformSettings {
            prompt: "paint".into(),
            negative: String::new(),
            seed: 0,
            steps: 20,
            strength: 1.0
        }
        .valid());
    }

    fn image_recipe(template: &str) -> ImageRecipe {
        let (width_mm, base_mm, relief_mm, resolution, invert) = match template {
            "P11" => (100.0, 2.0, 3.0, 64, true),
            "X01" => (60.0, 2.0, 1.5, 64, false),
            "X06" => (120.0, 1.2, 1.8, 96, true),
            _ => (120.0, 2.0, 1.2, 64, false),
        };
        serde_json::from_value(json!({
            "operation":"relief", "width":512, "scale_factor":2,
            "brightness":1.0, "contrast":1.0, "saturation":1.0,
            "key_color":"#00FF00", "tolerance":30,
            "width_mm":width_mm, "base_mm":base_mm, "relief_mm":relief_mm,
            "resolution":resolution, "invert":invert, "normal_strength":1.0,
            "template_id":template, "border_mm":6.0,
            "base_color":"#303030",
            "palette":["#282828", "#E65B3D", "#F4D35E"]
        }))
        .unwrap()
    }

    #[test]
    fn validates_lithophane_magnet_lightbox_and_multicolor_image_settings() {
        for template in ["P11", "P15", "P16", "T55", "X01", "X06", "X07", "X13"] {
            assert!(image_recipe(template).valid(), "{template}");
        }

        let mut invalid = image_recipe("P15");
        invalid.invert = true;
        assert!(!invalid.valid());
        invalid = image_recipe("P15");
        invalid.width_mm = 19.0;
        assert!(!invalid.valid());
        invalid = image_recipe("P16");
        invalid.invert = true;
        assert!(!invalid.valid());
        invalid = image_recipe("P16");
        invalid.width_mm = 29.9;
        assert!(!invalid.valid());

        invalid = image_recipe("X07");
        invalid.palette = vec!["#FFFFFF".into(), "#ffffff".into()];
        assert!(!invalid.valid());
        invalid = image_recipe("X07");
        invalid.resolution = 65;
        assert!(!invalid.valid());
        invalid = image_recipe("X13");
        invalid.resolution = 97;
        assert!(!invalid.valid());
        invalid = image_recipe("X13");
        invalid.relief_mm = 3.1;
        assert!(!invalid.valid());
        invalid = image_recipe("X06");
        invalid.border_mm = 60.0;
        assert!(!invalid.valid());
    }

    #[test]
    fn image_recipe_defaults_new_studio_fields_for_existing_payloads() {
        let mut value = json!({
            "operation":"relief", "width":512, "scale_factor":2,
            "brightness":1.0, "contrast":1.0, "saturation":1.0,
            "key_color":"#00FF00", "tolerance":30,
            "width_mm":100.0, "base_mm":2.0, "relief_mm":3.0,
            "resolution":64, "invert":true, "normal_strength":1.0,
            "template_id":"P11"
        });
        let object = value.as_object_mut().unwrap();
        object.remove("border_mm");
        object.remove("base_color");
        object.remove("palette");
        let recipe: ImageRecipe = serde_json::from_value(value).unwrap();
        assert!(recipe.valid());
        assert_eq!(recipe.border_mm, 6.0);
        assert_eq!(recipe.palette.len(), 3);
        assert_eq!(recipe.magnet_diameter_mm, 6.0);
        assert_eq!(recipe.magnet_depth_mm, 1.5);
        assert_eq!(recipe.magnet_count, 2);
        assert!(!recipe.mounting_holes);
        assert_eq!(recipe.enclosure_depth_mm, 0.0);
        assert_eq!(recipe.cable_exit_width_mm, 0.0);
        assert_eq!(recipe.cable_exit_height_mm, 0.0);
        assert_eq!(recipe.light_strip_width_mm, 0.0);
        assert_eq!(recipe.light_strip_thickness_mm, 0.0);
        assert_eq!(recipe.service_access_width_mm, 0.0);
        assert_eq!(recipe.service_access_height_mm, 0.0);
    }

    #[test]
    fn image_recipe_accepts_x01_and_x06_controls_sent_by_the_ui() {
        let x01: ImageRecipe = serde_json::from_value(json!({
            "operation":"relief", "width":512, "scale_factor":2,
            "brightness":1.0, "contrast":1.0, "saturation":1.0,
            "key_color":"#00FF00", "tolerance":30,
            "width_mm":60.0, "base_mm":2.0, "relief_mm":1.5,
            "resolution":96, "invert":false, "normal_strength":1.0,
            "template_id":"X01", "border_mm":6.0,
            "magnet_diameter_mm":6.0, "magnet_depth_mm":1.5,
            "magnet_count":2, "overlay_text":"Sample Name",
            "overlay_font":"ibm_plex_sans_semibold"
        }))
        .unwrap();
        assert!(x01.valid());
        assert_eq!(x01.overlay_font, "ibm_plex_sans_semibold");
        assert_eq!(
            serde_json::to_value(&x01).unwrap()["overlay_font"],
            "ibm_plex_sans_semibold"
        );
        let mut unsupported_font = x01.clone();
        unsupported_font.overlay_font = "system".into();
        assert!(!unsupported_font.valid());
        let mut unused_font = x01.clone();
        unused_font.overlay_text = None;
        assert!(!unused_font.valid());
        let mut logo_recipe = x01.clone();
        logo_recipe.logo_sha256 = Some("a".repeat(64));
        assert!(logo_recipe.valid());
        logo_recipe.logo_sha256 = Some("invalid".into());
        assert!(!logo_recipe.valid());

        let x06: ImageRecipe = serde_json::from_value(json!({
            "operation":"relief", "width":512, "scale_factor":2,
            "brightness":1.0, "contrast":1.0, "saturation":1.0,
            "key_color":"#00FF00", "tolerance":30,
            "width_mm":120.0, "base_mm":1.2, "relief_mm":1.8,
            "resolution":96, "invert":true, "normal_strength":1.0,
            "template_id":"X06", "border_mm":6.0,
            "mounting_holes":true, "mount_hole_diameter_mm":2.4,
            "enclosure_depth_mm":15.0, "enclosure_wall_mm":2.4,
            "cable_exit_width_mm":8.0, "cable_exit_height_mm":5.0,
            "light_strip_width_mm":8.0, "light_strip_thickness_mm":1.0,
            "service_access_width_mm":24.0, "service_access_height_mm":8.0
        }))
        .unwrap();
        assert!(x06.valid());
        assert_eq!(x06.light_strip_width_mm, 8.0);
        assert_eq!(x06.light_strip_thickness_mm, 1.0);
        assert_eq!(x06.service_access_width_mm, 24.0);
        assert_eq!(x06.service_access_height_mm, 8.0);
        let mut invalid_channel = x06.clone();
        invalid_channel.light_strip_thickness_mm = 1.3;
        assert!(!invalid_channel.valid());
        let mut unpaired_access = x06.clone();
        unpaired_access.service_access_height_mm = 0.0;
        assert!(!unpaired_access.valid());
        let mut access_without_enclosure = x06.clone();
        access_without_enclosure.enclosure_depth_mm = 0.0;
        assert!(!access_without_enclosure.valid());
        let mut invalid = x06;
        invalid.enclosure_depth_mm = 3.0;
        assert!(!invalid.valid());
        invalid = serde_json::from_value(json!({
            "operation":"relief", "width":512, "scale_factor":2,
            "brightness":1.0, "contrast":1.0, "saturation":1.0,
            "key_color":"#00FF00", "tolerance":30,
            "width_mm":120.0, "base_mm":1.2, "relief_mm":1.8,
            "resolution":96, "invert":true, "normal_strength":1.0,
            "template_id":"X06", "enclosure_depth_mm":15.0,
            "cable_exit_width_mm":8.0
        }))
        .unwrap();
        assert!(!invalid.valid());
    }

    #[test]
    fn export_never_overwrites_existing_files() {
        let path =
            std::env::temp_dir().join(format!("meshory-export-test-{}.stl", std::process::id()));
        assert!(!path.exists());
        write_new_stl(&path, b"first").unwrap();
        assert!(write_new_stl(&path, b"second").is_err());
        assert_eq!(fs::read(&path).unwrap(), b"first");
        fs::remove_file(path).unwrap();
    }

    #[test]
    fn import_links_a_new_asset_without_overwriting_or_escaping_sources() {
        let root = std::env::temp_dir().join(format!(
            "meshory-import-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap()
        ));
        fs::create_dir(&root).unwrap();
        let source = root.join("library");
        fs::create_dir(&source).unwrap();
        let mut db = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        db.execute(
            "INSERT INTO sources(id,path,include_subfolders) VALUES(1,?1,0)",
            [source.canonicalize().unwrap().to_str().unwrap()],
        )
        .unwrap();
        db.execute(
            "INSERT INTO assets(id,display_name) VALUES(1,'Original')",
            [],
        )
        .unwrap();
        let job = "a".repeat(32);
        let hash = "b".repeat(64);
        db.execute("INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,1,?2,'transform_stl','{}')", params![job,hash]).unwrap();
        let outside = root.join("outside.stl");
        assert!(save_result(&mut db, &outside, b"copy", &job, &hash, &hash, true, "stl").is_err());
        assert!(!outside.exists());
        let output = source.join("derived.stl");
        assert!(save_result(
            &mut db,
            &output,
            b"copy",
            &job,
            &hash,
            &"c".repeat(64),
            true,
            "stl"
        )
        .is_err());
        let asset = save_result(&mut db, &output, b"copy", &job, &hash, &hash, true, "stl")
            .unwrap()
            .unwrap();
        assert_ne!(asset, 1);
        assert!(save_result(&mut db, &output, b"other", &job, &hash, &hash, true, "stl").is_err());
        assert_eq!(fs::read(output).unwrap(), b"copy");
        assert_eq!(db.query_row("SELECT r.source_asset_id FROM studio_derivations d JOIN studio_runs r ON r.job_id=d.job_id WHERE d.derived_asset_id=?1", [asset], |r| r.get::<_,i64>(0)).unwrap(), 1);
        let image_job = "d".repeat(32);
        db.execute("INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,'image_to_3d','{}')", params![image_job,hash]).unwrap();
        let generated = source.join("generated.glb");
        let generated_id = save_result(
            &mut db, &generated, b"glTF", &image_job, &hash, &hash, true, "glb",
        )
        .unwrap()
        .unwrap();
        assert_eq!(
            db.query_row(
                "SELECT format FROM file_locations WHERE asset_id=?1",
                [generated_id],
                |r| r.get::<_, String>(0)
            )
            .unwrap(),
            "glb"
        );
        let text_job = "e".repeat(32);
        db.execute("INSERT INTO studio_runs(job_id,source_sha256,operation,parameters) VALUES(?1,?2,'text_to_3d','{}')", params![text_job,hash]).unwrap();
        assert!(save_result(
            &mut db,
            &source.join("text.glb"),
            b"glTF",
            &text_job,
            &hash,
            &hash,
            true,
            "glb"
        )
        .unwrap()
        .is_some());
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
}
