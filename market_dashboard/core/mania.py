"""Matriz 2 · Manía: Fear & Greed, tono de noticias, tendencia del día, culto al CEO, FOMO y repetición."""
import re
import warnings
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
import requests
import yfinance as yf
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from .util import cached, lin, mean

warnings.filterwarnings("ignore")

CEOS = ["Elon Musk", "Jensen Huang", "Sam Altman", "Mark Zuckerberg", "Jeff Bezos", "Warren Buffett",
        "Tim Cook", "Satya Nadella", "Jamie Dimon", "Lisa Su"]
FOMO_TERMS = ["all-time high", "record high", "record-breaking", "fomo", "bubble", "frenzy", "euphoria", "meme stock",
              "to the moon", "ai boom", "ai frenzy", "mania", "surge", "soar", "skyrocket", "rally", "melt-up",
              "must-buy", "can't miss", "everyone is buying", "parabolic", "next nvidia", "get in now", "red-hot", "hype"]
FEAR_TERMS = ["crash", "plunge", "collapse", "panic", "selloff", "sell-off", "recession", "capitulation", "fear", "tumble", "rout"]
STOP = set("""a an the and or of to in on for with at by from as is are was be been it its this that these those after before over
under into up down out new says say said will would could may might can how why what who when where vs us s u inc corp co ltd plc
stock stocks shares share market markets wall street today week year amid than more most less just about their his her has have had
not no yes era begin launch trading hour hours live updates watch news price time why get gets now here his hers our your you we they them one two per also still next first last top big""".split())

_vader = SentimentIntensityAnalyzer()
_vader.lexicon.update({"rally": 2.0, "rallies": 2.0, "surge": 2.0, "surges": 2.0, "soar": 2.2, "soars": 2.2, "record": 1.5,
                       "beats": 1.6, "beat": 1.2, "upgrade": 1.8, "bullish": 2.2, "boom": 1.8, "plunge": -2.5, "plunges": -2.5,
                       "crash": -3.0, "selloff": -2.3, "sell-off": -2.3, "tumble": -2.0, "slump": -2.0, "bearish": -2.2,
                       "downgrade": -1.8, "recession": -2.2, "bubble": -1.2, "miss": -1.5, "misses": -1.5, "layoffs": -1.8,
                       "rout": -2.4, "fears": -1.6, "fear": -1.6, "tariff": -0.8, "tariffs": -0.8, "probe": -1.0, "lawsuit": -1.4})
HDR = {"User-Agent": "MarketWeather/1.0 (educational dashboard)"}


# ───────────────────────── Fear & Greed (índice compuesto propio) ─────────────────────────
def _pct_rank(s: pd.Series, win=252, minp=100):
    return s.rolling(win, min_periods=minp).apply(lambda w: (w[:-1] < w[-1]).mean() * 100, raw=True)


def fear_greed():
    tick = ["^GSPC", "^VIX", "RSP", "SPY", "TLT", "HYG", "LQD"]
    d = yf.download(tick, period="3y", auto_adjust=True, progress=False)["Close"].dropna(how="all").ffill()
    spx, vix = d["^GSPC"], d["^VIX"]
    comp = {
        "Momentum del S&P 500 (vs media 125d)": spx / spx.rolling(125).mean() - 1,
        "Fortaleza de precio (posición en rango 52s)": (spx - spx.rolling(252).min()) / (spx.rolling(252).max() - spx.rolling(252).min()),
        "Amplitud (RSP/SPY, 20d)": (d["RSP"] / d["SPY"]).pct_change(20),
        "Volatilidad (VIX vs media 50d, invertido)": -(vix / vix.rolling(50).mean() - 1),
        "Demanda de refugio (SPY - TLT, 20d)": d["SPY"].pct_change(20) - d["TLT"].pct_change(20),
        "Demanda de bonos basura (HYG/LQD, 20d)": (d["HYG"] / d["LQD"]).pct_change(20),
    }
    scores = pd.DataFrame({k: _pct_rank(v) for k, v in comp.items()}).dropna()
    total = scores.mean(axis=1)
    hist = total[-180:]
    last = scores.iloc[-1]
    return {
        "value": float(total.iloc[-1]), "prev_week": float(total.iloc[-6]), "prev_month": float(total.iloc[-22]),
        "dates": [x.strftime("%Y-%m-%d") for x in hist.index], "history": [float(x) for x in hist.values],
        "components": [{"name": k, "score": float(v)} for k, v in last.items()],
        "vix": float(vix.iloc[-1]), "spx": float(spx.iloc[-1]),
    }


