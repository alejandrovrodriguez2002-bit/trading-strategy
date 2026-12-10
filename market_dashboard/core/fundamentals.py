"""Matriz 1 · Fundamentales (empresa individual o índice ponderado al 80 %)."""
import math
import time
import warnings
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import yfinance as yf

from .universe import MEMBERS, INDICES
from .util import cached, lin, mean, pct, num, money

warnings.filterwarnings("ignore")
COVER = 0.80  # fracción de la ponderación del índice a analizar


# ───────────────────────── datos crudos por empresa ─────────────────────────
def _row(df, *names):
    if df is None or df.empty:
        return {}
    out = {}
    for n in names:  # combina filas alternativas: la primera con dato gana por año
        if n in df.index:
            for c, v in df.loc[n].items():
                if pd.notna(v) and c.year not in out:
                    out[c.year] = float(v)
    return out


def _bs_points(df):
    """Activos/pasivos corrientes por fecha de balance."""
    pts = {}
    if df is None or df.empty or "Current Assets" not in df.index or "Current Liabilities" not in df.index:
        return pts
    for c in df.columns:
        ca, cl = df.loc["Current Assets", c], df.loc["Current Liabilities", c]
        if pd.notna(ca) and pd.notna(cl) and cl:
            pts[pd.Timestamp(c).strftime("%Y-%m-%d")] = {"ca": float(ca), "cl": float(cl)}
    return pts


def _raw_company(sym: str) -> dict:
    t = yf.Ticker(sym)
    inc, bs = t.income_stmt, t.balance_sheet
    bsq = _bs_points(bs)
    try:
        bsq.update(_bs_points(t.quarterly_balance_sheet))
    except Exception:
        pass
    info = {}
    for attempt in range(3):  # Yahoo a veces responde "Invalid Crumb" con muchas peticiones en paralelo
        try:
            info = t.info or {}
            if info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose"):
                break
        except Exception:
            pass
        time.sleep(0.8 * (attempt + 1))
    rev = _row(inc, "Total Revenue", "Operating Revenue")
    oi = _row(inc, "Operating Income", "Total Operating Income As Reported")
    ni = _row(inc, "Net Income", "Net Income Common Stockholders")
    intr = {y: abs(v) for y, v in _row(inc, "Interest Expense", "Interest Expense Non Operating").items()}
    eps = _row(inc, "Diluted EPS", "Basic EPS")
    eps_approx = False
    if not eps and ni:  # Yahoo omite EPS en algunos momentos: utilidad neta / acciones en circulación (aproximado)
        px_now = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
        sh = ((info.get("marketCap") or 0) / px_now if px_now else 0) or info.get("sharesOutstanding")  # mcap/precio incluye todas las clases de acciones
        if sh:
            eps = {y: v / sh for y, v in ni.items()}
            eps_approx = True
    taxr = _row(inc, "Tax Rate For Calcs")
    assets = _row(bs, "Total Assets")
    ca = _row(bs, "Current Assets")
    cl = _row(bs, "Current Liabilities")
    ic = _row(bs, "Invested Capital")
    if not ic:
        debt, eq = _row(bs, "Total Debt"), _row(bs, "Stockholders Equity", "Common Stock Equity")
        ic = {y: debt.get(y, 0) + eq[y] for y in eq}
    years = sorted(set(rev) | set(assets))[-5:]
    # precio de cierre al fin de cada año fiscal (para P/E histórico)
    px = {}
    for attempt in range(3):
        try:
            h = t.history(period="7y", auto_adjust=False)["Close"]
            h.index = h.index.tz_localize(None)
            for c in (inc.columns if inc is not None else []):
                s = h[:pd.Timestamp(c)]
                if len(s):
                    px[c.year] = float(s.iloc[-1])
            if px:
                break
        except Exception:
            pass
        time.sleep(0.8 * (attempt + 1))
    price = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
    return {
        "symbol": sym, "name": info.get("shortName") or sym, "sector": info.get("sector"),
        "price": price, "mcap": info.get("marketCap"), "trailing_eps": info.get("trailingEps"),
        "trailing_pe": info.get("trailingPE"), "shares": info.get("sharesOutstanding"),
        "years": years, "bsq": bsq, "eps_approx": eps_approx,
        "y": {y: {"rev": rev.get(y), "oi": oi.get(y), "ni": ni.get(y), "int": intr.get(y), "eps": eps.get(y),
                  "tax": taxr.get(y), "assets": assets.get(y), "ca": ca.get(y), "cl": cl.get(y),
                  "ic": ic.get(y), "px": px.get(y)} for y in years},
    }


