import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { HashRouter, Navigate, Route, Routes } from "react-router";
import { Shell } from "./components/Shell";
import { backend } from "./lib/backend";
import { useSettings } from "./lib/queries";
import { Calendar } from "./pages/Calendar";
import { Dashboard } from "./pages/Dashboard";
import { SettingsPage } from "./pages/SettingsPage";
import { Statistics } from "./pages/Statistics";
import { Upcoming, UPCOMING } from "./pages/Upcoming";
import { Failed, Recover, SaveRecoveryCode, Setup, Starting } from "./pages/Welcome";

function Journal() {
  const { data: settings, error } = useSettings();
  if (error) return <Failed code={String(error)} />;
  if (!settings) return <Starting />;
  if (!settings.recovery_code_saved) return <SaveRecoveryCode settings={settings} />;
  return (
    <HashRouter>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<Dashboard />} />
          <Route path="calendario" element={<Calendar />} />
          <Route path="estadisticas" element={<Statistics />} />
          {UPCOMING.map((section) => (
            <Route key={section.path} path={section.path} element={<Upcoming {...section} />} />
          ))}
          <Route path="configuracion" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </HashRouter>
  );
}

export function App() {
  const client = useQueryClient();
  const { data: status, error } = useQuery({ queryKey: ["status"], queryFn: backend.status });

  useEffect(() => {
    const listening = backend.onStatusChange(() => void client.resetQueries());
    // El estado pudo cambiar antes de que el oyente quedara registrado.
    void listening.then(() => client.invalidateQueries({ queryKey: ["status"] }));
    return () => void listening.then((stop) => stop());
  }, [client]);

  if (error) return <Failed code={String(error)} />;
  switch (status?.state) {
    case "needs_setup":
      return <Setup previousKey={status.previous_key} />;
    case "needs_recovery":
      return <Recover />;
    case "ready":
      return <Journal />;
    case "failed":
      return <Failed code={status.code} />;
    default:
      return <Starting />;
  }
}