def fg_label(v):
    return ("Miedo extremo" if v < 25 else "Miedo" if v < 45 else "Neutral" if v < 55 else "Codicia" if v < 75 else "Codicia extrema")


# ───────────────────────── Noticias ─────────────────────────
def _rss(query: str, when="7d"):
    url = f"https://news.google.com/rss/search?q={quote_plus(query + ' when:' + when)}&hl=en-US&gl=US&ceid=US:en"
    r = requests.get(url, headers=HDR, timeout=20)
    r.raise_for_status()
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
        except Exception:
            continue
        out.append({"title": title, "source": src, "dt": dt, "tone": _vader.polarity_scores(title)["compound"]})
    return out


def _tone_label(t):
    return "Muy positivo" if t > .25 else "Positivo" if t > .08 else "Neutral" if t > -.08 else "Negativo" if t > -.25 else "Muy negativo"


def _tokens(t):
    return [w for w in re.findall(r"[A-Za-z][A-Za-z\-]+", t.lower()) if w not in STOP and len(w) > 2]


def _repetition(heads):
    toks = [set(_tokens(h["title"])) for h in heads]
    dup = 0
    for i, a in enumerate(toks):
        for b in toks[:i]:
            if a and b and len(a & b) / len(a | b) >= 0.5:
                dup += 1
                break
    return dup / len(heads) if heads else 0.0


