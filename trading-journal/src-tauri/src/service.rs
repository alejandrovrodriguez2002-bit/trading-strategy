//! Ciclo de vida del servicio Python. El protocolo está descrito en `service/src/tij_service/__main__.py`.

use crate::recovery::Key;
use data_encoding::HEXLOWER;
use serde::Deserialize;
use std::{
    ffi::OsString,
    io::{BufRead, BufReader, Write},
    path::{Path, PathBuf},
    process::{Child, ChildStdin, Command, Stdio},
    sync::mpsc,
    thread,
    time::{Duration, Instant},
};

const START_TIMEOUT: Duration = Duration::from_secs(60);
const STOP_TIMEOUT: Duration = Duration::from_secs(5);

#[derive(Clone, Debug)]
pub struct Launch {
    pub program: PathBuf,
    pub args: Vec<OsString>,
}

/// Dirección y token para hablar con el servicio.
#[derive(Clone)]
pub struct Endpoint {
    pub port: u16,
    pub token: String,
}

pub struct Service {
    child: Child,
    stdin: Option<ChildStdin>,
    pub endpoint: Endpoint,
}

#[derive(Deserialize)]
struct StartupReply {
    port: Option<u16>,
    error: Option<String>,
}

impl Service {
    /// Arranca el servicio y espera a que acepte peticiones. El error es un código para la interfaz.
    pub fn start(launch: &Launch, data_dir: &Path, key: &Key) -> Result<Self, String> {
        let mut token = [0u8; 32];
        getrandom::fill(&mut token).map_err(|_| "service_unavailable")?;
        let token = HEXLOWER.encode(&token);

        let mut command = Command::new(&launch.program);
        command
            .args(&launch.args)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            command.creation_flags(CREATE_NO_WINDOW);
        }
        let mut child = command.spawn().map_err(|_| "service_not_found")?;
        let stdin = child.stdin.take();
        let stdout = child.stdout.take();
        // Desde aquí, cualquier salida temprana detiene el proceso a través de `Drop`.
        let mut service = Self { child, stdin, endpoint: Endpoint { port: 0, token } };

        let message = serde_json::json!({
            "token": service.endpoint.token,
            "key": HEXLOWER.encode(key),
            "data_dir": data_dir,
        });
        let input = service.stdin.as_mut().ok_or("service_unavailable")?;
        writeln!(input, "{message}")
            .and_then(|()| input.flush())
            .map_err(|_| "service_unavailable")?;

        let (sender, receiver) = mpsc::channel();
        let stdout = stdout.ok_or("service_unavailable")?;
        thread::spawn(move || {
            let mut line = String::new();
            let _ = BufReader::new(stdout).read_line(&mut line);
            let _ = sender.send(line);
        });
        let line = receiver.recv_timeout(START_TIMEOUT).map_err(|_| "service_timeout")?;
        let reply: StartupReply = serde_json::from_str(&line).map_err(|_| "service_unavailable")?;
        match reply {
            StartupReply { error: Some(code), .. } => Err(code),
            StartupReply { port: Some(port), .. } => {
                service.endpoint.port = port;
                Ok(service)
            }
            _ => Err("service_unavailable".into()),
        }
    }
}

impl Drop for Service {
    /// Cierra stdin, que es la señal de salida, y solo mata el proceso si no obedece.
    fn drop(&mut self) {
        drop(self.stdin.take());
        let deadline = Instant::now() + STOP_TIMEOUT;
        while Instant::now() < deadline {
            if !matches!(self.child.try_wait(), Ok(None)) {
                return;
            }
            thread::sleep(Duration::from_millis(25));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}
