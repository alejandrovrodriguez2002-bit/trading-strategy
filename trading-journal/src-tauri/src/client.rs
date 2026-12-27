//! Peticiones al servicio local. La interfaz nunca ve el puerto ni el token.

use crate::service::Endpoint;
use reqwest::{Client, Method};
use serde_json::Value;
use std::time::Duration;

pub async fn call(
    endpoint: &Endpoint,
    method: Method,
    path: &str,
    body: Option<Value>,
) -> Result<Value, String> {
    // `no_proxy`: un proxy del sistema no debe ver tráfico local.
    let client = Client::builder()
        .no_proxy()
        .timeout(Duration::from_secs(30))
        .build()
        .map_err(|_| "service_unavailable")?;
    let url = format!("http://127.0.0.1:{}{path}", endpoint.port);
    let mut request = client.request(method, url).bearer_auth(&endpoint.token);
    if let Some(body) = body {
        request = request.json(&body);
    }
    let response = request.send().await.map_err(|_| "service_unavailable")?;
    if !response.status().is_success() {
        return Err("request_failed".into());
    }
    response.json().await.map_err(|_| "service_unavailable".into())
}
