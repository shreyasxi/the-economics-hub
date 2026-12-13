"""Export the data behind the Monetaria web edition's Weekly page.

Reads the JSON the weekly and World workflows already publish under assets/
(market matrix, unusual moves, world snapshot), and fetches the daily series
the interactive charts need from Yahoo Finance and FRED through the project's
own fetchers. Writes web/data/weekly.json.

Nothing is estimated or filled in. A series that fails to fetch is left out and
listed under "problems"; the page then leaves that chart out.

    PYTHONPATH=. .venv/bin/python web/export_weekly.py
"""

from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

OUT = ROOT / "web" / "data" / "weekly.json"
TODAY = date.today()
DAILY_YEARS = 3          # daily history behind every range selector of 3Y or less
LONG_VIEW_START = "2006-01-01"   # same start as the Weekly breadth chart

EQUITIES = ["sp500", "dow", "nasdaq", "ftse100", "eurostoxx50", "nifty50", "shanghai", "hangseng", "nikkei225"]
COMMODITIES = ["brent", "wti", "gold", "silver", "copper", "natgas", "uranium"]
# Each currency against the dollar. "usd_base" pairs are quoted as USD/XXX, so
# the page inverts them to show the currency's own move.
CURRENCIES = [
    ("EURUSD=X", "Euro", "EUR", False), ("GBPUSD=X", "Pound", "GBP", False),
    ("JPY=X", "Yen", "JPY", True), ("CNY=X", "Renminbi", "CNY", True),
    ("INR=X", "Rupee", "INR", True), ("BRL=X", "Real", "BRL", True),
    ("MXN=X", "Mexican peso", "MXN", True), ("ZAR=X", "Rand", "ZAR", True),
    ("TRY=X", "Lira", "TRY", True), ("IDR=X", "Rupiah", "IDR", True),
    ("KRW=X", "Won", "KRW", True),
]
CURVE_TENORS = ["1M", "3M", "6M", "1Y", "2Y", "5Y", "7Y", "10Y", "20Y", "30Y"]
# The shock behind each of the widest points in high-yield spreads; the same
# list the Weekly credit chart uses (generate_weekly.py, CREDIT_EVENTS).
CREDIT_EVENTS = {
    "2023-10": "10-year Treasury yield hits 5%",
    "2024-08": "Yen carry-trade unwind",
    "2025-04": "US tariff shock",
    "2026-03": "Iran war and oil spike",
}

problems: list[str] = []
CUTOFF: pd.Timestamp | None = None


def latest_dir(base: Path) -> Path:
    dirs = sorted(p for p in base.iterdir() if p.is_dir() and p.name[:4].isdigit())
    if not dirs:
        raise SystemExit(f"No editions under {base}")
    return dirs[-1]


def sig(v: float, digits: int = 6) -> float | None:
    """Round to significant digits, keeping the JSON small without losing precision a chart can show."""
    if v is None or not math.isfinite(v):
        return None
    if v == 0:
        return 0.0
    return round(float(v), max(0, digits - 1 - int(math.floor(math.log10(abs(v))))))


def payload(s: pd.Series, digits: int = 6) -> dict:
    """Dates as the first date plus day gaps ("d0", "dd"), which keeps the file small; values to `digits` figures."""
    s = s.dropna()
    days = [d.toordinal() for d in s.index.date]
    return {"d0": s.index[0].strftime("%Y-%m-%d"),
            "dd": [0] + [b - a for a, b in zip(days, days[1:])],
            "v": [sig(x, digits) for x in s.values]}