def raw_company(sym):
    ok = lambda r: bool(r.get("price")) and any(v.get("px") for v in r["y"].values())
    return cached("rawco6:" + sym, 12 * 3600, lambda: _raw_company(sym), ok=ok)


def _fy(d):  # claves int se serializan como str en JSON
    return {int(k): v for k, v in d["y"].items()}


# ───────────────────────── series en el tiempo ─────────────────────────
def cr_company(raw: dict) -> dict:
    """Evolución del current ratio con fechas reales de balance (anuales + trimestrales)."""
    pts = sorted((raw.get("bsq") or {}).items())
    return {"dates": [d for d, _ in pts], "ca": [v["ca"] for _, v in pts], "cl": [v["cl"] for _, v in pts],
            "values": [v["ca"] / v["cl"] for _, v in pts], "freq": "balances trimestrales y anuales"}


def cr_aggregate(raws: list, weights: list) -> dict:
    """Agregado del índice: cuadrícula de fines de trimestre; cada empresa aporta su último balance conocido."""
    per = [sorted((r.get("bsq") or {}).items()) for r in raws]
    have = [i for i, p in enumerate(per) if p]
    if not have:
        return {"dates": [], "ca": [], "cl": [], "values": []}
    wtot = sum(weights[i] for i in have)
    first = min(per[i][0][0] for i in have)
    last = max(per[i][-1][0] for i in have)
    grid = [d.strftime("%Y-%m-%d") for d in pd.date_range(first, last, freq="QE")]
    out = {"dates": [], "ca": [], "cl": [], "values": [], "freq": "trimestral, último balance conocido de cada empresa"}
    for g in grid:
        ca = cl = cov = 0.0
        for i in have:
            prev = [(d, v) for d, v in per[i] if d <= g]
            if not prev:
                continue
            d, v = prev[-1]
            if (pd.Timestamp(g) - pd.Timestamp(d)).days > 400:
                continue
            ca += v["ca"]; cl += v["cl"]; cov += weights[i]
        if cl and cov / wtot >= 0.7:
            out["dates"].append(g); out["ca"].append(ca); out["cl"].append(cl); out["values"].append(ca / cl)
    return out


def demand_history(symbols: list, weights: dict) -> dict | None:
    """Precio compuesto (base 100, ponderado) y volumen negociado en USD (demanda), semanal, 2 años."""
    try:
        data = yf.download(symbols, period="2y", interval="1d", auto_adjust=True, progress=False, threads=True)
        if isinstance(data.columns, pd.MultiIndex):
            close, vol = data["Close"], data["Volume"]
        else:
            close, vol = data[["Close"]].rename(columns={"Close": symbols[0]}), data[["Volume"]].rename(columns={"Volume": symbols[0]})
        close = close.dropna(how="all")
        if close.empty:
            return None
        w = pd.Series({k: weights.get(k, 0) for k in close.columns})
        rebased = close / close.apply(lambda c: c.dropna().iloc[0] if c.notna().any() else float("nan"))
        avail = rebased.notna().mul(w, axis=1).sum(axis=1)
        idx = (rebased.fillna(0).mul(w, axis=1).sum(axis=1) / avail.replace(0, float("nan"))) * 100
        dv = (close * vol.reindex(close.index)).sum(axis=1, min_count=1)
        wk_idx = idx.resample("W-FRI").last().dropna()
        wk_dv = dv.resample("W-FRI").sum()
        if close.index[-1].weekday() < 3 and len(wk_dv) > 1:  # semana en curso incompleta
            wk_dv = wk_dv.iloc[:-1]
        wk_dv = wk_dv[wk_dv > 0]
        ma = wk_dv.rolling(10).mean()
        v4, v26 = float(wk_dv.iloc[-4:].mean()), float(wk_dv.iloc[-26:].mean())
        return {"price": {"dates": [d.strftime("%Y-%m-%d") for d in wk_idx.index], "values": [float(x) for x in wk_idx.values]},
                "volume": {"dates": [d.strftime("%Y-%m-%d") for d in wk_dv.index], "values": [float(x) for x in wk_dv.values],
                           "ma10": [None if pd.isna(x) else float(x) for x in ma.values]},
                "stats": {"vol4_vs_26": v4 / v26 - 1 if v26 else None,
                          "vol13_vs_prev13": float(wk_dv.iloc[-13:].sum() / wk_dv.iloc[-26:-13].sum() - 1) if len(wk_dv) >= 26 and wk_dv.iloc[-26:-13].sum() else None,
                          "px_chg_52w": float(wk_idx.iloc[-1] / wk_idx.iloc[-53] - 1) if len(wk_idx) > 53 else float(wk_idx.iloc[-1] / wk_idx.iloc[0] - 1),
                          "px_chg_13w": float(wk_idx.iloc[-1] / wk_idx.iloc[-14] - 1) if len(wk_idx) > 14 else None,
                          "last_week_usd": float(wk_dv.iloc[-1])},
                "n": len(symbols)}
    except Exception:
        return None


