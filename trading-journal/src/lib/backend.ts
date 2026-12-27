import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";

export type AppStatus =
  | { state: "starting" }
  | { state: "needs_setup"; previous_key: boolean }
  | { state: "needs_recovery" }
  | { state: "ready" }
  | { state: "failed"; code: string };

export interface Overview {
  accounts: number;
  closed_trades: number;
  open_trades: number;
  screenshots: number;
  voice_notes: number;
}

export interface Settings {
  timezone: string | null;
  recovery_code_saved: boolean;
}

export interface About {
  version: string;
  schema_version: string;
  data_dir: string;
}

export const backend = {
  status: () => invoke<AppStatus>("app_status"),
  onStatusChange: (callback: () => void) => listen("status-changed", callback),
  createVault: () => invoke<undefined>("create_vault"),
  recoverVault: (code: string) => invoke<undefined>("recover_vault", { code }),
  recoveryCode: () => invoke<string>("recovery_code"),
  retry: () => invoke<undefined>("retry_start"),
  overview: () => invoke<Overview>("get_overview"),
  settings: () => invoke<Settings>("get_settings"),
  saveSettings: (settings: Settings) => invoke<Settings>("save_settings", { settings }),
  about: () => invoke<About>("get_about"),
};

const MESSAGES: Record<string, string> = {
  invalid_code: "El código no es válido. Revisa que esté completo y sin letras cambiadas.",
  wrong_key: "El código es válido, pero no corresponde a esta base de datos.",
  newer_schema: "Esta base la creó una versión más reciente. Actualiza la aplicación para abrirla.",
  database_failed: "No se pudo abrir la base de datos. El detalle técnico está en el registro local.",
  service_not_found: "Falta el servicio de análisis. Reinstala la aplicación.",
  service_timeout: "El servicio de análisis tardó demasiado en arrancar.",
  service_unavailable: "El servicio de análisis dejó de responder.",
  key_store_failed: "Windows no permitió usar el Administrador de credenciales.",
  database_exists: "Ya existe una base de datos en este equipo.",
  database_missing: "No hay ninguna base de datos que recuperar en este equipo.",
};

export function errorMessage(error: unknown): string {
  return MESSAGES[String(error)] ?? "Ocurrió un error inesperado.";
}
