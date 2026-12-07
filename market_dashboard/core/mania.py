"""Matriz 2 · Manía: Fear & Greed, tono de noticias, tendencia del día, visibilidad mediática, noticias destacadas/alarmantes, FOMO y repetición."""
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

MAJOR = ["reuters", "bloomberg", "wall street journal", "wsj", "financial times", "cnbc", "new york times", "washington post",
         "barron", "marketwatch", "yahoo finance", "forbes", "fortune", "business insider", "economist", "associated press",
         "ap news", "bbc", "cnn", "axios", "investor's business daily", "guardian", "usa today", "fox business", "nbc news",
         "politico", "los angeles times", "the information"]
HEDGE = ["reportedly", "rumor", "rumour", "sources say", "sources", "said to", "in talks", "according to people", "people familiar",
         " may ", " could ", " might ", "speculat", "unconfirmed", "considering", "eyeing", "report:"]
ALARM = ["crash", "plunge", "collapse", "panic", "selloff", "sell-off", "recession", "warns", "warning", "fears", "probe",
         "investigation", "lawsuit", "fraud", "bankruptcy", "default", "halted", "halts", "layoffs", "slump", "tumble", "rout",
         "crisis", "downgrade", "tariff", "ban ", "recall", "breach", "hack", "shutdown", "subpoena", "threat", "bubble burst"]


_REGION = re.compile(r"\s+(australia|singapore|uk|india|canada|malaysia|philippines|asia|hong kong|new zealand|ireland|south africa)$", re.I)
JUNK = ["stock quote", "stock price |", "stock price &", "stock price,", "latest news |", "stock price, news, quote", "stock market news for", "live updates", "live:", "quote and history", "price today"]
MAJOR_SITES = "(site:reuters.com OR site:bloomberg.com OR site:wsj.com OR site:cnbc.com OR site:ft.com OR site:nytimes.com OR site:marketwatch.com OR site:barrons.com OR site:washingtonpost.com OR site:apnews.com)"


FIN = ["stock", "market", "share", "nasdaq", "s&p", "dow", "fed ", "federal reserve", "economy", "economic", "bitcoin", "crypto",
       "invest", "bank", "rate", "oil", "tariff", "earnings", "wall street", "bond", "treasury", "inflation", "chip", "ai ", "trading",
       "etf", "ipo", "merger", "acquisition", "recession", "dollar", "gold", "sec ", "doj", "revenue", "profit", "ceo", "analyst"]


def relevant(title, extra=""):
    t = " " + title.lower() + " "
    return any(f in t for f in FIN) or (bool(extra) and extra in t)


def norm_src(src):
    return re.sub(r"\.com$", "", _REGION.sub("", (src or "").strip()), flags=re.I)


def is_major(src):
    s = (src or "").lower()
    return any(m in s for m in MAJOR)


_vader = SentimentIntensityAnalyzer()
_vader.lexicon.update({"rally": 2.0, "rallies": 2.0, "surge": 2.0, "surges": 2.0, "soar": 2.2, "soars": 2.2, "record": 1.5,
                       "beats": 1.6, "beat": 1.2, "upgrade": 1.8, "bullish": 2.2, "boom": 1.8, "plunge": -2.5, "plunges": -2.5,
                       "crash": -3.0, "selloff": -2.3, "sell-off": -2.3, "tumble": -2.0, "slump": -2.0, "bearish": -2.2,
                       "downgrade": -1.8, "recession": -2.2, "bubble": -1.2, "miss": -1.5, "misses": -1.5, "layoffs": -1.8,
                       "rout": -2.4, "wiping": -2.4, "wipes": -2.4, "wipe": -2.2, "decline": -1.8, "declines": -1.8, "extend": -0.3, "slips": -1.6, "slip": -1.6, "falls": -1.7, "fall": -1.7, "drop": -1.6, "drops": -1.6, "sinks": -2.0, "worried": -1.8, "worry": -1.6, "oversold": -1.2, "selloff": -2.3, "slides": -1.7, "slide": -1.7, "cry": -0.8, "end": -0.2, "collapse": -2.6, "gains": 1.6, "climbs": 1.7, "jumps": 1.8, "fears": -1.6, "fear": -1.6, "tariff": -0.8, "tariffs": -0.8, "probe": -1.0, "lawsuit": -1.4})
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
    for rank, it in enumerate(ET.fromstring(r.content).iter("item")):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
        except Exception:
            continue
        link = (it.findtext("link") or "").strip()
        out.append({"title": title, "source": src, "dt": dt, "link": link if link.startswith("https://") else "", "rank": rank,
                    "tone": _vader.polarity_scores(title)["compound"]})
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


def _same(a, b, thr=0.45):
    return bool(a and b and len(a & b) / len(a | b) >= thr)


def _distinct(items):
    """Quita duplicados (la misma historia replicada por varios medios): devuelve la primera de cada grupo."""
    seen, out = [], []
    for it in items:
        t = set(_tokens(it["title"]))
        if any(_same(t, u) for u in seen):
            continue
        seen.append(t); out.append(it)
    return out


