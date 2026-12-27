//! Integración entre el núcleo y el servicio Python real.

use reqwest::Method;
use serde_json::json;
use std::{
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
};
use trading_journal_lib::{
    client,
    key_store::{KeyStore, KeyStoreError},
    recovery::{self, Key},
    service::Launch,
    vault::{Status, Vault},
};

#[derive(Clone, Default)]
struct MemoryKeys(Arc<Mutex<Option<Key>>>);

impl KeyStore for MemoryKeys {
    fn load(&self) -> Result<Option<Key>, KeyStoreError> {
        Ok(*self.0.lock().unwrap())
    }
    fn save(&self, key: &Key) -> Result<(), KeyStoreError> {
        *self.0.lock().unwrap() = Some(*key);
        Ok(())
    }
}

/// `TIJ_SERVICE_EXE` repite las pruebas con el ejecutable empaquetado.
fn launch() -> Launch {
    if let Some(program) = std::env::var_os("TIJ_SERVICE_EXE") {
        return Launch { program: program.into(), args: vec![] };
    }
    let python = if cfg!(windows) { "Scripts/python.exe" } else { "bin/python" };
    let program = Path::new(env!("CARGO_MANIFEST_DIR")).join("../service/.venv").join(python);
    Launch { program, args: vec!["-m".into(), "tij_service".into()] }
}

fn vault(dir: &Path, keys: &MemoryKeys) -> Vault {
    Vault::new(dir.to_path_buf(), launch(), Box::new(keys.clone()))
}

fn call(vault: &Vault, method: Method, body: Option<serde_json::Value>) -> serde_json::Value {
    let endpoint = vault.endpoint().unwrap();
    tauri::async_runtime::block_on(client::call(&endpoint, method, "/v1/settings", body)).unwrap()
}

#[test]
fn create_close_and_reopen_keeps_data() {
    let dir = tempfile::tempdir().unwrap();
    let keys = MemoryKeys::default();
    let first = vault(dir.path(), &keys);
    first.open();
    assert_eq!(first.status(), Status::NeedsSetup { previous_key: false });
    first.create().unwrap();
    assert_eq!(first.status(), Status::Ready);
    assert_eq!(first.create(), Err("database_exists".into()));

    let settings = json!({"timezone": "America/Mexico_City", "recovery_code_saved": true});
    call(&first, Method::PUT, Some(settings.clone()));
    let port = first.endpoint().unwrap().port;
    first.close();
    assert!(std::net::TcpStream::connect(("127.0.0.1", port)).is_err(), "el servicio sigue vivo");

    let second = vault(dir.path(), &keys);
    second.open();
    assert_eq!(second.status(), Status::Ready);
    assert_eq!(call(&second, Method::GET, None), settings);
}

#[test]
fn recovers_with_the_code_when_windows_lost_the_key() {
    let dir = tempfile::tempdir().unwrap();
    let original = vault(dir.path(), &MemoryKeys::default());
    original.create().unwrap();
    let code = original.recovery_code().unwrap();
    original.close();

    let keys = MemoryKeys::default();
    let restored = vault(dir.path(), &keys);
    restored.open();
    assert_eq!(restored.status(), Status::NeedsRecovery);
    assert_eq!(restored.recover("no es un código"), Err("invalid_code".into()));
    assert_eq!(restored.recover(&recovery::encode(&[1; 32])), Err("wrong_key".into()));
    assert_eq!(keys.load().unwrap(), None, "no debe guardar una clave que no abre la base");
    restored.recover(&code).unwrap();
    assert_eq!(restored.status(), Status::Ready);
    assert_eq!(restored.recovery_code().unwrap(), code);
}

#[test]
fn missing_database_is_reported_and_never_recreated_silently() {
    let dir = tempfile::tempdir().unwrap();
    let keys = MemoryKeys::default();
    keys.save(&[5; 32]).unwrap();
    let vault = vault(dir.path(), &keys);
    vault.open();
    assert_eq!(vault.status(), Status::NeedsSetup { previous_key: true });
    assert!(!dir.path().join("journal.db").exists());
    assert_eq!(vault.recover(&recovery::encode(&[5; 32])), Err("database_missing".into()));
}

#[test]
fn missing_service_is_reported() {
    let dir = tempfile::tempdir().unwrap();
    let launch = Launch { program: PathBuf::from("no-existe"), args: vec![] };
    let vault = Vault::new(dir.path().to_path_buf(), launch, Box::new(MemoryKeys::default()));
    assert_eq!(vault.create(), Err("service_not_found".into()));
}
