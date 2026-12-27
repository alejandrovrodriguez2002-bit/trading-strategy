import { useId } from "react";
import { RecoveryCode } from "../components/RecoveryCode";
import { ErrorNote, Page, Panel } from "../components/ui";
import { errorMessage } from "../lib/backend";
import { systemTimeZone } from "../lib/calendar";
import { useAbout, useSaveSettings, useSettings } from "../lib/queries";

export function SettingsPage() {
  const { data: settings, error } = useSettings();
  const { data: about } = useAbout();
  const save = useSaveSettings();
  const selectId = useId();
  const failure = error ?? save.error;

  return (
    <Page title="Configuración">
      {failure && <ErrorNote>{errorMessage(failure)}</ErrorNote>}
      <Panel title="Zona horaria">
        <label htmlFor={selectId} className="text-muted">
          Define a qué día pertenece cada operación en el calendario y los reportes.
        </label>
        <select
          id={selectId}
          className="w-80 rounded-lg border border-line bg-raised px-3 py-2"
          disabled={!settings || save.isPending}
          value={settings?.timezone ?? ""}
          onChange={(event) => settings && save.mutate({ ...settings, timezone: event.target.value || null })}
        >
          <option value="">La de Windows ({systemTimeZone()})</option>
          {Intl.supportedValuesOf("timeZone").map((zone) => (
            <option key={zone}>{zone}</option>
          ))}
        </select>
      </Panel>

      <Panel title="Código de recuperación">
        <p className="max-w-2xl text-muted">
          Es la clave de tu base. Lo necesitas para abrir tus datos en otro equipo o si reinstalas Windows. Quien lo
          tenga, junto con tus archivos, puede leer tu journal.
        </p>
        <RecoveryCode />
      </Panel>

      <Panel title="Acerca de">
        <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-2">
          <dt className="text-muted">Versión</dt>
          <dd>{about?.version ?? "—"}</dd>
          <dt className="text-muted">Esquema de datos</dt>
          <dd>{about?.schema_version ?? "—"}</dd>
          <dt className="text-muted">Carpeta de datos</dt>
          <dd className="break-all select-all">{about?.data_dir ?? "—"}</dd>
        </dl>
      </Panel>
    </Page>
  );
}
