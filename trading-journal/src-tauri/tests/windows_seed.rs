//! Prepara un journal en la cuenta de Windows actual para la prueba del instalador en CI.
//! Está ignorada por defecto: escribe en el Administrador de credenciales y en la carpeta real.
#![cfg(windows)]

use trading_journal_lib::{key_store::WindowsKeyStore, service::Launch, vault::Vault};

#[test]
#[ignore = "solo para CI: modifica la cuenta de Windows"]
fn seed_installed_journal() {
    assert!(std::env::var_os("CI").is_some(), "solo se ejecuta en CI");
    let program = std::env::var_os("TIJ_SERVICE_EXE").expect("TIJ_SERVICE_EXE").into();
    let local = std::env::var_os("LOCALAPPDATA").expect("LOCALAPPDATA");
    let data_dir = std::path::Path::new(&local).join("com.tradingintelligence.journal");
    std::fs::create_dir_all(&data_dir).unwrap();
    let keys = WindowsKeyStore { service: "com.tradingintelligence.journal" };
    let vault = Vault::new(data_dir, Launch { program, args: vec![] }, Box::new(keys));
    vault.create().unwrap();
}
