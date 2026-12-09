/* MarketWeather · front-end. Chart.js local, sin dependencias externas. */
const $ = (s, r = document) => r.querySelector(s);
const C = { blue: '#338ced', orange: '#e76624', aqua: '#00a888', yellow: '#d28e05', magenta: '#e24d8b', green: '#0aac23', violet: '#9887ef', red: '#eb6263', grey: '#6b7380', dark: '#2c3445' };
const SLOTS = [C.blue, C.orange, C.aqua, C.yellow, C.magenta, C.green, C.violet, C.red];
const TXT = '#9fa8b7', GRID = 'rgba(255,255,255,.07)';
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const pct = (x, d = 1) => x == null ? 'n/d' : (x * 100).toFixed(d) + '%';
const num = (x, d = 2) => x == null ? 'n/d' : Number(x).toLocaleString('es-MX', { minimumFractionDigits: d, maximumFractionDigits: d });
const bn = x => x == null ? null : x / 1e9;
const moneyShort = x => x == null ? 'n/d' : Math.abs(x) >= 1e12 ? `$${(x / 1e12).toFixed(2)} B` : Math.abs(x) >= 1e9 ? `$${(x / 1e9).toFixed(1)} mil M` : `$${(x / 1e6).toFixed(0)} M`;
const dfmt = ms => new Date(ms).toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: '2-digit', timeZone: 'UTC' });

Chart.defaults.color = TXT;
Chart.defaults.font.family = '-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif';
Chart.defaults.font.size = 12;
Chart.defaults.borderColor = GRID;
Chart.defaults.maintainAspectRatio = false;
Chart.defaults.plugins.legend.labels.usePointStyle = true;
Chart.defaults.plugins.legend.labels.boxWidth = 8;
Chart.defaults.plugins.tooltip.backgroundColor = 'rgba(10,14,22,.96)';
Chart.defaults.plugins.tooltip.borderColor = 'rgba(255,255,255,.15)';
Chart.defaults.plugins.tooltip.borderWidth = 1;
Chart.defaults.plugins.tooltip.padding = 10;
Chart.defaults.plugins.tooltip.titleColor = '#fff';
Chart.defaults.plugins.tooltip.bodyColor = '#dfe5f0';
Chart.defaults.elements.line.borderWidth = 2;
Chart.defaults.elements.point.radius = 0;
Chart.defaults.elements.point.hoverRadius = 5;
Chart.defaults.elements.point.hitRadius = 14;
Chart.register({
  id: 'crosshair',
  afterDatasetsDraw(ch) {
    if (!ch.options.crosshair || !ch.tooltip || !ch.tooltip.getActiveElements().length) return;
    const { ctx, chartArea: a } = ch, x = ch.tooltip.getActiveElements()[0].element.x;
    ctx.save(); ctx.strokeStyle = 'rgba(255,255,255,.28)'; ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.moveTo(x, a.top); ctx.lineTo(x, a.bottom); ctx.stroke(); ctx.restore();
  }
});

const charts = {};
function mk(id, cfg, tableFmt) {
  if (charts[id]) charts[id].destroy();
  const el = document.getElementById(id); if (!el) return null;
  const ch = new Chart(el, cfg); charts[id] = ch; ch._tfmt = tableFmt; return ch;
}

/* ───────── UI helpers ───────── */
const card = (cls, id, title, sub, h = 250, table = true) => `<div class="card glass ${cls}"><h3>${title}</h3><div class="sub">${sub || ''}</div>
  ${table ? `<button class="tbtn" data-t="${id}" aria-label="Ver tabla de datos">Tabla</button>` : ''}
  <div class="cv" style="height:${h}px"><canvas id="${id}" role="img" aria-label="${esc(title)}"></canvas></div><div class="tw" id="tw-${id}" hidden></div></div>`;
const tile = (cls, label, value, sub, tone = 'neutral', badge = '') => `<div class="card glass tile ${cls} t-${tone}"><div class="l">${label}</div><div class="v">${value}</div><div class="s">${sub || ''}</div>${badge ? `<div class="badge">${badge}</div>` : ''}</div>`;
const ICON = { good: '✓', warn: '!', bad: '✕' };
const narr = (title, items, concl) => `<div class="card glass narr c12"><h3>${title}</h3>${items.map(i => `<div class="nitem"><div class="dot d-${i.tone}" title="${i.tone}">${ICON[i.tone]}</div><div><h4>${esc(i.title)}</h4><p>${esc(i.text)}</p></div></div>`).join('')}
  <div class="concl"><b>Conclusión</b>${esc(concl)}</div></div>`;
const head = (n, title, sub) => `<div class="mh"><h2>${n} · ${title}</h2><small>${sub || ''}</small></div>`;
const skeleton = (msg) => `<div class="loadmsg">${msg}</div><div class="grid"><div class="skel c8" style="grid-column:span 8"></div><div class="skel" style="grid-column:span 4"></div></div>`;

function toneOf(good, warnC) { return good ? 'good' : warnC ? 'warn' : 'bad'; }
const badge = t => t === 'good' ? '✓ Sólido' : t === 'warn' ? '! Atención' : t === 'bad' ? '✕ Débil' : '';

