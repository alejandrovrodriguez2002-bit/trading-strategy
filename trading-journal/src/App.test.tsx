import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { AppStatus, Settings } from "./lib/backend";

const { invoke } = vi.hoisted(() => ({ invoke: vi.fn() }));
vi.mock("@tauri-apps/api/core", () => ({ invoke }));
vi.mock("@tauri-apps/api/event", () => ({ listen: () => Promise.resolve(() => undefined) }));

const EMPTY = { accounts: 0, closed_trades: 0, open_trades: 0, screenshots: 0, voice_notes: 0 };
let settings: Settings;

function start(status: AppStatus, overrides: Record<string, () => unknown> = {}) {
  invoke.mockImplementation(async (command: string, args?: { settings: Settings }) => {
    if (overrides[command]) return overrides[command]();
    switch (command) {
      case "app_status":
        return status;
      case "get_settings":
        return settings;
      case "save_settings":
        return (settings = args?.settings ?? settings);
      case "get_overview":
        return EMPTY;
      case "get_about":
        return { version: "0.1.0", schema_version: "0001", data_dir: "C:\\datos" };
      case "recovery_code":
        return "AAAA-BBBB";
      default:
        return undefined;
    }
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  );
  return userEvent.setup();
}

beforeEach(() => {
  settings = { timezone: "America/Mexico_City", recovery_code_saved: true };
  window.location.hash = "";
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("el dashboard vacío no muestra ninguna cifra", async () => {
  start({ state: "ready" });
  expect(await screen.findAllByText("Conecta una cuenta para verlo")).toHaveLength(5);
  for (const value of screen.getAllByLabelText("Sin dato")) expect(value).toHaveTextContent("—");
  expect(screen.queryByText(/\d\s?%|[$€]\s?\d/)).not.toBeInTheDocument();
});

it("la navegación abre todas las secciones", async () => {
  const user = start({ state: "ready" });
  const nav = await screen.findByRole("navigation", { name: "Principal" });
  const titles: Record<string, string | RegExp> = {
    Calendario: / de \d{4}$/,
    Trades: "Trades",
    Estadísticas: "Estadísticas",
    Errores: "Análisis de errores",
    Capturas: "Capturas",
    "Notas de voz": "Notas de voz",
    Reportes: "Reportes",
    Configuración: "Configuración",
    Dashboard: "Dashboard",
  };
  for (const [link, title] of Object.entries(titles)) {
    await user.click(within(nav).getByRole("link", { name: link }));
    expect(screen.getByRole("heading", { level: 1, name: title })).toBeInTheDocument();
  }
});

it("no deja entrar hasta confirmar que se guardó el código", async () => {
  settings.recovery_code_saved = false;
  const user = start({ state: "ready" });
  const go = await screen.findByRole("button", { name: "Continuar" });
  expect(go).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Mostrar código de recuperación" }));
  expect(await screen.findByLabelText("Código de recuperación")).toHaveTextContent("AAAA-BBBB");
  await user.click(screen.getByRole("checkbox"));
  await user.click(go);
  expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
});

it("ofrece crear el journal la primera vez", async () => {
  const user = start({ state: "needs_setup", previous_key: false });
  await user.click(await screen.findByRole("button", { name: "Crear journal" }));
  expect(invoke).toHaveBeenCalledWith("create_vault");
});

it("avisa si falta el archivo de una base que ya existía", async () => {
  start({ state: "needs_setup", previous_key: true });
  expect(await screen.findByText("No encuentro tu base de datos")).toBeInTheDocument();
});

it("explica un código de recuperación incorrecto", async () => {
  const user = start({ state: "needs_recovery" }, { recover_vault: () => Promise.reject("invalid_code") });
  await user.type(await screen.findByLabelText("Código de recuperación"), "XXXX");
  await user.click(screen.getByRole("button", { name: "Abrir journal" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("El código no es válido");
});

it("muestra el fallo de arranque y permite reintentar", async () => {
  const user = start({ state: "failed", code: "newer_schema" });
  expect(await screen.findByRole("alert")).toHaveTextContent("versión más reciente");
  await user.click(screen.getByRole("button", { name: "Reintentar" }));
  expect(invoke).toHaveBeenCalledWith("retry_start");
});

it("guarda la zona horaria elegida", async () => {
  const user = start({ state: "ready" });
  await user.click(await screen.findByRole("link", { name: "Configuración" }));
  await user.selectOptions(await screen.findByRole("combobox"), "Europe/Madrid");
  expect(settings).toEqual({ timezone: "Europe/Madrid", recovery_code_saved: true });
});
