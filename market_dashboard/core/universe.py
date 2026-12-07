"""Índices, alias y constituyentes principales (ordenados aprox. por peso)."""
import re

INDICES = {
    "sp500": {"name": "S&P 500", "yahoo": "^GSPC", "future": "ES=F", "cot": "13874A",
              "cot_name": "E-mini S&P 500 (CME)", "weighting": "cap"},
    "nasdaq": {"name": "Nasdaq-100", "yahoo": "^NDX", "future": "NQ=F", "cot": "209742",
               "cot_name": "E-mini Nasdaq-100 (CME)", "weighting": "cap"},
    "dow": {"name": "Dow Jones Industrial Average", "yahoo": "^DJI", "future": "YM=F", "cot": "124603",
            "cot_name": "E-mini Dow $5 (CBOT)", "weighting": "price"},
}
ALIASES = {
    "sp500": ["spx", "s&p 500", "s&p500", "sp500", "sp 500", "gspc", "^gspc", "spy", "s&p", "es", "es=f", "standard and poor"],
    "nasdaq": ["ndx", "nasdaq", "nasdaq 100", "nasdaq-100", "nasdaq100", "qqq", "nq", "nq=f", "^ndx", "nasdaq composite"],
    "dow": ["dji", "dow", "dow jones", "djia", "^dji", "ym", "ym=f", "dia"],
}

SP500_TOP = """AAPL MSFT NVDA AMZN GOOGL GOOG META AVGO TSLA BRK-B JPM LLY V XOM UNH MA COST NFLX WMT PG JNJ HD ABBV BAC ORCL
CRM KO CVX MRK AMD CSCO WFC ACN PEP MCD IBM LIN ABT TMO NOW GE ADBE DIS PM TXN QCOM CAT INTU ISRG VZ AMGN T BKNG GS SPGI
MS RTX NEE PGR UBER BSX AXP LOW HON UNP DHR AMAT BLK C TJX PFE SYK ETN COP CMCSA SCHW PANW BA ADP DE LMT MU VRTX GILD ANET
MDT KLAC ADI MMC PLD CB LRCX SBUX TMUS BX INTC UPS NKE SO ICE MO CME DUK SHW""".split()
NASDAQ_TOP = """AAPL MSFT NVDA AMZN GOOGL GOOG META AVGO TSLA COST NFLX TMUS CSCO PEP LIN AMD ADBE QCOM TXN INTU AMGN ISRG BKNG HON
AMAT CMCSA PANW ADP VRTX GILD MU ANET ADI KLAC LRCX SBUX INTC MELI CRWD PDD APP CDNS SNPS MAR ORLY CSX MDLZ ASML ABNB FTNT
REGN CTAS WDAY ADSK PYPL MNST CHTR NXPI ROP PCAR""".split()
DOW_30 = """AAPL AMGN AXP BA CAT CRM CSCO CVX DIS GS HD HON IBM JNJ JPM KO MCD MMM MRK MSFT NKE NVDA PG SHW TRV UNH V VZ WMT AMZN""".split()
MEMBERS = {"sp500": SP500_TOP, "nasdaq": NASDAQ_TOP, "dow": DOW_30}

# Para el mapeo de empresa -> futuro de referencia
NASDAQ_SET = set(NASDAQ_TOP)


def match_index(q: str):
    s = q.strip().lower()
    for key, al in ALIASES.items():
        if s in al:
            return key
    return None


def looks_like_ticker(q: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z^][A-Za-z0-9.\-=]{0,9}", q.strip()))