def _outlets(item, universe, toks):
    """Cuántos medios distintos publican esta misma historia dentro de `universe`."""
    t = set(_tokens(item["title"]))
    return len({norm_src(u["source"]).lower() for u, tk in zip(universe, toks) if u["source"] and _same(t, tk)} | {norm_src(item["source"]).lower()})


def _fmt(it, n, kind=None):
    return {"title": it["title"], "source": norm_src(it["source"]), "major": is_major(it["source"]), "link": it["link"], "tone": it["tone"],
            "when": it["dt"].strftime("%d %b %H:%M UTC"), "n_outlets": n, "kind": kind}


def _top_stories(cands, universe, toks, now, k=6, extra=""):
    scored = []
    for it in cands:
        age_h = max((now - it["dt"]).total_seconds() / 3600, 0)
        if age_h > 72 or any(j in it["title"].lower() for j in JUNK) or not relevant(it["title"], extra):
            continue
        n = _outlets(it, universe, toks)
        sc = n * 2 + (3 if is_major(it["source"]) else 0) + max(0, 2 - it["rank"] / 15) + max(0, 2 - age_h / 24)
        scored.append((sc, n, it))
    scored.sort(key=lambda x: -x[0])
    picked = _distinct([x[2] for x in scored])
    nmap = {id(x[2]): x[1] for x in scored}
    majors = [p for p in picked if is_major(p["source"])]
    pool_ = majors + [p for p in picked if not is_major(p["source"])] if len(majors) < k else majors
    chosen, per = [], {}
    for p in pool_:  # máximo 2 por medio para diversificar periódicos
        sn = norm_src(p["source"]).lower()
        if per.get(sn, 0) >= 2:
            continue
        per[sn] = per.get(sn, 0) + 1; chosen.append(p)
        if len(chosen) >= k:
            break
    chosen.sort(key=lambda p: -nmap[id(p)])
    return [_fmt(p, nmap[id(p)]) for p in chosen]


def _alarming(cands, universe, toks, now, k=6, extra=""):
    scored = []
    for it in cands:
        age_h = max((now - it["dt"]).total_seconds() / 3600, 0)
        if age_h > 96 or any(j in it["title"].lower() for j in JUNK) or not relevant(it["title"], extra):
            continue
        tl = " " + it["title"].lower() + " "
        hits = sum(1 for a in ALARM if a in tl)
        if hits == 0 and it["tone"] > -0.35:
            continue
        n = _outlets(it, universe, toks)
        hedge = any(h in tl for h in HEDGE)
        kind = ("confirmado" if n >= 3 and is_major(it["source"]) else
                "rumor" if (hedge and n < 3) or (n == 1 and not is_major(it["source"])) else "reportado")
        sc = hits * 1.0 + max(0, -it["tone"]) * 3 + n * 0.6 + (1.5 if is_major(it["source"]) else 0) + max(0, 1.5 - age_h / 48)
        scored.append((sc, n, kind, it))
    scored.sort(key=lambda x: -x[0])
    seen, out = [], []
    for sc, n, kind, it in scored:
        t = set(_tokens(it["title"]))
        if any(_same(t, u) for u in seen):
            continue
        seen.append(t); out.append(_fmt(it, n, kind))
        if len(out) >= k:
            break
    return out


