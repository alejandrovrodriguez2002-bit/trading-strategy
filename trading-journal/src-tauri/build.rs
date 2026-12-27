/// Únicos comandos que la interfaz puede invocar. Los permisos están en `capabilities/main.json`.
const COMMANDS: &[&str] = &[
    "app_status",
    "create_vault",
    "recover_vault",
    "recovery_code",
    "retry_start",
    "get_overview",
    "get_settings",
    "save_settings",
    "get_about",
];

fn main() {
    let manifest = tauri_build::AppManifest::new().commands(COMMANDS);
    tauri_build::try_build(tauri_build::Attributes::new().app_manifest(manifest))
        .expect("no se pudo preparar la compilación de Tauri");
}
