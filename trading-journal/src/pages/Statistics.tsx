import { Page, Panel } from "../components/ui";

const DEFINITIONS = [
  ["Win rate", "Ganadoras ÷ cerradas; las de resultado cero se cuentan aparte", "Aviso con menos de 30 trades"],
  ["Expectativa", "Promedio de P&L por trade, en dinero y en R", "Aviso con menos de 30 trades"],
  ["Average winner y loser", "Promedio de cada grupo", "Al menos un trade en el grupo"],
  ["R-multiple", "P&L neto ÷ riesgo inicial", "Stop inicial conocido"],
  ["Drawdown máximo", "Mayor caída de la curva desde un máximo", "Solo operaciones cerradas"],
  ["Sharpe y Sortino", "Sobre rendimientos diarios, incluidos los días sin operar", "Al menos 60 días"],
  ["MAE y MFE", "Peor y mejor excursión con la posición abierta", "Velas de precio; se muestra un rango"],
  ["Tiempo en posición", "Cierre menos apertura; promedio y mediana", "Ambas horas conocidas"],
] as const;

export function Statistics() {
  return (
    <Page title="Estadísticas">
      <Panel title="Cómo se calculará cada métrica">
        <p className="text-muted">
          Todavía no hay operaciones que medir. Estas son las definiciones que usará el motor de la fase 3.
        </p>
        <table className="w-full text-left">
          <thead className="text-muted">
            <tr>
              {["Métrica", "Definición", "Condición para mostrarla"].map((title) => (
                <th key={title} scope="col" className="border-b border-line py-2 pr-4 font-normal">
                  {title}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {DEFINITIONS.map(([name, definition, condition]) => (
              <tr key={name}>
                <th scope="row" className="border-b border-line py-3 pr-4 font-medium">
                  {name}
                </th>
                <td className="border-b border-line py-3 pr-4">{definition}</td>
                <td className="border-b border-line py-3 pr-4 text-muted">{condition}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>
    </Page>
  );
}
