"""Matriz 3 · Momentum: medias móviles, COT (CFTC) y volumen / open interest de futuros CME."""
import warnings

import numpy as np
import pandas as pd
import requests
import yfinance as yf

from .util import cached, lin, mean

warnings.filterwarnings("ignore")
MAS = [200, 100, 80, 66]
COT_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"  # Legacy Futures Only (no comercial / comercial)


def _hist(sym, period="2y"):
    h = yf.Ticker(sym).history(period=period, auto_adjust=True)
    h.index = h.index.tz_localize(None)
    return h


def mas_block(sym):
    h = _hist(sym, "3y")
    c = h["Close"]
    ma = {n: c.rolling(n).mean() for n in MAS}
    last = float(c.iloc[-1])
    n_show = 260
    rows = []
    for n in MAS:
        v = float(ma[n].iloc[-1])
        slope = float(ma[n].iloc[-1] / ma[n].iloc[-11] - 1)
        rows.append({"n": n, "value": v, "dist": last / v - 1, "above": last > v, "slope10": slope})
    # cruces recientes 66 vs 200
    d = (ma[66] - ma[200]).dropna()
    cross = None
    sign = np.sign(d)
    ch = sign[sign.diff().fillna(0) != 0]
    if len(ch) and (d.index[-1] - ch.index[-1]).days <= 120:
        cross = {"type": "golden" if ch.iloc[-1] > 0 else "death", "date": ch.index[-1].strftime("%Y-%m-%d")}
    stacked = last > ma[66].iloc[-1] > ma[80].iloc[-1] > ma[100].iloc[-1] > ma[200].iloc[-1]
    inverted = last < ma[66].iloc[-1] < ma[80].iloc[-1] < ma[100].iloc[-1] < ma[200].iloc[-1]
    idx = c.index[-n_show:]
    ret = {k: float(last / c.iloc[-1 - d_] - 1) for k, d_ in (("1m", 21), ("3m", 63), ("6m", 126), ("12m", 252)) if len(c) > d_}
    hi = float(c.iloc[-252:].max())
    return {"price": last, "dates": [x.strftime("%Y-%m-%d") for x in idx], "close": [float(x) for x in c.loc[idx]],
            "ma": {str(n): [None if pd.isna(x) else float(x) for x in ma[n].loc[idx]] for n in MAS},
            "rows": rows, "cross": cross, "stacked_bull": bool(stacked), "stacked_bear": bool(inverted),
            "returns": ret, "off_high": last / hi - 1}


def cot_block(code):
    params = {"$where": f"cftc_contract_market_code='{code}'", "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": 200}
    r = requests.get(COT_URL, params=params, timeout=30)
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    if df.empty:
        raise ValueError("Sin datos COT")
    df["date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"])
    cols = {"open_interest_all": "oi", "noncomm_positions_long_all": "nc_l", "noncomm_positions_short_all": "nc_s",
            "comm_positions_long_all": "c_l", "comm_positions_short_all": "c_s",
            "nonrept_positions_long_all": "nr_l", "nonrept_positions_short_all": "nr_s"}
    for k, v in cols.items():
        df[v] = pd.to_numeric(df[k], errors="coerce")
    df = df.sort_values("date").reset_index(drop=True)
    df["nc_net"], df["c_net"] = df.nc_l - df.nc_s, df.c_l - df.c_s
    last, prev = df.iloc[-1], df.iloc[-2]
    win = df.iloc[-156:]  # ~3 años
    def pr(col):
        return float((win[col] < last[col]).mean() * 100)
    def grp(l, s):
        return {"long": float(last[l]), "short": float(last[s]), "net": float(last[l] - last[s]),
                "long_pct_oi": float(last[l] / last.oi), "short_pct_oi": float(last[s] / last.oi),
                "d_net": float((last[l] - last[s]) - (prev[l] - prev[s]))}
    d52 = df.iloc[-104:]
    return {
        "name": df.iloc[-1]["market_and_exchange_names"], "report_date": last["date"].strftime("%Y-%m-%d"),
        "oi": float(last.oi), "d_oi": float(last.oi - prev.oi),
        "noncomm": grp("nc_l", "nc_s"), "comm": grp("c_l", "c_s"),
        "nc_index": pr("nc_net"), "c_index": pr("c_net"),
        "dates": [x.strftime("%Y-%m-%d") for x in d52["date"]],
        "nc_net_hist": [float(x) for x in d52.nc_net], "c_net_hist": [float(x) for x in d52.c_net],
        "oi_hist": [float(x) for x in d52.oi],
        "nc_long_pct": [float(x) for x in (d52.nc_l / d52.oi)], "nc_short_pct": [float(x) for x in (d52.nc_s / d52.oi)],
        "c_long_pct": [float(x) for x in (d52.c_l / d52.oi)], "c_short_pct": [float(x) for x in (d52.c_s / d52.oi)],
    }


def volume_block(future):
    h = _hist(future, "1y")
    h = h[h["Volume"] > 0]
    vol = h["Volume"]
    return {"future": future, "dates": [x.strftime("%Y-%m-%d") for x in h.index], "volume": [float(x) for x in vol],
            "price": [float(x) for x in h["Close"]], "vol_avg20": float(vol.iloc[-20:].mean()), "vol_avg100": float(vol.iloc[-100:].mean()),
            "vol_last": float(vol.iloc[-1])}


