//! Dónde se guarda la clave de la base.

use crate::recovery::Key;

pub trait KeyStore: Send + Sync {
    fn load(&self) -> Result<Option<Key>, KeyStoreError>;
    fn save(&self, key: &Key) -> Result<(), KeyStoreError>;
}

#[derive(Debug)]
pub struct KeyStoreError;

/// Administrador de credenciales de Windows.
#[cfg(windows)]
pub struct WindowsKeyStore {
    pub service: &'static str,
}

#[cfg(windows)]
impl WindowsKeyStore {
    fn entry(&self) -> Result<keyring::Entry, KeyStoreError> {
        keyring::Entry::new(self.service, "database-key").map_err(|_| KeyStoreError)
    }
}

#[cfg(windows)]
impl KeyStore for WindowsKeyStore {
    fn load(&self) -> Result<Option<Key>, KeyStoreError> {
        match self.entry()?.get_secret() {
            Ok(secret) => secret.try_into().map(Some).map_err(|_| KeyStoreError),
            Err(keyring::Error::NoEntry) => Ok(None),
            Err(_) => Err(KeyStoreError),
        }
    }

    fn save(&self, key: &Key) -> Result<(), KeyStoreError> {
        self.entry()?.set_secret(key).map_err(|_| KeyStoreError)
    }
}

/// Archivo sin cifrar para desarrollar en Linux o macOS. No existe en la versión distribuida.
#[cfg(all(not(windows), debug_assertions))]
pub struct DevelopmentKeyStore {
    pub path: std::path::PathBuf,
}

#[cfg(all(not(windows), debug_assertions))]
impl KeyStore for DevelopmentKeyStore {
    fn load(&self) -> Result<Option<Key>, KeyStoreError> {
        match std::fs::read(&self.path) {
            Ok(bytes) => bytes.try_into().map(Some).map_err(|_| KeyStoreError),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(None),
            Err(_) => Err(KeyStoreError),
        }
    }

    fn save(&self, key: &Key) -> Result<(), KeyStoreError> {
        std::fs::write(&self.path, key).map_err(|_| KeyStoreError)
    }
}

#[cfg(all(not(windows), not(debug_assertions)))]
compile_error!("La versión distribuida solo admite Windows");

#[cfg(all(test, windows))]
mod tests {
    use super::*;

    #[test]
    fn windows_credential_manager_round_trip() {
        let store = WindowsKeyStore { service: "trading-journal-test" };
        let _ = store.entry().unwrap().delete_credential();
        assert_eq!(store.load().unwrap(), None);
        store.save(&[9; 32]).unwrap();
        assert_eq!(store.load().unwrap(), Some([9; 32]));
        store.entry().unwrap().delete_credential().unwrap();
    }
}
