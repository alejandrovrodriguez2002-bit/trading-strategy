"""Utilidades: caché en disco, limpieza JSON y helpers numéricos."""
import hashlib, json, math, os, threading, time
from pathlib import Path

CACHE_DIR = Path(os.environ.get("MW_CACHE_DIR", Path(__file__).resolve().parent.parent / ".cache"))
CACHE_DIR.mkdir(parents=True, exist_ok=True)
_locks: dict[str, threading.Lock] = {}
_glock = threading.Lock()


def clean(o):
    """Convierte NaN/inf/numpy/pandas a tipos JSON válidos."""
    import numpy as np
    import pandas as pd
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        f = float(o)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(o, (pd.Timestamp,)):
        return o.strftime("%Y-%m-%d")
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def cached(key: str, ttl: int, fn, ok=None):
    """Cachea el resultado JSON de fn() en disco durante ttl segundos."""
    h = hashlib.sha1(key.encode()).hexdigest()[:20]
    path = CACHE_DIR / f"{h}.json"
    with _glock:
        lock = _locks.setdefault(h, threading.Lock())
    with lock:
        if path.exists() and time.time() - path.stat().st_mtime < ttl:
            try:
                return json.loads(path.read_text())
            except Exception:
                pass
        val = clean(fn())
        if ok is None or ok(val):  # no se guardan resultados incompletos (p. ej. Yahoo devolvió error temporal)
            path.write_text(json.dumps(val))
        return val


def lin(x, lo, hi):
    """Escala lineal x -> 0..100 (lo->0, hi->100), recortada. Funciona invertida si lo>hi."""
    if x is None:
        return None
    try:
        if math.isnan(x):
            return None
    except TypeError:
        return None
    v = (x - lo) / (hi - lo) * 100
    return max(0.0, min(100.0, v))


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def pct(x, d=1):
    return "n/d" if x is None else f"{x*100:.{d}f}%"


def num(x, d=2):
    return "n/d" if x is None else f"{x:,.{d}f}"


def money(x):
    if x is None:
        return "n/d"
    a = abs(x)
    for div, s in ((1e12, "B"), (1e9, "MM"), (1e6, "M")):  # B=billón (10^12) en español
        if a >= div:
            return f"${x/div:,.1f}{s}"
    return f"${x:,.0f}"