# ───────────────────────── métricas derivadas ─────────────────────────
def _div(a, b):
    return a / b if a is not None and b not in (None, 0) else None


def metrics_for_year(f):
    tax = f.get("tax")
    tax = 0.21 if tax is None or not (0 <= tax <= 0.4) else tax
    nopat = f["oi"] * (1 - tax) if f.get("oi") is not None else None
    return {
        "margin": _div(f.get("oi"), f.get("rev")),
        "roic": _div(nopat, f.get("ic")),
        "current_ratio": _div(f.get("ca"), f.get("cl")),
        "coverage": _div(f.get("oi"), f.get("int")) if f.get("int") else None,
        "pe": _div(f.get("px"), f.get("eps")) if (f.get("eps") or 0) > 0 else None,
    }


def company_block(raw: dict) -> dict:
    ys = _fy(raw)
    years = sorted(ys)
    series = {k: [] for k in ("revenue", "op_income", "assets", "margin", "roic", "current_ratio", "pe",
                              "coverage", "interest", "interest_yoy", "asset_turnover")}
    prev_int = None
    for y in years:
        f = ys[y]
        m = metrics_for_year(f)
        series["revenue"].append(f["rev"]); series["op_income"].append(f["oi"]); series["assets"].append(f["assets"])
        series["margin"].append(m["margin"]); series["roic"].append(m["roic"])
        series["current_ratio"].append(m["current_ratio"]); series["pe"].append(m["pe"])
        series["coverage"].append(m["coverage"]); series["interest"].append(f["int"])
        series["interest_yoy"].append(_div(f["int"], prev_int) if prev_int and f["int"] else None)
        series["asset_turnover"].append(_div(f["rev"], f["assets"]))
        prev_int = f["int"] if f["int"] else prev_int
    return {"years": [str(y) for y in years], "series": series}


def latest(series, key):
    for v in reversed(series[key]):
        if v is not None:
            return v
    return None


def _first_last(vals):
    pts = [(i, v) for i, v in enumerate(vals) if v is not None]
    return (pts[0], pts[-1]) if len(pts) >= 2 else (None, None)


def interest_stats(series):
    a, b = _first_last(series["interest"])
    if not a or not a[1]:
        return {"multiple": None, "cagr": None, "span": None}
    span = b[0] - a[0]
    mult = b[1] / a[1]
    return {"multiple": mult, "cagr": (mult ** (1 / span) - 1) if span > 0 and mult > 0 else None, "span": span}


def cagr(vals):
    a, b = _first_last(vals)
    if not a or not a[1] or a[1] <= 0 or b[1] <= 0:
        return None
    return (b[1] / a[1]) ** (1 / (b[0] - a[0])) - 1


# ───────────────────────── puntuación 0-100 ─────────────────────────
def score_fundamentals(l: dict, istats: dict):
    parts = {
        "Margen operativo": lin(l.get("margin"), 0.05, 0.30),
        "Rentabilidad (ROIC)": lin(l.get("roic"), 0.03, 0.20),
        "Liquidez (current ratio)": lin(l.get("current_ratio"), 0.8, 2.0),
        "Valoración (P/E)": lin(l.get("pe"), 45, 12) if l.get("pe") else None,
        "Cobertura de intereses": lin(l.get("coverage"), 2, 15) if l.get("coverage") else (100 if l.get("no_debt") else None),
        "Tendencia del gasto en intereses": lin(istats.get("multiple"), 3.0, 1.0) if istats.get("multiple") else None,
    }
    return {"score": mean(parts.values()), "parts": parts}


