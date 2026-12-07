"""Resuelve texto libre (AAPL, 'tesla', 'S&P 500') a un índice o una empresa."""
import warnings
import yfinance as yf
from .universe import INDICES, match_index, looks_like_ticker, NASDAQ_SET
from .util import cached

warnings.filterwarnings("ignore")


def _valid(sym: str) -> bool:
    try:
        h = yf.Ticker(sym).history(period="5d")
        return h is not None and len(h) > 0
    except Exception:
        return False


def _company(sym: str) -> dict:
    t = yf.Ticker(sym)
    info = {}
    try:
        info = t.info or {}
    except Exception:
        pass
    return {
        "type": "company", "symbol": sym, "name": info.get("longName") or info.get("shortName") or sym,
        "sector": info.get("sector"), "industry": info.get("industry"),
        "future": "NQ=F" if sym in NASDAQ_SET else "ES=F",
        "cot": "209742" if sym in NASDAQ_SET else "13874A",
        "cot_name": "E-mini Nasdaq-100 (CME)" if sym in NASDAQ_SET else "E-mini S&P 500 (CME)",
        "benchmark": "Nasdaq-100" if sym in NASDAQ_SET else "S&P 500",
        "ceo": next((o.get("name") for o in (info.get("companyOfficers") or [])
                     if "chief executive" in (o.get("title") or "").lower() or "ceo" in (o.get("title") or "").lower()), None),
        "currency": info.get("currency", "USD"),
    }


def _resolve(q: str) -> dict:
    key = match_index(q)
    if key:
        i = INDICES[key]
        return {"type": "index", "key": key, "symbol": i["yahoo"], "name": i["name"], "future": i["future"],
                "cot": i["cot"], "cot_name": i["cot_name"], "weighting": i["weighting"]}
    cand = []
    is_word = any(c.islower() for c in q) and len(q) >= 4  # "apple" -> buscar por nombre primero
    if looks_like_ticker(q) and len(q) <= 6 and not is_word:
        cand.append(q.upper())
    try:
        for r in (yf.Search(q, max_results=6).quotes or []):
            if r.get("quoteType") in ("EQUITY", "ETF") and r.get("symbol") not in cand:
                cand.append(r["symbol"])
    except Exception:
        pass
    for sym in cand[:4]:
        if _valid(sym):
            return _company(sym)
    raise ValueError(f"No encontré ningún índice o empresa para «{q}». Prueba con un ticker (AAPL) o S&P 500 / Nasdaq / Dow.")


def resolve(q: str) -> dict:
    q = (q or "").strip()
    if not q:
        raise ValueError("Escribe un índice o una empresa.")
    return cached("resolve:" + q.lower(), 6 * 3600, lambda: _resolve(q))
