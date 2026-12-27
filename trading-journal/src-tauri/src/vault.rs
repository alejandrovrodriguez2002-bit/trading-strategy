//! Apertura de la base: decide si hay que crearla, recuperarla o abrirla.

use crate::{
    key_store::KeyStore,
    recovery::{self, Key},
    service::{Endpoint, Launch, Service},
};
use serde::Serialize;
use std::{path::PathBuf, sync::Mutex};

const DATABASE_NAME: &str = "journal.db";

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(tag = "state", rename_all = "snake_case")]
pub enum Status {
    Starting,
    NeedsSetup { previous_key: bool },
    NeedsRecovery,
    Ready,
    Failed { code: String },
}

struct State {
    status: Status,
    service: Option<Service>,
}

pub struct Vault {
    pub data_dir: PathBuf,
    launch: Launch,
    keys: Box<dyn KeyStore>,
    state: Mutex<State>,
    /// Impide que dos aperturas ocurran a la vez.
    opening: Mutex<()>,
}

impl Vault {
    pub fn new(data_dir: PathBuf, launch: Launch, keys: Box<dyn KeyStore>) -> Self {
        let state = State { status: Status::Starting, service: None };
        Self { data_dir, launch, keys, state: Mutex::new(state), opening: Mutex::new(()) }
    }

    pub fn status(&self) -> Status {
        self.lock().status.clone()
    }

    pub fn endpoint(&self) -> Result<Endpoint, String> {
        let state = self.lock();
        let service = state.service.as_ref().ok_or("service_unavailable")?;
        Ok(service.endpoint.clone())
    }

    /// Abre la base si existe y se conoce su clave.
    pub fn open(&self) {
        let _opening = self.opening.lock().unwrap_or_else(|e| e.into_inner());
        self.close();
        self.set_status(Status::Starting);
        let status = match (self.keys.load(), self.database_exists()) {
            (Err(_), _) => Status::Failed { code: "key_store_failed".into() },
            (Ok(key), false) => Status::NeedsSetup { previous_key: key.is_some() },
            (Ok(None), true) => Status::NeedsRecovery,
            (Ok(Some(key)), true) => match self.start(&key) {
                Ok(()) => return,
                Err(code) if code == "wrong_key" => Status::NeedsRecovery,
                Err(code) => Status::Failed { code },
            },
        };
        self.set_status(status);
    }

    /// Crea una base nueva. Conserva la clave anterior si la hay, para no invalidar copias previas.
    pub fn create(&self) -> Result<(), String> {
        let _opening = self.opening.lock().unwrap_or_else(|e| e.into_inner());
        if self.database_exists() {
            return Err("database_exists".into());
        }
        let key = match self.keys.load().map_err(|_| "key_store_failed")? {
            Some(key) => key,
            None => {
                let mut key: Key = [0; recovery::KEY_BYTES];
                getrandom::fill(&mut key).map_err(|_| "key_store_failed")?;
                // Primero la clave: una base cuya clave se perdió no se puede abrir.
                self.keys.save(&key).map_err(|_| "key_store_failed")?;
                key
            }
        };
        self.start(&key)
    }

    pub fn recover(&self, code: &str) -> Result<(), String> {
        let _opening = self.opening.lock().unwrap_or_else(|e| e.into_inner());
        let key = recovery::decode(code).ok_or("invalid_code")?;
        if !self.database_exists() {
            return Err("database_missing".into());
        }
        // La clave solo se guarda después de comprobar que abre la base.
        self.start(&key)?;
        self.keys.save(&key).map_err(|_| "key_store_failed".into())
    }

    pub fn recovery_code(&self) -> Result<String, String> {
        let key = self.keys.load().map_err(|_| "key_store_failed")?;
        key.map(|key| recovery::encode(&key)).ok_or_else(|| "key_store_failed".into())
    }

    /// Detiene el servicio y espera a que termine.
    pub fn close(&self) {
        let service = self.lock().service.take();
        drop(service);
    }

    fn start(&self, key: &Key) -> Result<(), String> {
        let service = Service::start(&self.launch, &self.data_dir, key)?;
        let mut state = self.lock();
        state.service = Some(service);
        state.status = Status::Ready;
        Ok(())
    }

    fn database_exists(&self) -> bool {
        self.data_dir.join(DATABASE_NAME).exists()
    }

    fn set_status(&self, status: Status) {
        self.lock().status = status;
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(|e| e.into_inner())
    }
}