def _news(info: dict):
    subject = info["name"] if info["type"] == "index" else info["name"].split(",")[0]
    sq = {"sp500": "S&P 500", "nasdaq": "Nasdaq", "dow": "Dow Jones"}.get(info.get("key"), None)
    subj_query = f'{sq} stocks' if sq else f'"{subject}" stock'
    ceo = info.get("ceo")
    ceo_clean = re.sub(r"^(Mr|Ms|Mrs|Dr)\.?\s+", "", ceo or "").replace("  ", " ") if ceo else None
    jobs = {"market": ("stock market Wall Street", "7d"), "subject": (subj_query, "7d")}
    for c in CEOS:
        jobs["ceo:" + c] = (f'"{c}"', "1d")
    if ceo_clean and ceo_clean.split()[-1].lower() not in [c.split()[-1].lower() for c in CEOS]:
        jobs["ceo:" + ceo_clean] = (f'"{ceo_clean}"', "1d")

    def run(kv):
        try:
            return kv[0], _rss(*kv[1])
        except Exception:
            return kv[0], []
    with ThreadPoolExecutor(6) as ex:
        res = dict(ex.map(run, jobs.items()))
    market, subj = res["market"], res["subject"]
    now = datetime.now(timezone.utc)

    def daily(items):
        df = pd.DataFrame([{"d": x["dt"].strftime("%Y-%m-%d"), "t": x["tone"]} for x in items])
        if df.empty:
            return []
        g = df.groupby("d")["t"].agg(["mean", "count"]).reset_index()
        return [{"date": r["d"], "tone": float(r["mean"]), "n": int(r["count"])} for _, r in g.iterrows()]
    days = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    dm, ds = {x["date"]: x for x in daily(market)}, {x["date"]: x for x in daily(subj)}
    tone_series = {"dates": days,
                   "market": [dm.get(d, {}).get("tone") for d in days], "market_n": [dm.get(d, {}).get("n", 0) for d in days],
                   "subject": [ds.get(d, {}).get("tone") for d in days], "subject_n": [ds.get(d, {}).get("n", 0) for d in days]}
    pool = market + subj
    last24 = [x for x in pool if now - x["dt"] <= timedelta(hours=30)] or pool[:40]
    cnt = Counter()
    for h in last24:
        w = _tokens(h["title"])
        cnt.update(set(w))
        cnt.update({" ".join(p) for p in zip(w, w[1:])})
    bigr = [(k, v) for k, v in cnt.items() if v >= 3]
    trending = sorted(bigr, key=lambda kv: (-(kv[1] * (1.4 if " " in kv[0] else 1)), kv[0]))
    seen, trend_out = [], []
    for k, v in trending:
        if any(k in s or s in k for s in seen):
            continue
        seen.append(k); trend_out.append({"term": k, "count": v})
        if len(trend_out) >= 14:
            break
    # FOMO / miedo
    def hits(terms):
        c = Counter()
        for h in pool:
            tl = h["title"].lower()
            for t in terms:
                if t in tl:
                    c[t] += 1
        return c
    fomo, fear = hits(FOMO_TERMS), hits(FEAR_TERMS)
    n = max(len(pool), 1)
    fomo_rate, fear_rate = sum(fomo.values()) / n, sum(fear.values()) / n
    # culto al CEO
    ceo_rows = []
    for c in [k[4:] for k in res if k.startswith("ceo:")]:
        its = res["ceo:" + c]
        ceo_rows.append({"name": c, "n24h": len(its), "tone": mean([x["tone"] for x in its]) if its else None,
                         "top": its[0]["title"] if its else None, "is_company_ceo": bool(ceo_clean) and c.split()[-1].lower() == ceo_clean.split()[-1].lower()})
    ceo_rows.sort(key=lambda r: -r["n24h"])
    names_l = [c.lower().split()[-1] for c in CEOS]
    mentions = sum(1 for h in market + subj if any(c.lower() in h["title"].lower() for c in CEOS))
    ceo_share = mentions / n
    top_heads = sorted(last24, key=lambda x: -abs(x["tone"]))[:6]
    return {
        "subject": subject, "n_headlines": len(pool), "tone_series": tone_series,
        "tone_market": mean([x["tone"] for x in market]), "tone_subject": mean([x["tone"] for x in subj]),
        "tone_market_24h": mean([x["tone"] for x in market if now - x["dt"] <= timedelta(hours=30)]),
        "tone_label": _tone_label(mean([x["tone"] for x in pool]) or 0),
        "trending": trend_out,
        "headlines": [{"title": h["title"], "source": h["source"], "tone": h["tone"],
                       "when": h["dt"].strftime("%d %b %H:%M UTC")} for h in top_heads],
        "fomo": {"rate": fomo_rate, "terms": fomo.most_common(6), "fear_rate": fear_rate, "fear_terms": fear.most_common(5)},
        "repetition": _repetition(pool), "ceo": {"rows": ceo_rows, "share": ceo_share, "company_ceo": ceo_clean},
    }


