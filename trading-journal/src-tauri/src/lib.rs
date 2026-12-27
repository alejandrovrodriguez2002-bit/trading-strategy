pub mod client;
pub mod key_store;
pub mod recovery;
pub mod service;
pub mod vault;

use reqwest::Method;
use serde_json::{Value, json};
use service::Launch;
use std::{path::Path, sync::Arc};
use tauri::{AppHandle, Emitter, Manager, RunEvent, State};
use vault::{Status, Vault};

type SharedVault = Arc<Vault>;

/// Ejecuta trabajo bloqueante fuera del hilo de la interfaz y avisa de que el estado cambió.
async fn change_vault(
    app: AppHandle,
    vault: SharedVault,
    work: impl FnOnce(&Vault) -> Result<(), String> + Send + 'static,
) -> Result<(), String> {
    let result = tauri::async_runtime::spawn_blocking(move || work(&vault))
        .await
        .map_err(|_| "service_unavailable")?;
    let _ = app.emit("status-changed", ());
    result
}

#[tauri::command]
fn app_status(vault: State<'_, SharedVault>) -> Status {
    vault.status()
}

#[tauri::command]
async fn create_vault(app: AppHandle, vault: State<'_, SharedVault>) -> Result<(), String> {
    change_vault(app, vault.inner().clone(), Vault::create).await
}

#[tauri::command]
async fn recover_vault(
    app: AppHandle,
    vault: State<'_, SharedVault>,
    code: String,
) -> Result<(), String> {
    change_vault(app, vault.inner().clone(), move |vault| vault.recover(&code)).await
}

#[tauri::command]
async fn retry_start(app: AppHandle, vault: State<'_, SharedVault>) -> Result<(), String> {
    change_vault(app, vault.inner().clone(), |vault| {
        vault.open();
        Ok(())
    })
    .await
}

#[tauri::command]
fn recovery_code(vault: State<'_, SharedVault>) -> Result<String, String> {
    vault.recovery_code()
}

#[tauri::command]
async fn get_overview(vault: State<'_, SharedVault>) -> Result<Value, String> {
    client::call(&vault.endpoint()?, Method::GET, "/v1/overview", None).await
}

#[tauri::command]
async fn get_settings(vault: State<'_, SharedVault>) -> Result<Value, String> {
    client::call(&vault.endpoint()?, Method::GET, "/v1/settings", None).await
}

#[tauri::command]
async fn save_settings(vault: State<'_, SharedVault>, settings: Value) -> Result<Value, String> {
    client::call(&vault.endpoint()?, Method::PUT, "/v1/settings", Some(settings)).await
}

#[tauri::command]
async fn get_about(vault: State<'_, SharedVault>) -> Result<Value, String> {
    let mut about = client::call(&vault.endpoint()?, Method::GET, "/v1/health", None).await?;
    about["data_dir"] = json!(vault.data_dir);
    Ok(about)
}

/// En desarrollo usa el entorno virtual del repositorio; en la versión instalada, el ejecutable incluido.
fn service_launch(resource_dir: &Path) -> Launch {
    if cfg!(debug_assertions) {
        let venv = Path::new(env!("CARGO_MANIFEST_DIR")).join("../service/.venv");
        let python = if cfg!(windows) { "Scripts/python.exe" } else { "bin/python" };
        Launch { program: venv.join(python), args: vec!["-m".into(), "tij_service".into()] }
    } else {
        let name = if cfg!(windows) { "tij-service.exe" } else { "tij-service" };
        Launch { program: resource_dir.join("service").join(name), args: vec![] }
    }
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.set_focus();
            }
        }))
        .setup(|app| {
            let data_dir = app.path().app_local_data_dir()?;
            std::fs::create_dir_all(&data_dir)?;
            #[cfg(windows)]
            let keys = key_store::WindowsKeyStore { service: "com.tradingintelligence.journal" };
            #[cfg(not(windows))]
            let keys = key_store::DevelopmentKeyStore { path: data_dir.join("development.key") };
            let launch = service_launch(&app.path().resource_dir()?);
            let vault: SharedVault = Arc::new(Vault::new(data_dir, launch, Box::new(keys)));
            app.manage(vault.clone());
            let handle = app.handle().clone();
            std::thread::spawn(move || {
                vault.open();
                let _ = handle.emit("status-changed", ());
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            app_status,
            create_vault,
            recover_vault,
            recovery_code,
            retry_start,
            get_overview,
            get_settings,
            save_settings,
            get_about
        ])
        .build(tauri::generate_context!())
        .expect("no se pudo iniciar la aplicación")
        .run(|app, event| {
            if let RunEvent::Exit = event
                && let Some(vault) = app.try_state::<SharedVault>()
            {
                vault.close();
            }
        });
}