def _narrative(mb, cot, vol, info):
    sec = []
    ab = sum(r["above"] for r in mb["rows"])
    pos = ", ".join(f"{'sobre' if r['above'] else 'bajo'} la MA{r['n']} ({r['dist']*100:+.1f}%)" for r in mb["rows"])
    t = f"El precio está {pos}. "
    if mb["stacked_bull"]: t += "Alineación alcista perfecta (precio > MA66 > MA80 > MA100 > MA200): tendencia limpia y sostenida. "
    elif mb["stacked_bear"]: t += "Alineación bajista perfecta: tendencia descendente ordenada. "
    elif ab == 4: t += "Precio sobre las cuatro medias, aunque no totalmente ordenadas: tendencia alcista con ruido. "
    elif ab == 0: t += "Precio bajo todas las medias: control vendedor. "
    else: t += "Medias en conflicto: fase de transición/rango; las medias cortas (66/80) suelen ser el soporte o resistencia inmediato. "
    if mb["cross"]:
        t += f"Cruce reciente de MA66/MA200 ({'dorado' if mb['cross']['type']=='golden' else 'de la muerte'}) el {mb['cross']['date']}. "
    r = mb["returns"]
    t += f"Rendimientos: 1m {r.get('1m',0)*100:+.1f}%, 3m {r.get('3m',0)*100:+.1f}%, 12m {r.get('12m',0)*100:+.1f}%; está a {abs(mb['off_high'])*100:.1f}% de su máximo de 52 semanas."
    sec.append({"title": "Medias móviles 200 / 100 / 80 / 66", "text": t, "tone": "good" if ab >= 3 else "warn" if ab == 2 else "bad"})
    if cot:
        nc, c = cot["noncomm"], cot["comm"]
        t = (f"Reporte COT del {cot['report_date']} sobre {cot['name'].split(' - ')[0].title()}. Open interest: {cot['oi']:,.0f} contratos ({cot['d_oi']:+,.0f} en la semana). "
             f"No comerciales (especuladores): {nc['long_pct_oi']*100:.0f}% del OI en largo y {nc['short_pct_oi']*100:.0f}% en corto → neto {nc['net']:+,.0f} ({nc['d_net']:+,.0f} semanal). "
             f"Comerciales (coberturistas): {c['long_pct_oi']*100:.0f}% largo / {c['short_pct_oi']*100:.0f}% corto → neto {c['net']:+,.0f}. ")
        t += (f"El posicionamiento neto especulativo está en el percentil {cot['nc_index']:.0f} de los últimos 3 años: " +
              ("muy cargado al alza — apoyo a la tendencia, pero riesgo de posiciones abarrotadas. " if cot["nc_index"] >= 80 else
               "sesgo alcista moderado. " if cot["nc_index"] >= 55 else "neutral. " if cot["nc_index"] >= 45 else
               "sesgo bajista moderado. " if cot["nc_index"] > 20 else "muy bajista — posible agotamiento vendedor si el precio se estabiliza. "))
        t += ("Los comerciales operan habitualmente en contra de la tendencia (cobertura): un neto comercial muy corto acompaña los mercados alcistas; " 
              "las divergencias fuertes entre ambos grupos anticipan giros.")
        sec.append({"title": "COT: no comerciales vs comerciales", "text": t,
                    "tone": "good" if cot["nc_index"] >= 55 and cot["nc_index"] < 90 else "warn" if cot["nc_index"] >= 35 else "bad"})
    if vol:
        ratio = vol["vol_avg20"] / vol["vol_avg100"] - 1
        t = (f"Futuro {vol['future']}: volumen medio 20d {vol['vol_avg20']:,.0f} contratos, {ratio*100:+.0f}% vs su media de 100d. " +
             ("Participación en aumento: valida los movimientos recientes. " if ratio > .1 else
              "Participación en retroceso: los movimientos pierden convicción. " if ratio < -.1 else "Participación estable. "))
        if cot: t += f"El open interest {'sube' if cot['d_oi']>0 else 'baja'} en la última semana ({cot['d_oi']:+,.0f}): " + ("entra dinero nuevo en la tendencia." if cot['d_oi']>0 else "se liquidan posiciones.")
        sec.append({"title": "Volumen y open interest (CME)", "text": t, "tone": "good" if ratio > .1 else "warn"})
    return sec


def analyze(info: dict) -> dict:
    def run():
        mb = mas_block(info["symbol"])
        try: cot = cot_block(info["cot"])
        except Exception as e: cot = None
        try: vol = volume_block(info["future"])
        except Exception: vol = None
        ma_pts = (sum(r["above"] for r in mb["rows"]) * 20) + (20 if mb["rows"][3]["value"] > mb["rows"][0]["value"] else 0)  # MA66>MA200
        score = ma_pts * 0.6 + cot["nc_index"] * 0.4 if cot else float(ma_pts)
        lab = ("Tendencia alcista fuerte" if score >= 75 else "Sesgo alcista" if score >= 58 else "Neutral / transición" if score >= 42 else "Sesgo bajista" if score >= 25 else "Tendencia bajista")
        sec = _narrative(mb, cot, vol, info)
        return {"mas": mb, "cot": cot, "volume": vol, "score": score, "label": lab, "narrative": sec,
                "cot_name": info.get("cot_name"), "future": info["future"],
                "conclusion": f"Momentum {score:.0f}/100 — {lab}. " + (
                    "Precio y posicionamiento institucional apuntan en la misma dirección." if (ma_pts >= 60 and cot and cot['nc_index'] >= 55) or (ma_pts <= 40 and cot and cot['nc_index'] <= 45)
                    else "Hay divergencia entre la tendencia de precio y el posicionamiento: señal de cautela." if cot else ""),
                "note": "Volumen: Yahoo Finance (futuro continuo). Open interest y posiciones: CFTC Commitments of Traders (semanal, rezago de 3 días). El open interest total por vencimiento de CME no tiene API pública gratuita."}
    return cached(f"mom3:{info['symbol']}:{info['cot']}", 1800, run)