def _narrative(fg, nw, score):
    v = fg["value"]
    sec = []
    sec.append({"title": "Fear & Greed", "tone": "bad" if v >= 75 or v < 25 else "warn" if v >= 60 or v < 40 else "good",
                "text": f"El índice compuesto Fear & Greed está en {v:.0f}/100 ({fg_label(v)}); hace una semana {fg['prev_week']:.0f} y hace un mes {fg['prev_month']:.0f}. "
                        f"El VIX cotiza en {fg['vix']:.1f}. " +
                        ("Zona de codicia extrema: históricamente los entornos de euforia han precedido correcciones, aunque pueden durar semanas. " if v >= 75 else
                         "Apetito por riesgo elevado: el mercado ya descuenta buenas noticias. " if v >= 60 else
                         "Sentimiento equilibrado, sin excesos. " if v >= 40 else
                         "Miedo marcado: suele coincidir con valoraciones más atractivas para inversores pacientes. " if v >= 25 else
                         "Miedo extremo: capitulación probable; históricamente zona de oportunidad contraria, pero con alta volatilidad. ") +
                        "(Índice propio calculado con 6 componentes públicos equivalentes a los de CNN; no es el índice oficial de CNN.)"})
    tm = nw["tone_market"] or 0
    sec.append({"title": "Tono de noticias y titulares", "tone": "warn" if abs(tm) > .15 else "good",
                "text": f"Sobre {nw['n_headlines']} titulares de los últimos 7 días, el tono del mercado es {_tone_label(tm).lower()} ({tm:+.2f}) y el de {nw['subject']} {(nw['tone_subject'] or 0):+.2f}. "
                        + ("Titulares claramente optimistas: el relato dominante empuja a comprar. " if tm > .15 else
                           "Titulares pesimistas dominan el relato. " if tm < -.15 else "Cobertura mixta, sin sesgo extremo. ")
                        + (f"Hoy se repiten: {', '.join(t['term'] for t in nw['trending'][:5])}." if nw['trending'] else "")})
    f = nw["fomo"]
    sec.append({"title": "FOMO y repetición", "tone": "bad" if f["rate"] > .25 else "warn" if f["rate"] > .12 else "good",
                "text": f"{f['rate']*100:.0f}% de los titulares contienen lenguaje de euforia/FOMO frente a {f['fear_rate']*100:.0f}% de lenguaje de miedo. "
                        f"La repetición (titulares que recontan la misma historia) es {nw['repetition']*100:.0f}%. " +
                        ("Narrativa saturada y repetitiva: típico de fases de atención masiva, cuando el minorista entra por miedo a quedarse fuera. " if f["rate"] > .2 and nw["repetition"] > .3 else
                         "Hay presencia de lenguaje eufórico, pero sin saturación. " if f["rate"] > .1 else "Poca señal de FOMO en los titulares. ")})
    c = nw["ceo"]
    top = c["rows"][0] if c["rows"] else None
    sec.append({"title": "Culto al CEO y visibilidad", "tone": "warn" if c["share"] > .12 else "good",
                "text": f"{c['share']*100:.0f}% de los titulares financieros mencionan a un CEO-estrella. " +
                        (f"El más visible en las últimas 24 h es {top['name']} ({'100+' if top['n24h'] >= 100 else top['n24h']} titulares, tono {(top['tone'] or 0):+.2f}). " if top else "") +
                        ("Alta personalización del mercado: cuando el precio depende de la figura y no del negocio, aumenta el riesgo de burbuja y de reversión brusca. " if c["share"] > .12 else
                         "El relato es principalmente corporativo y macro, no de personalidades. ")})
    return sec


def analyze(info: dict) -> dict:
    def run():
        fg = cached("fg", 3600, fear_greed)
        nw = _news(info)
        tone_pts = lin(nw["tone_market"], -0.15, 0.25)
        comps = {
            "Fear & Greed": fg["value"],
            "Tono de noticias": tone_pts,
            "FOMO en titulares": lin(nw["fomo"]["rate"], 0.0, 0.35),
            "Visibilidad de CEOs": lin(nw["ceo"]["share"], 0.0, 0.25),
            "Repetición mediática": lin(nw["repetition"], 0.1, 0.6),
        }
        w = {"Fear & Greed": 0.35, "Tono de noticias": 0.2, "FOMO en titulares": 0.2, "Visibilidad de CEOs": 0.1, "Repetición mediática": 0.15}
        score = sum(comps[k] * w[k] for k in comps if comps[k] is not None) / sum(w[k] for k in comps if comps[k] is not None)
        lab = ("Euforia extrema" if score >= 80 else "Manía elevada" if score >= 65 else "Optimismo moderado" if score >= 50 else "Ánimo cauteloso" if score >= 35 else "Pesimismo / miedo")
        nar = _narrative(fg, nw, score)
        concl = (f"Termómetro de manía {score:.0f}/100 — {lab}. " +
                 ("Señales de sobreexcitación: el relato mediático y el sentimiento están muy alineados al alza; riesgo asimétrico a la baja si falla una buena noticia. " if score >= 65 else
                  "Sentimiento positivo sin llegar a exceso. " if score >= 50 else
                  "Ambiente cauto o temeroso: el sentimiento no está estirado; el riesgo de euforia es bajo. "))
        return {"fear_greed": {**fg, "label": fg_label(fg["value"])}, "news": nw, "components": comps, "score": score,
                "label": lab, "narrative": nar, "conclusion": concl,
                "note": "Redes sociales (X, Reddit, TikTok) no tienen API pública gratuita: la visibilidad, FOMO y repetición se miden en titulares de prensa (Google News), que reflejan y amplifican esas conversaciones."}
    return cached(f"mania3:{info['type']}:{info['symbol']}", 1800, run)
