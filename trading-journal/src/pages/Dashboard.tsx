import { BarChart3, ListOrdered, Plug, TrendingUp } from "lucide-react";
import { MonthGrid } from "../components/MonthGrid";
import { EmptyState, ErrorNote, Page, Panel } from "../components/ui";
import { errorMessage, type Overview } from "../lib/backend";
import { dayIn, monthName } from "../lib/calendar";
import { useOverview, useTimeZone } from "../lib/queries";

const METRICS = ["P&L neto", "Win rate", "Expectativa", "R promedio", "Drawdown máximo"];

/** Explica por qué no hay cifra. Nunca se sustituye por cero. */
function reasonWithoutValue(overview: Overview | undefined): string {
  if (!overview) return "Leyendo la base local";
  if (overview.accounts === 0) return "Conecta una cuenta para verlo";
  if (overview.closed_trades === 0) return "Sin operaciones cerradas";
  return "Cálculo no disponible en esta versión";
}

export function Dashboard() {
  const { data: overview, error, refetch } = useOverview();
  const timeZone = useTimeZone();
  const month = dayIn(timeZone, new Date());
  const reason = reasonWithoutValue(overview);

  return (
    <Page title="Dashboard">
      {error && (
        <ErrorNote>
          {errorMessage(error)}{" "}
          <button type="button" className="underline" onClick={() => void refetch()}>
            Reintentar
          </button>
        </ErrorNote>
      )}
      {overview?.accounts === 0 && (
        <div className="flex items-center gap-4 rounded-xl border border-accent/50 bg-accent/10 px-5 py-4">
          <Plug aria-hidden className="size-5 shrink-0 text-accent" />
          <p>
            <span className="font-medium">Tu journal está vacío.</span>{" "}
            <span className="text-muted">
              La conexión de solo lectura con Capital.com y el registro manual llegan en la fase 2.
            </span>
          </p>
        </div>
      )}

      <dl className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        {METRICS.map((name) => (
          <div key={name} className="flex flex-col gap-1 rounded-xl border border-line bg-surface p-5">
            <dt className="text-muted">{name}</dt>
            <dd className="flex flex-col gap-1">
              <span aria-label="Sin dato" className="text-2xl font-semibold text-muted">
                —
              </span>
              <span className="text-xs text-muted">{reason}</span>
            </dd>
          </div>
        ))}
      </dl>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Equity curve" className="min-h-72 lg:col-span-2">
          <EmptyState icon={TrendingUp} title="Sin curva todavía">
            Mostrará tu P&L acumulado por hora de cierre, separado de depósitos y retiros.
          </EmptyState>
        </Panel>
        <Panel title={`Calendario · ${monthName(month)}`}>
          <MonthGrid month={month} timeZone={timeZone} />
        </Panel>
        <Panel title="Rendimiento por día de la semana" className="min-h-60">
          <EmptyState icon={BarChart3} title="Sin operaciones cerradas">
            Cada día mostrará también cuántas operaciones lo respaldan.
          </EmptyState>
        </Panel>
        <Panel title="Operaciones recientes" className="min-h-60 lg:col-span-2">
          <EmptyState icon={ListOrdered} title="Aún no hay operaciones">
            Aquí verás las últimas cerradas, con acceso directo a su expediente.
          </EmptyState>
        </Panel>
      </div>
    </Page>
  );
}
