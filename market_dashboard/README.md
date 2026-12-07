# MarketWeather · el clima del mercado

App web (estilo app del clima) que, con solo escribir un **índice** (S&P 500, Nasdaq, Dow) o una **empresa** (AAPL, Tesla…),
descarga datos reales y presenta tres matrices con gráficas, ratios, análisis en profundidad y una conclusión conjunta.

```bash
cd market_dashboard && ./run.sh      # abre http://localhost:8000
```

## Matrices
1. **Fundamentales** — activos y ventas; margen operativo (utilidad operativa / ventas); rentabilidad (ROIC = NOPAT / capital invertido);
   current ratio (activos corrientes / pasivos corrientes); P/E (precio / utilidad por acción); cobertura de intereses (utilidad operativa / intereses)
   y cuántas veces aumentó el pago de intereses. En **modo índice** analiza las empresas necesarias para cubrir el **80 %** de la ponderación
   (capitalización; precio en el Dow), con gráfica de pastel, ratios agregados y gráfica comparativa de ratios entre empresas.
2. **Manía** — Fear & Greed (índice compuesto propio de 6 factores), tono de noticias de la semana, términos en tendencia hoy,
   culto al CEO (visibilidad en titulares), FOMO y repetición.
3. **Momentum** — COT no comerciales vs comerciales (CFTC), open interest y % largo/corto, medias móviles 200/100/80/66,
   volumen y open interest de futuros CME en gráfica.

Cada matriz termina con una conclusión; al final hay un diagnóstico conjunto (el “clima”).

## Fuentes y límites (transparencia)
| Dato | Fuente | Nota |
|---|---|---|
| Precios, estados financieros, futuros | Yahoo Finance (`yfinance`) | Hasta ~4 años de estados anuales |
| COT | CFTC Public Reporting API (Legacy Futures Only) | Semanal, publicado con ~3 días de rezago |
| Titulares | Google News RSS | Tono con VADER + léxico financiero |
| Fear & Greed | Calculado localmente | **No** es el índice oficial de CNN (bloquea clientes automáticos) |

- Redes sociales (X, Reddit): sin API pública gratuita; visibilidad/FOMO/repetición se miden en prensa.
- Open interest por vencimiento de CME: sin API pública; se usa OI total semanal de CFTC y volumen de Yahoo.
- Pesos del índice = capitalización relativa entre los mayores constituyentes (lista estática en `core/universe.py`), no los pesos oficiales.
- Bancos/aseguradoras no tienen ingreso operativo ni activos corrientes: varias métricas no aplican.
- Los puntajes (0-100) y el “clima” son modelos heurísticos educativos. **No es asesoría financiera.**