/* tabla accesible bajo cada gráfica */
document.addEventListener('click', e => {
  const b = e.target.closest('.tbtn'); if (!b) return;
  const id = b.dataset.t, box = document.getElementById('tw-' + id), ch = charts[id];
  if (!box.hidden) { box.hidden = true; b.textContent = 'Tabla'; return; }
  const ds = ch.data.datasets, rows = new Map();
  const isXY = ds.some(d => d.data.length && typeof d.data[0] === 'object' && d.data[0] !== null);
  ds.forEach((d, i) => d.data.forEach((p, j) => {
    const key = isXY ? p.x : (ch.data.labels[j]); const val = isXY ? p.y : p;
    if (!rows.has(key)) rows.set(key, Array(ds.length).fill(null)); rows.get(key)[i] = val;
  }));
  const f = v => v == null ? '—' : (typeof v === 'number' ? (ch._tfmt ? ch._tfmt(v) : (Math.abs(v) >= 100 ? num(v, 0) : num(v, 2))) : v);
  const k = isXY ? [...rows.keys()].sort((a, b) => a - b) : [...rows.keys()];
  box.innerHTML = `<div class="twrap"><table class="dt"><thead><tr><th></th>${ds.map(d => `<th>${esc(d.label)}</th>`).join('')}</tr></thead><tbody>${k.map(key => `<tr><td>${isXY ? dfmt(key) : esc(key)}</td>${rows.get(key).map(v => `<td>${f(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  box.hidden = false; b.textContent = 'Ocultar';
});

/* ───────── gráficos reutilizables ───────── */
const rng = d => ({ min: Date.parse(d[0]), max: Date.parse(d[d.length - 1]) });
const timeScale = (extra = {}) => ({ type: 'linear', ticks: { maxTicksLimit: 7, callback: v => dfmt(v) }, grid: { color: GRID }, ...extra });
const xy = (dates, vals) => dates.map((d, i) => ({ x: Date.parse(d), y: vals[i] }));
const yAxis = (title, extra = {}) => ({ grid: { color: GRID }, title: title ? { display: true, text: title, color: TXT } : undefined, ...extra });
const tipTitleTime = items => dfmt(items[0].parsed.x);
const oneLine = { id: 'one', afterDatasetsDraw(c) { const y = c.scales.y.getPixelForValue(1); if (!isFinite(y)) return; const { ctx, chartArea: a } = c; if (y < a.top || y > a.bottom) return; ctx.save(); ctx.strokeStyle = '#fbb315'; ctx.setLineDash([6, 4]); ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(a.left, y); ctx.lineTo(a.right, y); ctx.stroke(); ctx.restore(); } };
function barYears(id, years, sets, yTitle, extra = {}, fmt) {
  return mk(id, {
    type: 'bar', plugins: extra.chartPlugins || [], data: { labels: years, datasets: sets.map((s, i) => ({ borderRadius: 4, borderSkipped: 'bottom', maxBarThickness: 46, backgroundColor: SLOTS[i], ...s })) },
    options: { interaction: { mode: 'index', intersect: false }, scales: { x: { grid: { display: false } }, y: yAxis(yTitle, extra.y) }, plugins: { legend: { display: sets.length > 1 }, tooltip: { callbacks: { label: c => `${c.dataset.label}: ${fmt ? fmt(c.parsed.y) : num(c.parsed.y)}` } }, ...(extra.plugins || {}) } }
  }, fmt);
}
function lineYears(id, years, sets, yTitle, fmt, extra = {}) {
  return mk(id, {
    type: 'line', data: { labels: years, datasets: sets.map((s, i) => ({ borderColor: SLOTS[i], backgroundColor: SLOTS[i], pointRadius: 4, pointHoverRadius: 6, pointBorderColor: '#161b26', pointBorderWidth: 2, tension: .25, spanGaps: true, ...s })) },
    options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: { grid: { display: false } }, y: yAxis(yTitle, { ...(extra.y || {}), ticks: { callback: v => fmt ? fmt(v) : v } }) }, plugins: { legend: { display: sets.length > 1 }, tooltip: { callbacks: { label: c => `${c.dataset.label}: ${fmt ? fmt(c.parsed.y) : num(c.parsed.y)}` } } } }
  }, fmt);
}
function noData(id, msg = 'Sin datos disponibles para este indicador') {
  const el = document.getElementById(id); if (!el) return; const p = el.parentElement; p.innerHTML = `<div style="display:grid;place-items:center;height:100%;color:${TXT};font-size:13px;text-align:center">${msg}</div>`;
}

/* ───────── iconos de clima y anillos ───────── */
function skyIcon(k) {
  const sun = `<circle cx="42" cy="42" r="17" fill="#f6c453"/><g stroke="#f6c453" stroke-width="5" stroke-linecap="round"><path d="M42 10v8M42 66v8M10 42h8M66 42h8M19 19l6 6M59 59l6 6M19 65l6-6M59 25l6-6"/></g>`;
  const cloud = (fill = '#e8eef9', dx = 0, dy = 0) => `<path transform="translate(${dx} ${dy})" d="M38 98a20 20 0 0 1 4-39.6A26 26 0 0 1 92 66a16 16 0 0 1-2 32z" fill="${fill}"/>`;
  const rain = `<g stroke="#7fb5ff" stroke-width="5" stroke-linecap="round"><path d="M48 106l-4 12M68 106l-4 12M88 106l-4 12"/></g>`;
  const bolt = `<path d="M70 92l-14 22h12l-6 18 22-26H72l8-14z" fill="#ffd34d"/>`;
  const m = {
    sun: sun, hot: `<circle cx="60" cy="60" r="26" fill="#ff9a3c"/><g stroke="#ffb35c" stroke-width="6" stroke-linecap="round"><path d="M60 14v10M60 96v10M14 60h10M96 60h10M27 27l7 7M86 86l7 7M27 93l7-7M86 34l7-7"/></g>`,
    partly: sun + cloud(), cloud: cloud('#cfd8e8', 0, 4), rain: cloud('#a9b6cc', 0, -4) + rain,
    rain_sun: `<g transform="translate(-8 -6)">${sun}</g>` + cloud('#c3cee1', 0, -4) + rain, storm: cloud('#7d89a3', 0, -10) + bolt
  };
  return `<svg class="icon" viewBox="0 0 120 130" aria-hidden="true">${m[k] || m.cloud}</svg>`;
}
function ring(score, color, size = 56) {
  const r = 22, c = 2 * Math.PI * r, v = score == null ? 0 : Math.max(0, Math.min(100, score)) / 100 * c;
  return `<svg viewBox="0 0 56 56"><circle cx="28" cy="28" r="${r}" fill="none" stroke="rgba(255,255,255,.12)" stroke-width="6"/><circle cx="28" cy="28" r="${r}" fill="none" stroke="${color}" stroke-width="6" stroke-linecap="round" stroke-dasharray="${v} ${c}" transform="rotate(-90 28 28)"/><text x="28" y="33" text-anchor="middle" fill="#fff" font-size="15" font-weight="800">${score == null ? '–' : Math.round(score)}</text></svg>`;
}
function gauge(value, label) {
  const R = 100, cx = 130, cy = 120, a = v => Math.PI * (1 - v / 100);
  const pt = (v, r = R) => [cx + r * Math.cos(a(v)), cy - r * Math.sin(a(v))];
  const zones = [[0, 25, '#dc3c3d'], [25, 45, '#f18a59'], [45, 55, '#9fa8b7'], [55, 75, '#7fcf6a'], [75, 100, '#0aac23']];
  const arcs = zones.map(([s, e, col]) => { const [x1, y1] = pt(s), [x2, y2] = pt(e); return `<path d="M${x1} ${y1} A${R} ${R} 0 0 1 ${x2} ${y2}" stroke="${col}" stroke-width="16" fill="none" stroke-linecap="butt"/>`; }).join('');
  const [nx, ny] = pt(value, 84);
  return `<svg class="gauge" viewBox="0 0 260 150" role="img" aria-label="Fear and Greed ${Math.round(value)} de 100, ${label}">${arcs}<line x1="${cx}" y1="${cy}" x2="${nx}" y2="${ny}" stroke="#fff" stroke-width="4" stroke-linecap="round"/><circle cx="${cx}" cy="${cy}" r="8" fill="#fff"/>
  <text x="${cx}" y="${cy - 30}" text-anchor="middle" font-size="40" font-weight="800" fill="#fff">${Math.round(value)}</text><text x="${cx}" y="${cy + 24}" text-anchor="middle" font-size="15" font-weight="700" fill="#dfe5f0">${label}</text>
  <text x="22" y="140" font-size="11" fill="${TXT}">Miedo</text><text x="238" y="140" text-anchor="end" font-size="11" fill="${TXT}">Codicia</text></svg>`;
}
const ringColor = (k, v) => v == null ? C.grey : k === 'mania' ? (v >= 65 ? '#f18a59' : v >= 50 ? '#fbb315' : C.aqua) : (v >= 60 ? '#2fd25a' : v >= 42 ? '#fbb315' : '#f0696a');

/* ───────── Matriz 1: Fundamentales ───────── */
function renderFund(d) {
  const el = $('#s-fund'), L = d.latest, s = d.series, ist = d.interest, isIdx = d.mode === 'index';
  const yrs = d.years;
  const mTone = toneOf(L.margin >= .15, L.margin >= .08), rTone = toneOf(L.roic >= .10, L.roic >= .06);
  const cTone = L.current_ratio == null ? 'neutral' : toneOf(L.current_ratio >= 1.5, L.current_ratio >= 1);
  const pTone = L.pe == null ? 'neutral' : toneOf(L.pe <= 18, L.pe <= 30);
  const covTone = L.coverage == null ? (L.no_debt ? 'good' : 'neutral') : toneOf(L.coverage >= 8, L.coverage >= 3);
  const iTone = ist.multiple == null ? 'neutral' : toneOf(ist.multiple <= 1.15, ist.multiple <= 2);
  let h = head(1, 'Fundamentales', isIdx ? `Agregado ponderado · ${d.n_members} empresas = 80% del peso` : 'Salud financiera de la empresa');
  h += `<div class="grid">
    ${tile('c4', 'Margen operativo', pct(L.margin), 'Utilidad operativa / ventas', mTone, badge(mTone))}
    ${tile('c4', 'Rentabilidad (ROIC)', pct(L.roic), 'NOPAT / capital invertido', rTone, badge(rTone))}
    ${tile('c4', 'Current ratio', num(L.current_ratio), 'Activos corrientes / pasivos corrientes', cTone, badge(cTone))}
    ${tile('c4', 'P/E', L.pe == null ? 'n/d' : num(L.pe, 1) + '×', 'Precio / utilidad por acción', pTone, pTone === 'good' ? '✓ Razonable' : pTone === 'warn' ? '! Exigente' : pTone === 'bad' ? '✕ Muy exigente' : '')}
    ${tile('c4', 'Cobertura de intereses', L.coverage == null ? (L.no_debt ? 'Sin deuda' : 'n/d') : num(L.coverage, 1) + '×', 'Utilidad operativa / pago de intereses', covTone, badge(covTone))}
    ${tile('c4', 'Pago de intereses', ist.multiple == null ? 'n/d' : '×' + num(ist.multiple, 2), ist.multiple == null ? 'Datos insuficientes' : `veces que aumentó en ${ist.span} años (${pct(ist.cagr)} anual)`, iTone, badge(iTone))}
  </div><div class="grid" style="margin-top:16px">`;
  if (isIdx) h += card('c6', 'ch-pie', 'Ponderación del índice', `Peso de cada empresa dentro del ${(d.coverage_target * 100).toFixed(0)}% analizado`, 320, false);
  else h += card('c6', 'ch-assets', 'Activos y ventas', 'Miles de millones de USD · anual', 260);
  h += card('c6', 'ch-margin', 'Margen operativo y rentabilidad (ROIC)', 'Utilidad operativa / ventas · NOPAT / capital invertido', isIdx ? 320 : 260);
  if (isIdx) h += card('c12', 'ch-assets', 'Activos y ventas del conjunto', 'Suma de las empresas analizadas · miles de millones de USD', 260);
  h += card('c6', 'ch-cr', 'Evolución del current ratio', 'Activos corrientes / pasivos corrientes a lo largo del tiempo (' + (d.cr_ts && d.cr_ts.freq ? d.cr_ts.freq : 'balances') + ') · línea punteada = 1,0', 260);
  h += card('c6', 'ch-crc', 'Activos corrientes vs. pasivos corrientes', 'Miles de millones de USD · evolución en el tiempo', 260);
  if (isIdx) {
    h += card('c6', 'ch-cov', 'Cobertura de intereses', 'Utilidad operativa / gasto por intereses (veces)', 240);
    h += card('c6', 'ch-int', 'Pago de intereses', ist.multiple == null ? 'Millones de USD' : `Millones de USD · ×${num(ist.multiple, 2)} vs. el primer año`, 240);
    h += card('c12', 'ch-pe', 'P/E actual de cada empresa', 'Precio / utilidad por acción, ordenado por peso en el índice', 300);
    h += card('c12', 'ch-peh', 'P/E histórico por empresa (8 mayores) y mediana del conjunto', 'Precio al cierre fiscal / utilidad por acción · escala logarítmica · el resto de empresas está en la tabla de abajo', 380);
  } else {
    h += card('c6', 'ch-pe', 'P/E (precio al cierre fiscal / EPS)', 'Histórico a cierre fiscal y valor actual', 260);
    h += card('c6', 'ch-cov', 'Cobertura de intereses', 'Utilidad operativa / gasto por intereses (veces)', 260);
    h += card('c12', 'ch-int', 'Pago de intereses', ist.multiple == null ? 'Millones de USD' : `Millones de USD · ×${num(ist.multiple, 2)} vs. el primer año`, 220);
  }
  h += `<div class="card glass c12"><h3>Histórico de demanda · ${isIdx ? 'conjunto de las empresas (ponderado)' : 'la empresa'}</h3><div class="sub">Arriba el precio (base 100 hace 2 años${isIdx ? ', ponderado por peso' : ''}); abajo el volumen negociado semanal en USD como medida de la demanda, con su media de 10 semanas</div>
    ${d.demand ? `<div class="cv" style="height:210px"><canvas id="ch-dpx" role="img" aria-label="Precio histórico"></canvas></div><div class="cv" style="height:210px;margin-top:6px"><canvas id="ch-dvol" role="img" aria-label="Volumen negociado semanal"></canvas></div>` : `<div class="sub">No se pudo obtener el histórico de precios y volumen en este momento.</div>`}</div>`;
  h += `</div>`;
  if (isIdx) {
    h += `<div class="grid" style="margin-top:16px"><div class="card glass c12"><h3>Comparación de ratios entre las empresas de la ponderación</h3><div class="sub">Cambia el ratio para comparar. La línea del encabezado indica el agregado ponderado del índice.</div>
      <div class="seg" id="cmpseg"></div><div id="cmpwrap" class="cv" style="height:520px"><canvas id="ch-cmp"></canvas></div></div>
      <div class="card glass c12"><h3>Detalle por empresa</h3><div class="twrap" style="max-height:420px"><table class="dt members" id="memtab"></table></div></div></div>`;
  }
  h += `<div class="grid" style="margin-top:16px">${narr('Análisis fundamental en profundidad', d.narrative, d.conclusion)}</div>`;
  if (d.method) h += `<div class="method">${esc(d.method)}</div>`;
  el.innerHTML = h;

  // ── gráficas
  if (isIdx) {
    const top = d.members.slice(0, 7), rest = d.members.slice(7).reduce((a, m) => a + m.w80, 0), cov = d.coverage_target;
    const labels = [...top.map(m => m.symbol), ...(rest > 0 ? ['Resto del bloque'] : []), `Resto del índice (${((1 - cov) * 100).toFixed(0)}%)`];
    const vals = [...top.map(m => m.w80 * cov * 100), ...(rest > 0 ? [rest * cov * 100] : []), (1 - cov) * 100];
    const cols = [...SLOTS.slice(0, top.length), ...(rest > 0 ? [C.grey] : []), C.dark];
    mk('ch-pie', { type: 'doughnut', data: { labels, datasets: [{ data: vals, backgroundColor: cols, borderColor: '#161b26', borderWidth: 3, hoverOffset: 8 }] },
      options: { cutout: '58%', plugins: { legend: { position: 'right', labels: { color: '#dfe5f0', padding: 12 } }, tooltip: { callbacks: { label: c => ` ${c.label}: ${c.parsed.toFixed(1)}% del índice` } } } } });
    document.getElementById('ch-pie').parentElement.insertAdjacentHTML('beforeend', `<div style="position:absolute;left:0;top:50%;width:46%;text-align:center;transform:translateY(-50%);pointer-events:none"><div style="font-size:30px;font-weight:800">${d.n_members}</div><div style="font-size:12px;color:${TXT}">empresas<br>= 80%</div></div>`);
  } else {
    barYears('ch-assets', yrs, [{ label: 'Ventas', data: s.revenue.map(bn) }, { label: 'Activos totales', data: s.assets.map(bn) }], 'Miles de millones USD', {}, v => '$' + num(v, 1) + ' mil M');
  }
  if (isIdx) barYears('ch-assets', yrs, [{ label: 'Ventas', data: s.revenue.map(bn) }, { label: 'Activos totales', data: s.assets.map(bn) }], 'Miles de millones USD', {}, v => '$' + num(v, 0) + ' mil M');
  lineYears('ch-margin', yrs, [{ label: 'Margen operativo', data: s.margin }, { label: 'ROIC', data: s.roic }], '%', v => pct(v), { y: {} });
  const cr = d.cr_ts;
  if (cr && cr.dates.length >= 2) {
    mk('ch-cr', { type: 'line', plugins: [oneLine], data: { datasets: [{ label: 'Current ratio', data: xy(cr.dates, cr.values), borderColor: C.blue, backgroundColor: 'rgba(51,140,237,.16)', fill: true, pointRadius: 4, pointHoverRadius: 6, pointBorderColor: '#161b26', pointBorderWidth: 2, tension: 0 }] },
      options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: timeScale(rng(cr.dates)), y: yAxis('Veces', { suggestedMin: 0.8, ticks: { callback: v => num(v, 2) } }) },
        plugins: { legend: { display: false }, tooltip: { callbacks: { title: tipTitleTime, label: c => `Current ratio: ${num(c.parsed.y, 2)}`, afterLabel: c => `Activos corr.: $${num(cr.ca[c.dataIndex] / 1e9, 1)} mil M · Pasivos corr.: $${num(cr.cl[c.dataIndex] / 1e9, 1)} mil M` } } } } }, v => num(v, 2));
    mk('ch-crc', { type: 'line', data: { datasets: [{ label: 'Activos corrientes', data: xy(cr.dates, cr.ca.map(bn)), borderColor: C.blue, backgroundColor: C.blue, pointRadius: 3, tension: 0 }, { label: 'Pasivos corrientes', data: xy(cr.dates, cr.cl.map(bn)), borderColor: C.orange, backgroundColor: C.orange, pointRadius: 3, tension: 0 }] },
      options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: timeScale(rng(cr.dates)), y: yAxis('Miles de millones USD', { ticks: { callback: v => num(v, 0) } }) },
        plugins: { tooltip: { callbacks: { title: tipTitleTime, label: c => `${c.dataset.label}: $${num(c.parsed.y, 1)} mil M` } } } } }, v => '$' + num(v, 1) + ' mil M');
  } else { noData('ch-cr', 'Sin balances corrientes suficientes (típico en bancos y aseguradoras)'); noData('ch-crc', 'Sin balances corrientes suficientes'); }
  if (d.demand) demandCharts(d, isIdx);
  if (!isIdx) {
    const pe = s.pe.slice(), labels = [...yrs, 'Actual'];
    mk('ch-pe', { type: 'line', data: { labels, datasets: [{ label: 'P/E', data: [...pe, d.pe_now], borderColor: C.blue, backgroundColor: C.blue, pointRadius: 4, pointHoverRadius: 6, pointBorderColor: '#161b26', pointBorderWidth: 2, tension: .25, spanGaps: true, segment: { borderDash: c => c.p1DataIndex === labels.length - 1 ? [5, 4] : undefined } }] },
      options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: { grid: { display: false } }, y: yAxis('Veces', { beginAtZero: false }) }, plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => `P/E: ${num(c.parsed.y, 1)}×` } } } } }, v => num(v, 1));
  }
  barYears('ch-cov', yrs, [{ label: 'Cobertura', data: s.coverage, backgroundColor: C.aqua }], 'Veces', {}, v => num(v, 1) + '×');
  if (s.coverage.every(v => v == null)) noData('ch-cov', L.no_debt ? 'Sin gasto financiero reportado' : undefined);
  barYears('ch-int', yrs, [{ label: 'Gasto por intereses', data: s.interest.map(v => v == null ? null : v / 1e6), backgroundColor: C.orange }], 'Millones USD', {}, v => '$' + num(v, 0) + ' M');
  if (s.interest.every(v => v == null)) noData('ch-int');
  if (isIdx) fundIndexExtras(d);
}
function demandCharts(d, isIdx) {
  const dm = d.demand, px = dm.price, vo = dm.volume, r = rng(px.dates);
  mk('ch-dpx', { type: 'line', data: { datasets: [{ label: isIdx ? 'Precio ponderado del conjunto (base 100)' : 'Precio (base 100)', data: xy(px.dates, px.values), borderColor: C.blue, backgroundColor: 'rgba(51,140,237,.14)', fill: true, tension: .15 }] },
    options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: timeScale(r), y: yAxis('Base 100', { ticks: { callback: v => num(v, 0) } }) },
      plugins: { legend: { display: false }, tooltip: { callbacks: { title: tipTitleTime, label: c => `${c.dataset.label}: ${num(c.parsed.y, 1)} (${c.parsed.y >= 100 ? '+' : ''}${num(c.parsed.y - 100, 1)}% desde el inicio)` } } } } });
  mk('ch-dvol', { type: 'bar', data: { datasets: [
      { label: 'Volumen semanal (USD)', data: xy(vo.dates, vo.values.map(bn)), backgroundColor: C.orange, borderRadius: 2, barThickness: 4, order: 2 },
      { type: 'line', label: 'Media 10 semanas', data: xy(vo.dates, vo.ma10.map(bn)), borderColor: C.aqua, backgroundColor: C.aqua, borderWidth: 2.2, pointRadius: 0, order: 1 }] },
    options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: { ...timeScale({ ...r, offset: false }) }, y: yAxis('Miles de millones USD / semana', { ticks: { callback: v => num(v, 0) } }) },
      plugins: { tooltip: { callbacks: { title: tipTitleTime, label: c => `${c.dataset.label}: $${num(c.parsed.y, 1)} mil M` } } } } });
}
function fundIndexExtras(d) {
  const METR = { margin: ['Margen operativo', v => pct(v), d.latest.margin], roic: ['ROIC', v => pct(v), d.latest.roic], current_ratio: ['Current ratio', v => num(v, 2), d.latest.current_ratio], pe: ['P/E', v => num(v, 1) + '×', d.latest.pe], coverage: ['Cobertura de intereses', v => num(v, 1) + '×', d.latest.coverage], interest_multiple: ['Pago de intereses (× veces)', v => '×' + num(v, 2), d.interest.multiple] };
  const seg = $('#cmpseg'); let cur = 'margin';
  seg.innerHTML = Object.entries(METR).map(([k, m]) => `<button data-k="${k}" class="${k === cur ? 'on' : ''}">${m[0]}</button>`).join('');
  const draw = () => {
    const [name, f, agg] = METR[cur];
    const rows = d.table.filter(t => t[cur] != null).sort((a, b) => b[cur] - a[cur]).slice(0, 40);
    $('#cmpwrap').style.height = Math.max(260, rows.length * 22 + 70) + 'px';
    const med = d.medians[cur];
    mk('ch-cmp', { type: 'bar', data: { labels: rows.map(r => r.symbol), datasets: [{ label: name, data: rows.map(r => r[cur]), backgroundColor: C.blue, borderRadius: 4, borderSkipped: 'left', barThickness: 14 }] },
      options: { indexAxis: 'y', scales: { x: { grid: { color: GRID }, ticks: { callback: v => f(v) }, title: { display: true, text: `${name} · agregado ponderado: ${agg == null ? 'n/d' : f(agg)}${med != null ? ' · mediana: ' + f(med) : ''}`, color: TXT } }, y: { grid: { display: false } } },
        plugins: { legend: { display: false }, tooltip: { callbacks: { title: i => { const r = rows[i[0].dataIndex]; return `${r.symbol} · ${r.name}`; }, label: c => `${name}: ${f(c.parsed.x)} · peso ${pct(rows[c.dataIndex].weight)}` } } } } }, f);
  };
  seg.onclick = e => { const b = e.target.closest('button'); if (!b) return; cur = b.dataset.k; seg.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b)); draw(); };
  draw();
  const pr = d.table.filter(t => t.pe != null && t.pe > 0), noPe = d.table.filter(t => !(t.pe != null && t.pe > 0)).map(t => t.symbol);
  const pcv = document.getElementById('ch-pe').parentElement; pcv.style.height = Math.max(260, pr.length * 20 + 60) + 'px';
  mk('ch-pe', { type: 'bar', data: { labels: pr.map(r => r.symbol), datasets: [{ label: 'P/E', data: pr.map(r => r.pe), backgroundColor: C.blue, borderRadius: 4, borderSkipped: 'left', barThickness: 13 }] },
    options: { indexAxis: 'y', scales: { x: { type: 'logarithmic', min: 5, grid: { color: GRID }, ticks: { callback: v => [5, 10, 20, 50, 100, 200, 500, 1000].includes(v) ? v + '×' : '' }, title: { display: true, text: `Escala logarítmica · agregado del índice: ${d.latest.pe == null ? 'n/d' : num(d.latest.pe, 1) + '×'} · mediana: ${d.medians.pe == null ? 'n/d' : num(d.medians.pe, 1) + '×'}`, color: TXT } }, y: { grid: { display: false } } },
      plugins: { legend: { display: false }, tooltip: { callbacks: { title: i => pr[i[0].dataIndex].name, label: c => `P/E ${num(c.parsed.x, 1)}× · peso ${pct(pr[c.dataIndex].weight)}` } } } } }, v => num(v, 1));
  if (noPe.length) document.getElementById('ch-pe').closest('.card').querySelector('.sub').insertAdjacentHTML('beforeend', ` · Sin P/E (pérdidas o sin dato): ${noPe.map(esc).join(', ')}`);
  const ph = d.pe_hist, top8 = ph.series.slice(0, 8);
  const med = ph.years.map((_, j) => { const v = ph.series.map(x => x.values[j]).filter(x => x != null).sort((a, b) => a - b); return v.length >= 3 ? v[Math.floor(v.length / 2)] : null; });
  mk('ch-peh', { type: 'line', data: { labels: ph.years, datasets: [...top8.map((sr, i) => ({ label: sr.symbol, data: sr.values, borderColor: SLOTS[i], backgroundColor: SLOTS[i], pointRadius: 3, pointBorderColor: '#161b26', pointBorderWidth: 1.5, tension: 0, spanGaps: true, borderWidth: 2 })),
      { label: 'Mediana del conjunto', data: med, borderColor: '#dfe5f0', backgroundColor: '#dfe5f0', borderDash: [6, 4], borderWidth: 2.4, pointRadius: 0, tension: 0, spanGaps: true }] },
    options: { interaction: { mode: 'index', intersect: false }, scales: { x: { grid: { display: false } }, y: { type: 'logarithmic', grid: { color: GRID }, title: { display: true, text: 'P/E (escala logarítmica)', color: TXT }, ticks: { callback: v => [2, 5, 10, 20, 50, 100, 200, 500, 1000].includes(v) ? v + '×' : '' } } },
      plugins: { legend: { position: 'bottom' }, tooltip: { itemSort: (a, b) => b.parsed.y - a.parsed.y, callbacks: { label: c => c.parsed.y == null ? null : `${c.dataset.label}: ${num(c.parsed.y, 1)}×` } } } } }, v => num(v, 1));
  const phy = ph.years.slice(-4), phi = ph.years.length - 4, pemap = Object.fromEntries(ph.series.map(x => [x.symbol, x.values.slice(phi)]));
  $('#memtab').innerHTML = `<thead><tr><th>Ticker</th><th>Empresa</th><th>Peso</th><th>Margen</th><th>ROIC</th><th>Current</th>${phy.map(y => `<th>P/E ${esc(y)}</th>`).join('')}<th>Cobertura</th><th>Interés ×</th></tr></thead><tbody>${d.table.map(r => `<tr><td><b>${esc(r.symbol)}</b></td><td>${esc(r.name)}</td><td>${pct(r.weight)}</td><td>${pct(r.margin)}</td><td>${pct(r.roic)}</td><td>${num(r.current_ratio)}</td>${(pemap[r.symbol] || phy.map(() => null)).map((v, k) => `<td${k === phy.length - 1 ? ' style="font-weight:700;color:#fff"' : ''}>${v == null ? 'n/d' : num(v, 1)}</td>`).join('')}<td>${r.coverage == null ? 'n/d' : num(r.coverage, 1) + '×'}</td><td>${r.interest_multiple == null ? 'n/d' : '×' + num(r.interest_multiple, 2)}</td></tr>`).join('')}</tbody>`;
}

/* ───────── Matriz 2: Manía ───────── */
const kindTag = x => x.kind === 'rumor' ? '<b style="color:#ffb35c">⚠ Rumor / sin confirmar</b>' : x.kind === 'confirmado' ? `<b style="color:#2fd25a">✓ Confirmado · ${x.n_outlets} medios</b>` : x.kind === 'reportado' ? `<b style="color:#c9d2e0">${x.n_outlets === 1 ? 'Un solo medio principal' : 'Reportado · ' + x.n_outlets + ' medios'}</b>` : `<b style="color:#c9d2e0">${x.n_outlets} ${x.n_outlets === 1 ? 'medio' : 'medios'} la reportan</b>`;
const toneLbl = t => t > .08 ? 'positivo' : t < -.08 ? 'negativo' : 'neutral';
const newsList = (items, empty) => items.length ? items.map((x, i) => `<div class="hl"><div class="pip" style="background:${x.tone > .08 ? C.green : x.tone < -.08 ? C.red : C.grey}" title="${toneLbl(x.tone)}"></div><div>
  ${x.link ? `<a href="${esc(x.link)}" target="_blank" rel="noopener noreferrer" class="nl">${esc(x.title)}</a>` : esc(x.title)}
  <small>${esc(x.source)}${x.major ? ' · <b>medio principal</b>' : ''} · ${esc(x.when)}${x.n_outlets != null ? ' · ' + kindTag(x) : ''} · tono ${toneLbl(x.tone)}</small></div></div>`).join('') : `<div class="sub">${empty}</div>`;
function renderMania(d) {
  const el = $('#s-mania'), fg = d.fear_greed, nw = d.news, f = nw.fomo;
  let h = head(2, 'Manía', 'Sentimiento, narrativa y atención') + `<div class="grid">
    <div class="card glass c4"><h3>Fear &amp; Greed</h3><div class="sub">Índice compuesto de 6 factores · VIX ${num(fg.vix, 1)}</div>${gauge(fg.value, fg.label)}
      <div class="legendrow" style="justify-content:center"><span>Hace 1 semana: <b style="color:#fff">${Math.round(fg.prev_week)}</b></span><span>Hace 1 mes: <b style="color:#fff">${Math.round(fg.prev_month)}</b></span></div></div>
    ${card('c8', 'ch-fg', 'Fear & Greed · últimos 6 meses', 'Bandas: miedo extremo &lt;25 · miedo &lt;45 · neutral · codicia &gt;55 · codicia extrema &gt;75', 270)}
    ${card('c6', 'ch-fgc', 'Componentes del Fear & Greed', 'Cada factor puntuado 0–100 frente a su último año', 300)}
    ${card('c6', 'ch-tone', 'Tono de las noticias · 7 días', 'Análisis de sentimiento de titulares (−1 muy negativo, +1 muy positivo)', 300)}
    ${tile('c3', 'FOMO en titulares', pct(f.rate, 0), 'Titulares con lenguaje de euforia', f.rate > .2 ? 'bad' : f.rate > .1 ? 'warn' : 'good', f.rate > .2 ? '✕ Alto' : f.rate > .1 ? '! Moderado' : '✓ Bajo')}
    ${tile('c3', 'Lenguaje de miedo', pct(f.fear_rate, 0), 'Titulares con pánico/caída', 'neutral')}
    ${tile('c3', 'Repetición', pct(nw.repetition, 0), 'Titulares que recuentan la misma historia', nw.repetition > .35 ? 'warn' : 'good', nw.repetition > .35 ? '! Saturación' : '✓ Normal')}
    ${tile('c3', 'Visibilidad mediática', pct(nw.visibility.share, 0), 'Titulares de prensa principal con figuras clave', nw.visibility.share > .12 ? 'warn' : 'good', nw.visibility.share > .12 ? '! Alta' : '✓ Baja')}
    <div class="card glass c6"><h3>Tendencia del día</h3><div class="sub">Términos más repetidos en los titulares de las últimas 24-30 h</div><div class="chipset">${nw.trending.map(t => `<span>${esc(t.term)}<i>${t.count}</i></span>`).join('') || '<span>Sin datos</span>'}</div>
      <h3 style="margin-top:18px">Lenguaje de FOMO detectado</h3><div class="sub">Expresiones con más apariciones</div><div class="chipset">${f.terms.map(t => `<span>${esc(t[0])}<i>${t[1]}</i></span>`).join('') || '<span>Ninguna destacada</span>'}</div>
      <h3 style="margin-top:18px">Lenguaje de miedo detectado</h3><div class="sub">Expresiones de pánico o caída</div><div class="chipset">${f.fear_terms.map(t => `<span>${esc(t[0])}<i>${t[1]}</i></span>`).join('') || '<span>Ninguna destacada</span>'}</div></div>
    <div class="card glass c6"><h3>Titulares más cargados del día</h3><div class="sub">Los de mayor intensidad emocional</div>${newsList(nw.headlines, 'Sin datos')}</div>
    <div class="card glass c6"><h3>📰 Noticias más importantes · prensa principal</h3><div class="sub">Reuters, Bloomberg, WSJ, FT, CNBC, NYT, AP, MarketWatch… ordenadas por cobertura y relevancia</div>${newsList(nw.top_stories, 'Sin noticias destacadas ahora mismo')}</div>
    <div class="card glass c6"><h3>🚨 Noticias y rumores más alarmantes</h3><div class="sub">Lenguaje de alarma + tono negativo. «Rumor» = fuente única o lenguaje condicional; «Confirmado» = 3+ medios, alguno principal</div>${newsList(nw.alarming, 'Sin noticias alarmantes relevantes')}</div>
    ${card('c8', 'ch-ceo', 'Visibilidad mediática · últimas 24 h', 'Historias distintas por figura (sin réplicas), separadas por prensa principal y otros medios' + (nw.visibility.company_ceo ? ` · incluye al CEO de la empresa (${esc(nw.visibility.company_ceo)})` : ''), 330)}
    <div class="card glass c4"><h3>Termómetro de manía</h3><div class="sub">Mezcla de los 5 factores · 100 = euforia</div><div style="display:grid;place-items:center;padding:8px 0">${ring(d.score, ringColor('mania', d.score), 150).replace('viewBox="0 0 56 56"', 'viewBox="0 0 56 56" width="150" height="150"')}</div>
      <div style="text-align:center;font-weight:800;font-size:18px">${esc(d.label)}</div>
      <div class="legendrow" style="justify-content:center">${Object.entries(d.components).map(([k, v]) => `<span>${esc(k)}: <b style="color:#fff">${v == null ? '–' : Math.round(v)}</b></span>`).join('')}</div></div>
    ${narr('Análisis de manía en profundidad', d.narrative, d.conclusion)}</div><div class="method">${esc(d.note)}</div>`;
  el.innerHTML = h;
  const zones = { id: 'zones', beforeDatasetsDraw(c) { const { ctx, chartArea: a, scales: { y } } = c; [[0, 25, 'rgba(220,60,61,.13)'], [25, 45, 'rgba(241,138,89,.09)'], [55, 75, 'rgba(127,207,106,.09)'], [75, 100, 'rgba(10,172,35,.14)']].forEach(([s, e, col]) => { ctx.fillStyle = col; ctx.fillRect(a.left, y.getPixelForValue(e), a.right - a.left, y.getPixelForValue(s) - y.getPixelForValue(e)); }); } };
  mk('ch-fg', { type: 'line', plugins: [zones], data: { datasets: [{ label: 'Fear & Greed', data: xy(fg.dates, fg.history), borderColor: C.blue, pointHoverBackgroundColor: C.blue, tension: .2 }] },
    options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: timeScale(rng(fg.dates)), y: yAxis('', { min: 0, max: 100 }) }, plugins: { legend: { display: false }, tooltip: { callbacks: { title: tipTitleTime, label: c => `Índice: ${Math.round(c.parsed.y)} · ${fgLabel(c.parsed.y)}` } } } } }, v => Math.round(v));
  const comp = fg.components;
  mk('ch-fgc', { type: 'bar', data: { labels: comp.map(c => c.name.replace(/ \(.*\)/, '')), datasets: [{ label: 'Puntuación', data: comp.map(c => c.score), backgroundColor: C.blue, borderRadius: 4, borderSkipped: 'left', barThickness: 18 }] },
    options: { indexAxis: 'y', scales: { x: { min: 0, max: 100, grid: { color: GRID } }, y: { grid: { display: false } } }, plugins: { legend: { display: false }, tooltip: { callbacks: { title: i => comp[i[0].dataIndex].name, label: c => `${Math.round(c.parsed.x)} / 100 · ${fgLabel(c.parsed.x)}` } } } } }, v => Math.round(v));
  const ts = nw.tone_series, dts = ts.dates.map(x => Date.parse(x));
  mk('ch-tone', { type: 'line', data: { datasets: [
    { label: 'Mercado', data: dts.map((x, i) => ({ x, y: ts.market[i] })), borderColor: C.blue, backgroundColor: C.blue, pointRadius: 4, pointBorderColor: '#161b26', pointBorderWidth: 2, spanGaps: true, tension: .25 },
    { label: nw.subject, data: dts.map((x, i) => ({ x, y: ts.subject[i] })), borderColor: C.orange, backgroundColor: C.orange, pointRadius: 4, pointBorderColor: '#161b26', pointBorderWidth: 2, spanGaps: true, tension: .25 }] },
    options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: { type: 'linear', min: dts[0] - 4e7, max: dts[dts.length - 1] + 4e7, ticks: { stepSize: 864e5, callback: v => dfmt(v) }, grid: { color: GRID } }, y: yAxis('', { suggestedMin: -.4, suggestedMax: .4 }) },
      plugins: { tooltip: { callbacks: { title: tipTitleTime, label: c => `${c.dataset.label}: ${c.parsed.y > 0 ? '+' : ''}${num(c.parsed.y, 2)} (${(c.datasetIndex ? ts.subject_n : ts.market_n)[c.dataIndex]} titulares)` } } } } }, v => num(v, 2));
  const rows = nw.visibility.rows;
  mk('ch-ceo', { type: 'bar', data: { labels: rows.map(r => r.name), datasets: [
      { label: 'Prensa principal', data: rows.map(r => r.n_major), backgroundColor: C.blue, borderRadius: 4, borderSkipped: false, barThickness: 16, stack: 's' },
      { label: 'Otros medios', data: rows.map(r => r.n_other), backgroundColor: C.orange, borderRadius: 4, borderSkipped: false, barThickness: 16, stack: 's' }] },
    options: { indexAxis: 'y', interaction: { mode: 'index', intersect: false }, scales: { x: { stacked: true, grid: { color: GRID }, title: { display: true, text: 'Historias distintas en 24 h', color: TXT } }, y: { stacked: true, grid: { display: false } } },
      plugins: { tooltip: { callbacks: { label: c => `${c.dataset.label}: ${c.parsed.x}`, afterBody: i => { const r = rows[i[0].dataIndex]; return [`Tono: ${r.tone == null ? 'n/d' : (r.tone > 0 ? '+' : '') + num(r.tone, 2)}`, r.top ? '“' + r.top.slice(0, 70) + '…”' : '']; } } } } } });
}
const fgLabel = v => v < 25 ? 'Miedo extremo' : v < 45 ? 'Miedo' : v < 55 ? 'Neutral' : v < 75 ? 'Codicia' : 'Codicia extrema';

/* ───────── Matriz 3: Momentum ───────── */
function renderMom(d) {
  const el = $('#s-mom'), m = d.mas, cot = d.cot, v = d.volume;
  let h = head(3, 'Momentum', 'Tendencia, posicionamiento institucional y participación') + `<div class="grid">`;
  h += m.rows.map(r => tile('c3', `Media móvil ${r.n}`, (r.dist >= 0 ? '+' : '') + pct(r.dist), `Precio ${r.above ? 'sobre' : 'bajo'} la MA${r.n} · pendiente 10d ${pct(r.slope10)}`, r.above ? 'good' : 'bad', r.above ? '▲ Sobre la media' : '▼ Bajo la media')).join('');
  h += card('c12', 'ch-ma', 'Precio y medias móviles 200 · 100 · 80 · 66', `Cierres diarios, últimos 12 meses${m.cross ? ' · cruce ' + (m.cross.type === 'golden' ? 'dorado' : 'de la muerte') + ' MA66/MA200 el ' + m.cross.date : ''}`, 340);
  if (cot) {
    const nc = cot.noncomm, c = cot.comm;
    h += tile('c3', 'Open interest', num(cot.oi, 0), `${cot.d_oi >= 0 ? '+' : ''}${num(cot.d_oi, 0)} vs. semana previa · ${cot.report_date}`, 'neutral')
      + tile('c3', 'No comerciales · neto', (nc.net >= 0 ? '+' : '') + num(nc.net, 0), `Largo ${pct(nc.long_pct_oi, 0)} · Corto ${pct(nc.short_pct_oi, 0)} del OI`, nc.net > 0 ? 'good' : 'bad', `Percentil ${Math.round(cot.nc_index)} (3 años)`)
      + tile('c3', 'Comerciales · neto', (c.net >= 0 ? '+' : '') + num(c.net, 0), `Largo ${pct(c.long_pct_oi, 0)} · Corto ${pct(c.short_pct_oi, 0)} del OI`, 'neutral', `Percentil ${Math.round(cot.c_index)} (3 años)`)
      + tile('c3', 'Cambio semanal neto', (nc.d_net >= 0 ? '+' : '') + num(nc.d_net, 0), 'No comerciales, contratos', nc.d_net >= 0 ? 'good' : 'bad', nc.d_net >= 0 ? '▲ Compran' : '▼ Venden');
    h += card('c8', 'ch-cot', `COT · posición neta · ${esc(cot.name.split(' - ')[0])}`, 'Largos − cortos por tipo de operador · últimas 104 semanas (CFTC)', 300)
      + card('c4', 'ch-cotpct', '% del open interest en largo y corto', 'Último reporte COT', 300)
      + card('c12', 'ch-cotpcthist', 'No comerciales: % del open interest en largo vs. corto', 'Evolución semanal · últimas 104 semanas', 240);
  } else h += `<div class="card glass c12 narr">No se pudieron obtener los datos COT en este momento.</div>`;
  if (v) {
    h += `<div class="card glass c12"><h3>Volumen y open interest · futuros CME (${esc(d.future)})</h3><div class="sub">Estilo CME: volumen diario arriba, open interest semanal debajo, mismo eje de fechas</div>
      <div class="cv" style="height:190px"><canvas id="ch-vol" role="img" aria-label="Volumen diario"></canvas></div><div class="cv" style="height:190px;margin-top:6px"><canvas id="ch-oi" role="img" aria-label="Open interest"></canvas></div></div>`;
  }
  h += narr('Análisis de momentum en profundidad', d.narrative, d.conclusion) + `</div><div class="method">${esc(d.note)}</div>`;
  el.innerHTML = h;
  const COLS = { 66: C.orange, 80: C.aqua, 100: C.yellow, 200: C.magenta };
  mk('ch-ma', { type: 'line', data: { datasets: [{ label: 'Precio', data: xy(m.dates, m.close), borderColor: C.blue, borderWidth: 2.4, order: 0 },
    ...[66, 80, 100, 200].map(n => ({ label: `MA${n}`, data: xy(m.dates, m.ma[n]), borderColor: COLS[n], borderWidth: 1.8, order: 1 }))] },
    options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: timeScale(rng(m.dates)), y: yAxis('', { ticks: { callback: x => num(x, 0) } }) }, plugins: { tooltip: { callbacks: { title: tipTitleTime, label: c => `${c.dataset.label}: ${num(c.parsed.y, 2)}` } } } } }, x => num(x, 2));
  if (cot) {
    const cd = cot.dates;
    mk('ch-cot', { type: 'line', data: { datasets: [{ label: 'No comerciales (neto)', data: xy(cd, cot.nc_net_hist), borderColor: C.blue }, { label: 'Comerciales (neto)', data: xy(cd, cot.c_net_hist), borderColor: C.orange }] },
      options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: timeScale(rng(cd)), y: yAxis('Contratos', { ticks: { callback: x => num(x / 1000, 0) + 'k' } }) }, plugins: { tooltip: { callbacks: { title: tipTitleTime, label: c => `${c.dataset.label}: ${num(c.parsed.y, 0)}` } } } } }, x => num(x, 0));
    mk('ch-cotpct', { type: 'bar', data: { labels: ['No comerciales', 'Comerciales'], datasets: [{ label: 'Largo', data: [cot.noncomm.long_pct_oi * 100, cot.comm.long_pct_oi * 100], backgroundColor: C.blue, borderRadius: 4, borderSkipped: 'bottom' }, { label: 'Corto', data: [cot.noncomm.short_pct_oi * 100, cot.comm.short_pct_oi * 100], backgroundColor: C.orange, borderRadius: 4, borderSkipped: 'bottom' }] },
      options: { interaction: { mode: 'index', intersect: false }, scales: { x: { grid: { display: false } }, y: yAxis('% del OI', { ticks: { callback: x => x + '%' } }) }, plugins: { tooltip: { callbacks: { label: c => `${c.dataset.label}: ${num(c.parsed.y, 1)}%` } } } } }, x => num(x, 1) + '%');
    mk('ch-cotpcthist', { type: 'line', data: { datasets: [{ label: 'Largo', data: xy(cot.dates, cot.nc_long_pct.map(x => x * 100)), borderColor: C.blue }, { label: 'Corto', data: xy(cot.dates, cot.nc_short_pct.map(x => x * 100)), borderColor: C.orange }] },
      options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: timeScale(rng(cot.dates)), y: yAxis('% del OI', { ticks: { callback: x => x + '%' } }) }, plugins: { tooltip: { callbacks: { title: tipTitleTime, label: c => `${c.dataset.label}: ${num(c.parsed.y, 1)}%` } } } } }, x => num(x, 1) + '%');
  }
  if (v) {
    const x0 = Date.parse(v.dates[0]), x1 = Date.parse(v.dates[v.dates.length - 1]);
    mk('ch-vol', { type: 'bar', data: { datasets: [{ label: 'Volumen', data: xy(v.dates, v.volume), backgroundColor: C.blue, barThickness: 3, borderRadius: 1 }] },
      options: { interaction: { mode: 'index', intersect: false }, scales: { x: { ...timeScale({ min: x0, max: x1, offset: false }) }, y: yAxis('Contratos', { ticks: { callback: x => num(x / 1000, 0) + 'k' } }) }, plugins: { legend: { display: false }, tooltip: { callbacks: { title: tipTitleTime, label: c => `Volumen: ${num(c.parsed.y, 0)}` } } } } }, x => num(x, 0));
    if (cot) {
      const pts = xy(cot.dates, cot.oi_hist).filter(p => p.x >= x0);
      mk('ch-oi', { type: 'line', data: { datasets: [{ label: 'Open interest', data: pts, borderColor: C.aqua, backgroundColor: 'rgba(0,168,136,.16)', fill: true, stepped: false, tension: .15 }] },
        options: { crosshair: true, interaction: { mode: 'index', intersect: false }, scales: { x: { ...timeScale({ min: x0, max: x1 }) }, y: yAxis('Contratos', { ticks: { callback: x => num(x / 1000, 0) + 'k' } }) }, plugins: { legend: { display: false }, tooltip: { callbacks: { title: tipTitleTime, label: c => `Open interest: ${num(c.parsed.y, 0)}` } } } } }, x => num(x, 0));
    } else noData('ch-oi');
  }
}

/* ───────── Hero y conclusión conjunta ───────── */
function renderHero(info, vd, f, m, mo) {
  document.body.dataset.sky = vd.sky;
  const price = mo && mo.mas ? `${num(mo.mas.price, 2)} ${info.type === 'company' ? (info.currency || 'USD') : 'pts'}` : '';
  $('#hero').innerHTML = `${skyIcon(vd.icon)}<div><h2>Clima actual del mercado</h2><div class="name">${esc(info.name)} <span style="font-weight:500;color:var(--sub);font-size:.55em">${esc(info.symbol)}</span></div>
    <div class="regime">${esc(vd.regime)}</div><div class="price">${price}${info.sector ? ' · ' + esc(info.sector) : ''}</div><p>${esc(vd.text)}</p>
    <div class="rings"><div class="ring">${ring(vd.scores.fundamentals, ringColor('f', vd.scores.fundamentals))}<div><b>Fundamentales</b><span>${esc(vd.labels.fundamentals || '')}</span></div></div>
    <div class="ring">${ring(vd.scores.mania, ringColor('mania', vd.scores.mania))}<div><b>Manía</b><span>${esc(vd.labels.mania || '')}</span></div></div>
    <div class="ring">${ring(vd.scores.momentum, ringColor('m', vd.scores.momentum))}<div><b>Momentum</b><span>${esc(vd.labels.momentum || '')}</span></div></div></div>
    ${vd.flags.length ? `<div class="flags">${vd.flags.map(x => `<div>⚠ ${esc(x)}</div>`).join('')}</div>` : ''}</div>`;
  $('#s-final').innerHTML = head('Σ', 'Conclusión conjunta', 'Las tres matrices en un solo diagnóstico') + `<div class="grid"><div class="card glass narr c12">
    <div style="display:grid;grid-template-columns:auto 1fr;gap:24px;align-items:center">${skyIcon(vd.icon).replace('class="icon"', 'style="width:110px;height:110px"')}<div><div class="regime" style="font-size:26px;font-weight:800">${esc(vd.regime)}</div><p style="color:#d3d9e4;margin:6px 0 0">${esc(vd.text)}</p></div></div>
    <div class="nitem" style="margin-top:14px"><div class="dot d-${vd.scores.fundamentals >= 60 ? 'good' : vd.scores.fundamentals >= 45 ? 'warn' : 'bad'}">${ICON[vd.scores.fundamentals >= 60 ? 'good' : vd.scores.fundamentals >= 45 ? 'warn' : 'bad']}</div><div><h4>1 · Fundamentales — ${esc(vd.labels.fundamentals)} (${Math.round(vd.scores.fundamentals ?? 0)}/100)</h4><p>${esc(f.conclusion)}</p></div></div>
    <div class="nitem"><div class="dot d-${vd.scores.mania < 50 ? 'good' : vd.scores.mania < 65 ? 'warn' : 'bad'}">${ICON[vd.scores.mania < 50 ? 'good' : vd.scores.mania < 65 ? 'warn' : 'bad']}</div><div><h4>2 · Manía — ${esc(vd.labels.mania)} (${Math.round(vd.scores.mania ?? 0)}/100)</h4><p>${esc(m.conclusion)}</p></div></div>
    <div class="nitem"><div class="dot d-${vd.scores.momentum >= 58 ? 'good' : vd.scores.momentum >= 42 ? 'warn' : 'bad'}">${ICON[vd.scores.momentum >= 58 ? 'good' : vd.scores.momentum >= 42 ? 'warn' : 'bad']}</div><div><h4>3 · Momentum — ${esc(vd.labels.momentum)} (${Math.round(vd.scores.momentum ?? 0)}/100)</h4><p>${esc(mo.conclusion)}</p></div></div>
    ${vd.flags.length ? `<div class="concl"><b>Divergencias entre matrices</b>${vd.flags.map(esc).join('<br>')}</div>` : ''}
    <div class="concl"><b>Cómo se calcula</b>Salud global = 40% fundamentales + 35% momentum + 25% (100 − manía). Una manía alta resta puntos porque aumenta el riesgo de reversión. Modelo heurístico con fines educativos.</div></div></div>`;
}

/* ───────── orquestación ───────── */
const j = async (path, q) => { const r = await fetch(`/api/${path}?q=${encodeURIComponent(q)}`); const d = await r.json(); if (!r.ok) throw new Error(d.error || 'Error'); return d; };
let runId = 0;
async function load(q) {
  q = (q || '').trim(); if (!q) return;
  const my = ++runId; $('#q').value = q; history.replaceState(null, '', '#q=' + encodeURIComponent(q));
  $('#error').hidden = true; $('#welcome').hidden = true;
  Object.values(charts).forEach(c => c.destroy()); for (const k in charts) delete charts[k];
  let info;
  $('#result').hidden = false;
  $('#hero').innerHTML = `<div class="icon">${skyIcon('cloud')}</div><div><h2>Consultando el cielo del mercado…</h2><div class="name">${esc(q)}</div><p>Descargando datos reales de mercado.</p></div>`;
  ['fund', 'mania', 'mom'].forEach(k => $('#s-' + k).innerHTML = ''); $('#s-final').innerHTML = '';
  try { info = await j('resolve', q); } catch (e) { $('#result').hidden = true; $('#error').hidden = false; $('#error').textContent = e.message; $('#welcome').hidden = false; return; }
  if (my !== runId) return;
  $('#hero').innerHTML = `<div class="icon">${skyIcon('cloud')}</div><div><h2>Analizando</h2><div class="name">${esc(info.name)}</div><p>${info.type === 'index' ? 'Procesando las empresas que componen el 80% del índice — la primera vez puede tardar ~30-60 s; después queda en caché.' : 'Fundamentales, sentimiento y momentum en curso…'}</p></div>`;
  $('#s-fund').innerHTML = head(1, 'Fundamentales') + skeleton(info.type === 'index' ? 'Descargando estados financieros de las empresas del índice…' : 'Descargando estados financieros…');
  $('#s-mania').innerHTML = head(2, 'Manía') + skeleton('Leyendo titulares y calculando Fear & Greed…');
  $('#s-mom').innerHTML = head(3, 'Momentum') + skeleton('Cargando medias móviles, COT y futuros…');
  const guard = (sec, title) => e => { if (my === runId) $(sec).innerHTML = head('', title) + `<div class="error">No se pudo cargar: ${esc(e.message)}</div>`; return null; };
  const pf = j('fundamentals', q).then(d => { if (my === runId) renderFund(d); return d; }).catch(guard('#s-fund', 'Fundamentales'));
  const pm = j('mania', q).then(d => { if (my === runId) renderMania(d); return d; }).catch(guard('#s-mania', 'Manía'));
  const po = j('momentum', q).then(d => { if (my === runId) renderMom(d); return d; }).catch(guard('#s-mom', 'Momentum'));
  const [f, m, mo] = await Promise.all([pf, pm, po]);
  if (my !== runId || !f || !m || !mo) return;
  try { const vd = await j('verdict', q); renderHero(info, vd, f, m, mo); } catch (e) { $('#hero').innerHTML = `<div class="error">${esc(e.message)}</div>`; }
}
$('#f').addEventListener('submit', e => { e.preventDefault(); load($('#q').value); });
$('#chips').addEventListener('click', e => { const b = e.target.closest('button'); if (b) load(b.dataset.q); });
const m0 = location.hash.match(/#q=(.+)/); if (m0) load(decodeURIComponent(m0[1]));
