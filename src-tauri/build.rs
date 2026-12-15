fn main() {
    println!("cargo:rerun-if-env-changed=MODELVAULT_UPDATES_ENABLED");
    tauri_build::build()
}