def label_score(s):
    if s is None: return "Sin datos"
    return ("Muy sólidos" if s >= 75 else "Sólidos" if s >= 60 else "Mixtos" if s >= 45 else "Débiles" if s >= 30 else "Frágiles")


# ───────────────────────── narrativa ─────────────────────────
def narrative(subject: str, blk: dict, l: dict, ist: dict, kind: str, extra: dict | None = None):
    s, yrs = blk["series"], blk["years"]
    sec = []
    mg = s["margin"]
    mg_first, mg_last = _first_last(mg)
    delta = (mg_last[1] - mg_first[1]) * 100 if mg_first else None
    rev_cagr, as_cagr = cagr(s["revenue"]), cagr(s["assets"])
    m = l.get("margin")
    txt = f"El margen operativo (utilidad operativa / ventas) de {subject} es {pct(m)}"
    if delta is not None:
        txt += f", {'+' if delta >= 0 else ''}{delta:.1f} pp frente a {yrs[mg_first[0]]}"
    txt += ". " + ("Es un negocio de alta calidad con poder de fijación de precios. " if m and m >= .25 else
                   "Es un margen saludable, por encima del promedio del mercado. " if m and m >= .15 else
                   "Es un margen moderado: poca holgura ante shocks de costos. " if m and m >= .08 else
                   "Margen delgado: cualquier presión de costos golpea el resultado. " if m is not None else "")
    if rev_cagr is not None:
        txt += f"Las ventas crecen a {pct(rev_cagr)} anual compuesto"
        if as_cagr is not None:
            txt += f" frente a {pct(as_cagr)} de los activos; " + (
                "el negocio crece más rápido que su base de activos (eficiencia en mejora)." if rev_cagr > as_cagr + .005 else
                "los activos crecen más rápido que las ventas (menor eficiencia del capital)." if as_cagr > rev_cagr + .005 else
                "ambos crecen a ritmo similar.")
    sec.append({"title": "Activos, ventas y margen", "text": txt,
                "tone": "good" if m and m >= .15 and (delta or 0) >= -1 else "warn" if m and m >= .08 else "bad"})

    r = l.get("roic")
    txt = f"La rentabilidad sobre el capital invertido (ROIC = utilidad operativa después de impuestos / capital invertido) es {pct(r)}. "
    txt += ("Muy por encima del costo de capital típico (8-10 %): cada dólar reinvertido crea valor significativo. " if r and r >= .15 else
            "Supera el costo de capital estimado: la empresa crea valor. " if r and r >= .10 else
            "Roza el costo de capital: crea poco valor adicional. " if r and r >= .06 else
            "Por debajo del costo de capital: destruye valor con el capital empleado. " if r is not None else "")
    sec.append({"title": "Rentabilidad (ROIC)", "text": txt, "tone": "good" if r and r >= .10 else "warn" if r and r >= .06 else "bad"})

    c = l.get("current_ratio")
    txt = f"El current ratio (activos corrientes / pasivos corrientes) es {num(c)}. " + (
        "Liquidez holgada: cubre más de 1,5 veces sus obligaciones de corto plazo. " if c and c >= 1.5 else
        "Liquidez adecuada (≥1,0), aunque con poco colchón. " if c and c >= 1.0 else
        "Por debajo de 1: los pasivos de corto plazo superan los activos líquidos; depende de flujo operativo o refinanciación (común en modelos con alta rotación o mucho cobro anticipado). " if c is not None else
        "No aplica o no hay datos (típico en bancos/aseguradoras). ")
    cr = (extra or {}).get("cr_ts")
    if cr and len(cr["values"]) >= 3:
        v = cr["values"]
        txt += (f"En el tiempo ({cr['dates'][0][:7]} → {cr['dates'][-1][:7]}) pasó de {v[0]:.2f} a {v[-1]:.2f} (mín {min(v):.2f}, máx {max(v):.2f}): "
                + ("la liquidez ha mejorado." if v[-1] > v[0] * 1.05 else "la liquidez se ha deteriorado." if v[-1] < v[0] * 0.95 else "se mantiene estable."))
    sec.append({"title": "Liquidez (current ratio)", "text": txt, "tone": "good" if c and c >= 1.5 else "warn" if c and c >= 1 else "bad" if c is not None else "warn"})

    pe = l.get("pe")
    txt = f"El P/E (precio / utilidad por acción) es {num(pe, 1)}. "
    if pe:
        g = rev_cagr or 0
        txt += ("Valoración exigente: el mercado descuenta crecimiento sostenido; poco margen de error. " if pe > 30 else
                "Valoración por encima de la media histórica del mercado (~16-20). " if pe > 22 else
                "Valoración en línea con la media histórica. " if pe > 14 else
                "Valoración baja: barata o con expectativas de deterioro. ")
        if g > 0:
            txt += f"Con ventas creciendo {pct(g)}, el múltiplo equivale a {pe / (g * 100):.1f} veces el crecimiento (PEG aprox.)."
    else:
        txt += "No es interpretable (utilidades negativas o sin dato)."
    sec.append({"title": "Valoración (P/E)", "text": txt, "tone": "good" if pe and pe <= 18 else "warn" if pe and pe <= 30 else "bad"})

    cov, mult = l.get("coverage"), ist.get("multiple")
    txt = ""
    if cov:
        txt += f"La cobertura de intereses (utilidad operativa / pago de intereses) es {cov:.1f}x. " + (
            "Carga financiera irrelevante frente al resultado. " if cov >= 10 else
            "Cobertura cómoda. " if cov >= 5 else "Cobertura ajustada: vulnerable a recesión o tasas altas. " if cov >= 2 else
            "Cobertura crítica: riesgo financiero real. ")
    elif l.get("no_debt"):
        txt += "No reporta gasto por intereses relevante: deuda financiera mínima. "
    if mult:
        txt += (f"El pago de intereses se multiplicó por {mult:.2f} en {ist['span']} años" +
                (f" ({pct(ist['cagr'])} anual). " if ist.get("cagr") is not None else ". ") +
                ("Crece mucho más rápido que lo razonable: vigila el apalancamiento. " if mult >= 2 else
                 "Aumento moderado. " if mult > 1.15 else "Estable o a la baja: desapalancamiento. "))
    sec.append({"title": "Deuda e intereses", "text": txt or "Sin datos de intereses.",
                "tone": "good" if (cov and cov >= 8) or l.get("no_debt") else "warn" if cov and cov >= 3 else "bad" if cov else "warn"})
    dm = (extra or {}).get("demand")
    if dm and dm.get("stats"):
        st = dm["stats"]
        r4, px = st.get("vol4_vs_26"), st.get("px_chg_13w")
        txt = (f"El volumen negociado (demanda) de las últimas 4 semanas es {r4*100:+.0f}% frente a su media de 26 semanas"
               if r4 is not None else "Sin datos recientes de volumen")
        txt += f"; el precio {'del conjunto' if kind == 'index' else ''} varió {pct(st.get('px_chg_52w'))} en 12 meses"
        txt += f" y {pct(px)} en el último trimestre. " if px is not None else ". "
        if r4 is not None and px is not None:
            txt += ("Precio al alza con volumen creciente: la demanda confirma el movimiento. " if px > 0 and r4 > .05 else
                    "Precio al alza con volumen decreciente: el avance pierde convicción. " if px > 0 and r4 < -.05 else
                    "Precio a la baja con volumen creciente: venta con presión (distribución o capitulación). " if px < 0 and r4 > .05 else
                    "Precio a la baja con volumen decreciente: la presión vendedora se agota. " if px < 0 and r4 < -.05 else
                    "Demanda estable, sin señal clara de confirmación o divergencia. ")
        sec.append({"title": "Demanda histórica (volumen negociado)", "text": txt,
                    "tone": "good" if (px or 0) > 0 and (r4 or 0) >= -.05 else "warn" if abs(px or 0) < .03 else "bad" if (px or 0) < 0 and (r4 or 0) > .05 else "warn"})
    return sec