def clean_index(s: pd.Series) -> pd.Series:
    s = s.copy()
    idx = pd.to_datetime(s.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    s.index = idx.normalize()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    if CUTOFF is not None:
        s = s[s.index <= CUTOFF]      # the edition's Friday: no weekend crypto or FX quotes
    return s.astype(float)


def yahoo(yf, ticker: str, start: str | None = None, period: str | None = None) -> pd.Series | None:
    df = yf.fetch(ticker, start=start) if start else yf.fetch(ticker, period=period or "max")
    if df is None or df.empty or "Close" not in df:
        problems.append(f"Yahoo Finance {ticker}: no data")
        return None
    return clean_index(df["Close"])


def fred(fr, series_id: str, years: float) -> pd.Series | None:
    try:
        s = fr.fetch_series(series_id, period_years=years)
    except Exception as e:  # noqa: BLE001
        problems.append(f"FRED {series_id}: {e}")
        return None
    if s is None or len(s) == 0:
        problems.append(f"FRED {series_id}: no data")
        return None
    return clean_index(pd.to_numeric(s, errors="coerce")).dropna()


def main() -> None:
    from config.settings import FRED_API_KEY, INDICATORS, US_YIELD_CURVE_TENORS
    from config.world_settings import CENTRAL_BANKS
    from data.fetchers.fred_fetcher import FredFetcher
    from data.fetchers.yfinance_fetcher import YFinanceFetcher

    if not FRED_API_KEY or FRED_API_KEY == "YOUR_FRED_API_KEY":
        raise SystemExit("FRED_API_KEY is not set.")
    yf, fr = YFinanceFetcher(), FredFetcher(api_key=FRED_API_KEY)
    start = (TODAY - timedelta(days=int(DAILY_YEARS * 365.25) + 10)).isoformat()

    weekly_dir = latest_dir(ROOT / "assets" / "weekly")
    macro_dir = latest_dir(ROOT / "assets" / "macro")
    matrix = json.loads((weekly_dir / "market_matrix.json").read_text())
    signals = json.loads((weekly_dir / "signals.json").read_text())
    world = json.loads((macro_dir / "world_snapshot.json").read_text())
    print(f"Weekly edition {weekly_dir.name}, World {macro_dir.name}")
    global CUTOFF
    CUTOFF = pd.Timestamp(signals["week"]["to"])

    def group(ids: list[str]) -> list[dict]:
        out = []
        for i in ids:
            ind = INDICATORS[i]
            s = yahoo(yf, ind["ticker"], start=start)
            if s is not None and len(s) > 200:
                out.append({"id": i, "name": ind["name"], "ticker": ind["ticker"], **payload(s)})
        return out

    data: dict = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}

    print("Equities")
    data["equities"] = {"source": "Yahoo Finance", "basis": "Price index in local currency", "series": group(EQUITIES)}
    print("Commodities")
    data["commodities"] = {"source": "Yahoo Finance", "basis": "Front-month futures, US dollars; uranium via the Sprott Physical Uranium Trust (SRUUF)",
                           "series": group(COMMODITIES)}

    print("Currencies")
    fx = []
    for ticker, name, code, usd_base in CURRENCIES:
        s = yahoo(yf, ticker, start=start)
        if s is not None and len(s) > 200:
            fx.append({"id": code.lower(), "name": name, "code": code, "ticker": ticker, "usd_base": usd_base, **payload(s)})
    data["fx"] = {"source": "Yahoo Finance", "series": fx}

    print("Key figures")
    dgs10 = fred(fr, "DGS10", 5)
    hy = fred(fr, "BAMLH0A0HYM2", 3)
    ig = fred(fr, "BAMLC0A0CM", 3)
    dxy = yahoo(yf, "DX-Y.NYB", start=start)
    data["extra"] = {"source": "Yahoo Finance", "series": [r for r in [
        {"id": "dxy", "name": "Dollar index", "ticker": "DX-Y.NYB", **payload(dxy)} if dxy is not None else None] if r]}
    # Each figure points at a series stored elsewhere in this file: [group, id].
    data["figures"] = [
        {"label": "S&P 500", "ref": ["equities", "sp500"], "kind": "pct"},
        {"label": "US 10-year", "ref": ["real", "nominal"], "kind": "bp", "unit": "%"},
        {"label": "High-yield spread", "ref": ["credit", "hy"], "kind": "diff", "unit": " bp"},
        {"label": "Brent", "ref": ["commodities", "brent"], "kind": "pct", "prefix": "$"},
        {"label": "Gold", "ref": ["commodities", "gold"], "kind": "pct", "prefix": "$"},
        {"label": "Dollar index", "ref": ["extra", "dxy"], "kind": "pct"},
        {"label": "Nifty 50", "ref": ["equities", "nifty50"], "kind": "pct"},
    ]

    print("Treasury curve")
    curve_cols = {}
    for tenor in CURVE_TENORS:
        s = fred(fr, US_YIELD_CURVE_TENORS[tenor], DAILY_YEARS)
        if s is not None:
            curve_cols[tenor] = s
    if len(curve_cols) == len(CURVE_TENORS):
        df = pd.DataFrame(curve_cols).dropna()
        data["curve"] = {"source": "FRED, US Treasury constant-maturity yields", "tenors": CURVE_TENORS,
                         "t": [d.strftime("%Y-%m-%d") for d in df.index],
                         "y": [[sig(v, 4) for v in row] for row in df.values]}
    else:
        problems.append("Treasury curve: a tenor is missing, curve left out")

    print("Real yields and breakevens")
    real = fred(fr, "DFII10", 5)
    be = fred(fr, "T10YIE", 5)
    if dgs10 is not None and real is not None and be is not None:
        data["real"] = {"source": "FRED DGS10, DFII10, T10YIE",
                        "series": [{"id": "nominal", "name": "10-year Treasury", **payload(dgs10, 4)},
                                   {"id": "real", "name": "10-year TIPS (real)", **payload(real, 4)},
                                   {"id": "breakeven", "name": "10-year breakeven inflation", **payload(be, 4)}]}

    print("Credit spreads")
    if hy is not None and ig is not None:
        hy_bp, ig_bp = (hy * 100).round(0), (ig * 100).round(0)
        events = []
        first, last = hy_bp.index[0], hy_bp.index[-1]
        for month, label in CREDIT_EVENTS.items():
            m0 = pd.Timestamp(month)
            near = hy_bp[m0 - pd.Timedelta(weeks=3): m0 + pd.offsets.MonthEnd(0) + pd.Timedelta(weeks=3)]
            if near.empty or near.idxmax() - first < pd.Timedelta(weeks=2):
                continue
            events.append({"t": near.idxmax().strftime("%Y-%m-%d"), "v": float(near.max()), "label": label})
        data["credit"] = {"source": "FRED, ICE BofA option-adjusted spreads", "stress": {"hy": 400, "ig": 150},
                          "events": events,
                          "series": [{"id": "hy", "name": "High yield", **payload(hy_bp)},
                                     {"id": "ig", "name": "Investment grade", **payload(ig_bp)}]}

    print("Volatility")
    vix = yahoo(yf, "^VIX", start=start)
    vix3m = fred(fr, "VXVCLS", DAILY_YEARS)
    move = yahoo(yf, "^MOVE", start=start)
    if vix is not None and vix3m is not None:
        data["vol"] = {"source": "Yahoo Finance (VIX, MOVE), FRED VXVCLS (VIX 3-month)",
                       "series": [{"id": "vix", "name": "VIX", **payload(vix, 4)},
                                  {"id": "vix3m", "name": "VIX 3-month", **payload(vix3m, 4)}]
                       + ([{"id": "move", "name": "MOVE", **payload(move, 4)}] if move is not None else [])}

    print("Breadth and risk appetite")
    def ratio(a: str, b: str, since: str | None) -> pd.Series | None:
        sa, sb = yahoo(yf, a, period="max"), yahoo(yf, b, period="max")
        if sa is None or sb is None:
            return None
        both = pd.concat({"a": sa, "b": sb}, axis=1).dropna()
        if since:
            both = both[both.index >= since]
        return (both["a"] / both["b"]).resample("W-FRI").last().dropna()
    rsp = ratio("RSP", "SPY", LONG_VIEW_START)
    hb = ratio("SPHB", "SPLV", None)
    usrec = fred(fr, "USREC", 25)
    recessions = []
    if usrec is not None:
        on = None
        for d, v in usrec.items():
            if v >= 1 and on is None:
                on = d
            elif v < 1 and on is not None:
                recessions.append([on.strftime("%Y-%m-%d"), (d - pd.Timedelta(days=1)).strftime("%Y-%m-%d")])
                on = None
        if on is not None:
            recessions.append([on.strftime("%Y-%m-%d"), usrec.index[-1].strftime("%Y-%m-%d")])
    data["recessions"] = recessions
    data["ratios"] = [r for r in [
        {"id": "breadth", "name": "Equal weight ÷ cap weight", "pair": "RSP ÷ SPY", **payload(rsp, 5)} if rsp is not None else None,
        {"id": "beta", "name": "High beta ÷ low volatility", "pair": "SPHB ÷ SPLV", **payload(hb, 5)} if hb is not None else None,
    ] if r]

    print("S&P 500 sectors")
    # The eleven SPDR sector ETFs, as the weekly generator charts them; Yahoo's closes are
    # dividend-adjusted, so these are total returns. SPY is the benchmark mark.
    SECTOR_ETFS = [("XLK", "Technology"), ("XLF", "Financials"), ("XLV", "Health care"),
                   ("XLY", "Consumer discretionary"), ("XLC", "Communication services"), ("XLI", "Industrials"),
                   ("XLP", "Consumer staples"), ("XLE", "Energy"), ("XLU", "Utilities"), ("XLRE", "Real estate"),
                   ("XLB", "Materials")]

    def horizons(px: pd.Series) -> tuple[dict, dict]:
        end = px.index[-1]
        marks = {"w": end - pd.Timedelta(days=7), "m3": end - pd.DateOffset(months=3),
                 "ytd": pd.Timestamp(end.year - 1, 12, 31), "y": end - pd.DateOffset(years=1)}
        out, dates = {}, {}
        for k, when in marks.items():
            prior = px[px.index <= when]
            if prior.empty or (when - prior.index[-1]).days > 7:
                out[k] = None
                continue
            out[k] = sig((px.iloc[-1] / prior.iloc[-1] - 1) * 100, 4)
            dates[k] = prior.index[-1].strftime("%Y-%m-%d")
        return out, dates

    spy = yahoo(yf, "SPY", period="2y")
    sector_rows, missing = [], []
    for ticker, name in SECTOR_ETFS:
        px = yahoo(yf, ticker, period="2y")
        if px is None or len(px) < 260:
            missing.append(name)
            continue
        r, _ = horizons(px)
        sector_rows.append({"ticker": ticker, "name": name, "as_of": px.index[-1].strftime("%Y-%m-%d"), **r})
    if missing:
        problems.append(f"S&P 500 sectors without two years of prices: {', '.join(missing)}")
    if spy is not None and len(sector_rows) >= 9:
        bench, anchors = horizons(spy)
        data["us_sectors"] = {"as_of": spy.index[-1].strftime("%Y-%m-%d"), "from": anchors,
                              "bench": {"name": "S&P 500", **bench}, "rows": sector_rows}

    print("Assets JSON")
    keep = ("id", "label", "group", "currency", "source", "source_url", "instrument_or_index", "ticker_or_series",
            "return_method", "latest_date", "latest_level", "returns", "anchor_dates", "off_high", "high_date",
            "trend_state", "distance_from_sma_pct")
    data["matrix"] = {
        "as_of": matrix["as_of"], "methodology": matrix["methodology"],
        "groups": [{"id": g["id"], "label": g["label"],
                    "rows": [{**{k: r.get(k) for k in keep},
                              "spark": {"t": [p["date"] for p in r["sparkline"]], "v": [sig(p["value"], 5) for p in r["sparkline"]]}}
                             for r in g["rows"]]} for g in matrix["groups"]],
    }
    data["signals"] = {k: signals[k] for k in ("week", "window_weeks", "history_years", "notable", "rows")}

    meta = {b["id"]: b for b in CENTRAL_BANKS}
    banks = []
    for b in world["central_banks"]:
        m = meta.get(b["id"], {})
        if b.get("status") != "ok":
            continue
        nxt = next((d for d in (m.get("meetings") or []) if d >= TODAY.isoformat()), None)
        banks.append({"id": b["id"], "short": m.get("short", b["id"].upper()), "name": m.get("name", ""),
                      "rate_label": m.get("rate_label", ""), "display": b["display"], "rate": b["rate"],
                      "as_of": b["as_of"], "last_move": b.get("last_move"),
                      "next": None if b["id"] == "pboc" else nxt})
    try:
        import rbi_sentinel.db.manager as rbi
        brief = rbi.get_latest_cycle_brief()
        if brief and brief.get("repo_rate_pct") is not None:
            lm = brief.get("last_rate_move")
            move_ = None
            if lm and lm.get("rate_change_bps"):
                bps = abs(int(lm["rate_change_bps"]))
                move_ = {"date": lm["policy_cycle"], "bps": bps if lm.get("rate_action") == "hike" else -bps}
            nm = (brief.get("facts") or {}).get("next_meeting")
            m = meta.get("rbi", {})
            banks.append({"id": "rbi", "short": "RBI", "name": m.get("name", "Reserve Bank of India"),
                          "rate_label": m.get("rate_label", "Repo rate"), "display": f"{brief['repo_rate_pct']:.2f}",
                          "rate": brief["repo_rate_pct"], "as_of": brief["policy_cycle"], "last_move": move_,
                          "next": nm["end"].isoformat() if nm and nm["end"] >= TODAY else None})
    except Exception as e:  # noqa: BLE001
        problems.append(f"RBI Sentinel database: {e}")
    # Each bank's policy-rate path, weekly from 2015: the World pipeline's own series
    # (official daily data with each bank's latest announcement applied), so the
    # paths end where the table does. A rate holds until the bank changes it, so
    # a week without a new observation carries the last one, at most 45 days on.
    print("Policy-rate paths")
    try:
        from fredapi import Fred
        from data import paths
        from data.processors import world_snapshot as ws
        fred_api = Fred(api_key=FRED_API_KEY)
        collector = ws._Collector()
        rates_ = ws._policy_rates(lambda sid, st: fred_api.get_series(sid, observation_start=st).dropna().astype(float),
                                  paths.RBI_SENTINEL_DB, TODAY, collector)
        hist = {**rates_["series"], "IN": collector.run("RBI repo history", ws.read_rbi_repo_history, paths.RBI_SENTINEL_DB)}
        area = {"fed": "US", "ecb": "EA", "boe": "UK", "boj": "JP", "pboc": "CN", "rbi": "IN"}
        for b in banks:
            hs = hist.get(area.get(b["id"], ""))
            if hs is None or len(hs) == 0:
                problems.append(f"Policy-rate path for {b['short']}: no history")
                continue
            hs = clean_index(pd.Series(hs)).dropna()
            hs = hs[hs.index >= "2015-01-01"]
            weeks = pd.date_range(hs.index[0] - pd.Timedelta(days=6), CUTOFF, freq="W-FRI")
            wk = hs.resample("W-FRI").last().reindex(weeks).ffill(limit=None)
            wk = wk[wk.index <= hs.index[-1] + pd.Timedelta(days=45)].dropna()
            b["path"] = payload(wk, 4)
        data["pboc_cutover"] = ws.PBOC_POLICY_RATE_CUTOVER.isoformat()
    except Exception as e:  # noqa: BLE001
        problems.append(f"Policy-rate paths: {e}")
    data["central_banks"] = banks
    data["rate_cycle"] = world["rate_cycle"]
    data["calendar"] = world.get("calendar", [])

    data["edition"] = {"weekly": weekly_dir.name, "world": macro_dir.name,
                       "week_from": signals["week"]["from"], "week_to": signals["week"]["to"]}
    data["problems"] = problems
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB)")
    for p in problems:
        print(f"  Problem: {p}")


if __name__ == "__main__":
    main()