def _news(info: dict):
    subject = info["name"] if info["type"] == "index" else info["name"].split(",")[0]
    sq = {"sp500": "S&P 500", "nasdaq": "Nasdaq", "dow": "Dow Jones"}.get(info.get("key"), None)
    subj_query = f'{sq} stocks' if sq else f'"{subject}" stock'
    subj_tok = subject.lower().split()[0] if subject else ""
    ceo = info.get("ceo")
    ceo_clean = re.sub(r"^(Mr|Ms|Mrs|Dr)\.?\s+", "", ceo or "").replace("  ", " ") if ceo else None
    jobs = {"market": ("stock market Wall Street", "7d"), "subject": (subj_query, "7d")}
    jobs["top_market"] = ("stock market Wall Street news", "1d")
    jobs["top_subj"] = (subj_query, "2d")
    jobs["major_market"] = (f"stock market {MAJOR_SITES}", "2d")
    jobs["major_subj"] = (f"{subj_query} {MAJOR_SITES}", "3d")
    jobs["major_alarm"] = (f"(crash OR plunge OR warns OR probe OR selloff OR fears OR rumor) {MAJOR_SITES}", "3d")
    jobs["alarm_market"] = ("stock market (crash OR plunge OR warns OR fears OR selloff OR probe OR rumor OR crisis)", "3d")
    jobs["alarm_subj"] = (f"{subj_query} (probe OR lawsuit OR plunge OR warns OR rumor OR investigation OR downgrade OR crash)", "3d")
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
    # visibilidad mediática: historias distintas por figura, separando medios principales de otros
    vis_rows = []
    for c in [k[4:] for k in res if k.startswith("ceo:")]:
        its = res["ceo:" + c]
        dist_all, dist_maj = _distinct(its), _distinct([x for x in its if is_major(x["source"])])
        base = dist_maj or dist_all
        vis_rows.append({"name": c, "n_major": len(dist_maj), "n_other": max(len(dist_all) - len(dist_maj), 0), "n24h": len(dist_all),
                         "tone": mean([x["tone"] for x in base]) if base else None, "top": base[0]["title"] if base else None,
                         "is_company_ceo": bool(ceo_clean) and c.split()[-1].lower() == ceo_clean.split()[-1].lower()})
    vis_rows.sort(key=lambda r: -(r["n_major"] * 2 + r["n_other"]))
    maj_pool = [h for h in market + subj if is_major(h["source"])]
    vis_share = (sum(1 for h in maj_pool if any(c.lower() in h["title"].lower() for c in CEOS)) / len(maj_pool)) if maj_pool else 0.0
    top_heads = sorted(last24, key=lambda x: -abs(x["tone"]))[:6]
    universe = market + subj + res["top_market"] + res["top_subj"] + res["alarm_market"] + res["alarm_subj"] + res["major_market"] + res["major_subj"] + res["major_alarm"]
    toks = [set(_tokens(u["title"])) for u in universe]
    top_stories = _top_stories(res["major_market"] + res["major_subj"] + res["top_market"] + res["top_subj"] + market[:30], universe, toks, now, extra=subj_tok)
    alarming = _alarming(res["major_alarm"] + res["alarm_market"] + res["alarm_subj"] + pool, universe, toks, now, extra=subj_tok)
    return {
        "subject": subject, "n_headlines": len(pool), "tone_series": tone_series,
        "tone_market": mean([x["tone"] for x in market]), "tone_subject": mean([x["tone"] for x in subj]),
        "tone_market_24h": mean([x["tone"] for x in market if now - x["dt"] <= timedelta(hours=30)]),
        "tone_label": _tone_label(mean([x["tone"] for x in pool]) or 0),
        "trending": trend_out,
        "headlines": [{"title": h["title"], "source": h["source"], "tone": h["tone"], "link": h["link"], "major": is_major(h["source"]),
                       "when": h["dt"].strftime("%d %b %H:%M UTC")} for h in top_heads],
        "top_stories": top_stories, "alarming": alarming,
        "fomo": {"rate": fomo_rate, "terms": fomo.most_common(6), "fear_rate": fear_rate, "fear_terms": fear.most_common(5)},
        "repetition": _repetition(pool), "visibility": {"rows": vis_rows, "share": vis_share, "company_ceo": ceo_clean, "n_major_pool": len(maj_pool)},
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
    c = nw["visibility"]
    top = c["rows"][0] if c["rows"] else None
    sec.append({"title": "Visibilidad mediática de figuras clave", "tone": "warn" if c["share"] > .12 else "good",
                "text": f"{c['share']*100:.0f}% de los titulares de medios principales ({c['n_major_pool']} analizados) mencionan a figuras-estrella del mercado. " +
                        (f"La más visible en las últimas 24 h es {top['name']}: {top['n_major']} historias distintas en medios principales y {top['n_other']} en otros (tono {(top['tone'] or 0):+.2f}). " if top else "") +
                        "Se cuentan historias distintas (no réplicas) y se prioriza la prensa principal para evitar inflar la señal. " +
                        ("Atención muy concentrada en personas: cuando el precio depende de una figura y no del negocio, sube el riesgo de reversión brusca. " if c["share"] > .12 else
                         "El relato es principalmente corporativo y macro, no de personalidades. ")})
    ts, al = nw["top_stories"], nw["alarming"]
    if ts or al:
        rum = sum(1 for x in al if x["kind"] == "rumor")
        t = ""
        if ts:
            t += f"Noticia más relevante: «{ts[0]['title']}» ({ts[0]['source']}, {ts[0]['n_outlets']} medios). "
        if al:
            conf, single = sum(1 for x in al if x['kind'] == 'confirmado'), sum(1 for x in al if x['n_outlets'] == 1)
            t += (f"De las {len(al)} noticias más alarmantes: {conf} confirmadas por 3+ medios (alguno principal), {rum} rumores (lenguaje condicional o medio no principal) "
                  f"y {single} publicadas por un solo medio. ")
            t += ("Ninguna está ampliamente confirmada todavía: se trata de titulares alarmistas, no de hechos consolidados. " if conf == 0 else "")
            t += "Los rumores mueven el sentimiento antes que los hechos: conviene esperar confirmación antes de actuar."
        sec.append({"title": "Noticias destacadas y alarmantes", "tone": "warn" if len(al) >= 3 else "good", "text": t})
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
            "Visibilidad mediática": lin(nw["visibility"]["share"], 0.0, 0.25),
            "Repetición mediática": lin(nw["repetition"], 0.1, 0.6),
        }
        w = {"Fear & Greed": 0.35, "Tono de noticias": 0.2, "FOMO en titulares": 0.2, "Visibilidad mediática": 0.1, "Repetición mediática": 0.15}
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
    return cached(f"mania9:{info['type']}:{info['symbol']}", 1800, run)