def conclusion_text(subject, score, l, kind):
    lab = label_score(score).lower()
    strengths, risks = [], []
    if (l.get("margin") or 0) >= .20: strengths.append("márgenes altos")
    if (l.get("roic") or 0) >= .12: strengths.append("alto retorno sobre el capital")
    if (l.get("current_ratio") or 0) >= 1.5: strengths.append("liquidez holgada")
    if (l.get("coverage") or 0) >= 8 or l.get("no_debt"): strengths.append("deuda cómoda")
    if (l.get("pe") or 0) > 30: risks.append("valoración exigente")
    if l.get("current_ratio") is not None and l["current_ratio"] < 1: risks.append("liquidez de corto plazo ajustada")
    if l.get("coverage") is not None and l["coverage"] < 4: risks.append("cobertura de intereses limitada")
    if l.get("margin") is not None and l["margin"] < .08: risks.append("márgenes delgados")
    t = f"Fundamentales {lab} ({score:.0f}/100)" if score is not None else "Sin datos suficientes"
    if strengths: t += f". Fortalezas: {', '.join(strengths)}"
    if risks: t += f". Riesgos: {', '.join(risks)}"
    return t + "."


# ───────────────────────── orquestadores ─────────────────────────
def analyze_company(info: dict) -> dict:
    raw = raw_company(info["symbol"])
    blk = company_block(raw)
    s = blk["series"]
    pe_now = raw.get("trailing_pe") or (raw["price"] / raw["trailing_eps"] if raw.get("price") and (raw.get("trailing_eps") or 0) > 0 else None)
    cov_l = latest(s, "coverage")
    l = {"margin": latest(s, "margin"), "roic": latest(s, "roic"), "current_ratio": latest(s, "current_ratio"),
         "pe": pe_now, "coverage": cov_l,
         "no_debt": cov_l is None and latest(s, "interest") in (None, 0)}
    ist = interest_stats(s)
    sc = score_fundamentals(l, ist)
    # P/E: serie histórica + punto actual
    blk["pe_now"] = pe_now
    cr_ts = cr_company(raw)
    demand = demand_history([info["symbol"]], {info["symbol"]: 1.0})
    nar = narrative(info["name"], blk, l, ist, "company", {"cr_ts": cr_ts, "demand": demand})
    if l["margin"] is None and l["current_ratio"] is None:
        nar.insert(0, {"title": "Aviso: empresa del sector financiero", "tone": "warn",
                       "text": "Bancos y aseguradoras no reportan ingreso operativo, ventas ni activos corrientes en el formato estándar, por lo que margen operativo, ROIC y current ratio no son calculables con estos datos. "
                               "La puntuación se basa solo en los indicadores disponibles y tiene baja confianza; para este sector conviene complementar con ROE, ratio de capital y morosidad."})
    return {"mode": "company", "symbol": info["symbol"], "name": info["name"], "sector": raw.get("sector"),
            "price": raw.get("price"), "mcap": raw.get("mcap"), "cr_ts": cr_ts, "demand": demand, **blk, "latest": l, "interest": ist,
            "score": sc["score"], "score_parts": sc["parts"], "label": label_score(sc["score"]),
            "narrative": nar,
            "conclusion": conclusion_text(info["name"], sc["score"], l, "company")}


def _weights(key):
    syms = [x for x in MEMBERS[key] if x != "GOOG"]  # GOOG es otra clase de Alphabet: su capitalización ya está en GOOGL
    def cap(sym):
        def f():
            t = yf.Ticker(sym)
            try:
                fi = t.fast_info
                return {"mcap": float(fi["market_cap"]), "price": float(fi["last_price"])}
            except Exception:
                return {"mcap": None, "price": None}
        return cached("fi:" + sym, 6 * 3600, f)
    with ThreadPoolExecutor(8) as ex:
        data = list(ex.map(cap, syms))
    mode = INDICES[key]["weighting"]
    vals = {s: (d["price"] if mode == "price" else d["mcap"]) for s, d in zip(syms, data) if d.get("price") and d.get("mcap")}
    # Alphabet: GOOGL+GOOG comparten una misma capitalización (dos clases) -> el valor de mercado ya es total por clase en Yahoo
    tot = sum(vals.values())
    ordered = sorted(vals.items(), key=lambda kv: -kv[1])
    out, cum = [], 0.0
    for s, v in ordered:
        w = v / tot
        out.append({"symbol": s, "weight": w})
        cum += w
        if cum >= COVER:
            break
    return out, tot, mode


def analyze_index(info: dict) -> dict:
    key = info["key"]
    members, _, mode = _weights(key)
    syms = [m["symbol"] for m in members]
    with ThreadPoolExecutor(5) as ex:
        raws = list(ex.map(raw_company, syms))
    # normalizar pesos dentro del 80 %
    tw = sum(m["weight"] for m in members)
    for m, r in zip(members, raws):
        m["name"], m["sector"], m["w80"] = r["name"], r.get("sector"), m["weight"] / tw
    # agregado: suma de numeradores y denominadores solo de empresas con ambos datos
    all_years = sorted({int(y) for r in raws for y in r["y"]})
    def ysum(y, f):
        return sum(r["y"][str(y)][f] for r in raws if str(y) in r["y"] and r["y"][str(y)].get(f) is not None)
    def ratio(y, n, d, fn=lambda x: x):
        num_, den_ = 0.0, 0.0
        for r in raws:
            v = r["y"].get(str(y))
            if v and v.get(n) is not None and v.get(d):
                num_ += fn(v[n]); den_ += v[d]
        return num_ / den_ if den_ else None, den_
    years, series = [], {k: [] for k in ("revenue", "op_income", "assets", "margin", "roic", "current_ratio", "pe", "coverage", "interest", "interest_yoy", "asset_turnover")}
    prev = None
    for y in all_years:
        have = sum(m["w80"] for m, r in zip(members, raws) if str(y) in r["y"] and r["y"][str(y)].get("rev"))
        if have < 0.75:
            continue
        years.append(str(y))
        series["revenue"].append(ysum(y, "rev")); series["op_income"].append(ysum(y, "oi")); series["assets"].append(ysum(y, "assets"))
        series["margin"].append(ratio(y, "oi", "rev")[0])
        nopat = 0.0; ic_sum = 0.0
        for r in raws:
            v = r["y"].get(str(y))
            if v and v.get("oi") is not None and v.get("ic"):
                t = v.get("tax"); t = 0.21 if t is None or not (0 <= t <= .4) else t
                nopat += v["oi"] * (1 - t); ic_sum += v["ic"]
        series["roic"].append(nopat / ic_sum if ic_sum else None)
        series["current_ratio"].append(ratio(y, "ca", "cl")[0])
        i_sum = ysum(y, "int")
        oi_cov = sum(r["y"][str(y)]["oi"] for r in raws if str(y) in r["y"] and r["y"][str(y)].get("oi") is not None and r["y"][str(y)].get("int"))
        i_cov = sum(r["y"][str(y)]["int"] for r in raws if str(y) in r["y"] and r["y"][str(y)].get("oi") is not None and r["y"][str(y)].get("int"))
        series["coverage"].append(oi_cov / i_cov if i_cov else None)
        series["interest"].append(i_sum or None)
        series["interest_yoy"].append(i_sum / prev if prev and i_sum else None)
        series["asset_turnover"].append(ratio(y, "rev", "assets")[0])
        series["pe"].append(None)
        prev = i_sum or prev
    mcap = sum(r["mcap"] for r in raws if r.get("mcap"))
    ni_last = sum(r["y"][str(max(int(k) for k in r["y"]))]["ni"] or 0 for r in raws if r["y"] and r.get("mcap") and (r["y"][str(max(int(k) for k in r["y"]))].get("ni") or 0) > 0)
    mc_pos = sum(r["mcap"] for r in raws if r["y"] and r.get("mcap") and (r["y"][str(max(int(k) for k in r["y"]))].get("ni") or 0) > 0)
    pe_now = mc_pos / ni_last if ni_last else None
    cov_l = latest(series, "coverage")
    l = {"margin": latest(series, "margin"), "roic": latest(series, "roic"), "current_ratio": latest(series, "current_ratio"),
         "pe": pe_now, "coverage": cov_l, "no_debt": False}
    ist = interest_stats(series)
    sc = score_fundamentals(l, ist)
    blk = {"years": years, "series": series, "pe_now": pe_now}
    # tabla comparativa por empresa
    table = []
    for m, r in zip(members, raws):
        ys = _fy(r)
        if not ys: continue
        ly = max(ys)
        mm = metrics_for_year(ys[ly])
        ints = [ys[y]["int"] for y in sorted(ys) if ys[y].get("int")]
        pe = r.get("trailing_pe") or (r["price"] / r["trailing_eps"] if r.get("price") and (r.get("trailing_eps") or 0) > 0 else None)
        table.append({"symbol": m["symbol"], "name": m["name"], "sector": m["sector"], "weight": m["w80"],
                      "margin": mm["margin"], "roic": mm["roic"], "current_ratio": mm["current_ratio"], "pe": pe,
                      "coverage": mm["coverage"], "interest_multiple": (ints[-1] / ints[0]) if len(ints) >= 2 else None,
                      "revenue": ys[ly].get("rev"), "assets": ys[ly].get("assets")})
    # medianas ponderadas simples
    def med(k):
        v = sorted(t[k] for t in table if t[k] is not None)
        return v[len(v) // 2] if v else None
    medians = {k: med(k) for k in ("margin", "roic", "current_ratio", "pe", "coverage")}
    # concentración por sector
    sect = {}
    for m in members:
        sect[m["sector"] or "Otros"] = sect.get(m["sector"] or "Otros", 0) + m["w80"]
    cr_ts = cr_aggregate(raws, [m["w80"] for m in members])
    demand = demand_history(syms, {m["symbol"]: m["w80"] for m in members})
    # P/E histórico por empresa: precio al cierre fiscal / EPS diluido, más valor actual
    pe_years = sorted({int(y) for r in raws for y in r["y"]})[-5:]
    pe_hist = {"years": [str(y) for y in pe_years] + ["Actual"], "series": []}
    for m, r, t_ in zip(members, raws, [None] * len(members)):
        vals = []
        for y in pe_years:
            f = r["y"].get(str(y)) or {}
            vals.append(f["px"] / f["eps"] if f.get("px") and (f.get("eps") or 0) > 0 else None)
        now = r.get("trailing_pe") or (r["price"] / r["trailing_eps"] if r.get("price") and (r.get("trailing_eps") or 0) > 0 else None)
        pe_hist["series"].append({"symbol": m["symbol"], "name": m["name"], "weight": m["w80"], "values": vals + [now]})
    nar = narrative(info["name"] + " (agregado ponderado)", blk, l, ist, "index", {"cr_ts": cr_ts, "demand": demand})
    nar.append({"title": "Dispersión interna", "tone": "warn",
                "text": f"Mediana de las {len(table)} empresas: margen {pct(medians['margin'])}, ROIC {pct(medians['roic'])}, "
                        f"current ratio {num(medians['current_ratio'])}, P/E {num(medians['pe'], 1)}. "
                        "Cuando el agregado (ponderado por tamaño) supera a la mediana, el desempeño depende de unas pocas mega-capitalizaciones; "
                        "cuando coinciden, la calidad es amplia. " +
                        ("Aquí el agregado va por encima de la mediana en margen: concentración de calidad en las más grandes. " if l["margin"] and medians["margin"] and l["margin"] > medians["margin"] * 1.1 else
                         "Aquí el agregado queda por debajo de la mediana en margen: las mayores posiciones (por ejemplo comercio minorista o hardware) tienen márgenes menores que la empresa típica del bloque, y arrastran el promedio ponderado. " if l["margin"] and medians["margin"] and l["margin"] < medians["margin"] * 0.9 else
                         "Agregado y mediana similares: calidad repartida. ")})
    top3 = sum(m["w80"] for m in members[:3])
    return {"mode": "index", "symbol": info["symbol"], "name": info["name"], "weighting": mode, "n_members": len(members),
            "coverage_target": COVER, "top3_weight": top3, "cr_ts": cr_ts, "demand": demand, "pe_hist": pe_hist, "years": years, "series": series, "pe_now": pe_now,
            "latest": l, "interest": ist, "score": sc["score"], "score_parts": sc["parts"], "label": label_score(sc["score"]),
            "members": members, "table": table, "medians": medians, "sectors": sect,
            "narrative": nar,
            "conclusion": conclusion_text(info["name"], sc["score"], l, "index") +
                          f" Las 3 mayores posiciones concentran {top3*100:.0f}% del bloque analizado.",
            "method": ("Ponderación por precio (Dow)" if mode == "price" else "Ponderación por capitalización bursátil") +
                      f"; se analizan las empresas necesarias para cubrir el {COVER*100:.0f}% de la ponderación entre los mayores constituyentes. "
                      "Ratios agregados = suma de numeradores / suma de denominadores (equivale a ponderar por tamaño)."}


def analyze(info: dict) -> dict:
    key = f"fund8:{info['type']}:{info.get('key') or info['symbol']}"
    fn = (lambda: analyze_index(info)) if info["type"] == "index" else (lambda: analyze_company(info))
    return cached(key, 3 * 3600, fn)
