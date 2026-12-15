"""Export the data behind the Monetaria web edition's Weekly page.

Reads the JSON the weekly and World workflows already publish under assets/
(market matrix, unusual moves, world snapshot), and fetches the daily series
the interactive charts need from Yahoo Finance and FRED through the project's
own fetchers. Writes web/data/weekly.json.

The page is rebuilt every weekday evening, so the daily series run to the latest
completed session (AS_OF), not to the weekly edition's Friday. The scoreboard is
rebuilt to the same date, and the unusual-moves board gains a daily view. The
lead and the edition's own text stay with the week to Friday.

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
WEEKLY_YEARS = 10        # weekly closes behind the scoreboard's 5-year chart and the correlations
# The Weekly defensives-versus-cyclicals chart (generate_weekly.py, 15b): equal-weighted
# baskets of SPDR sector ETFs, rebalanced daily.
DEFENSIVE = {"XLP": "Staples", "XLU": "Utilities", "XLV": "Health care"}
CYCLICAL = {"XLY": "Discretionary", "XLK": "Technology", "XLI": "Industrials"}
# The Federal Reserve Board's excess bond premium (Favara, Gilchrist, Lewis and
# Zakrajšek, 2016), updated monthly with the staff's recession probability.
EBP_URL = "https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv"
# Agricultural futures, Yahoo's continuous front-month contracts, with each quote's unit.
AGRI = [("ZW=F", "wheat", "Wheat", "US cents a bushel"), ("ZC=F", "corn", "Corn", "US cents a bushel"),
        ("ZS=F", "soybeans", "Soybeans", "US cents a bushel"), ("KC=F", "coffee", "Coffee", "US cents a pound"),
        ("SB=F", "sugar", "Sugar", "US cents a pound"), ("CC=F", "cocoa", "Cocoa", "US dollars a tonne"),
        ("CT=F", "cotton", "Cotton", "US cents a pound"), ("LE=F", "cattle", "Live cattle", "US cents a pound"),
        ("HE=F", "hogs", "Lean hogs", "US cents a pound")]
# The Weekly commodity-breadth basket (generate_weekly.py, 23c): all 13 have history from 2008.
BREADTH = {"BZ=F": "Brent", "CL=F": "WTI", "NG=F": "Natural gas", "GC=F": "Gold", "SI=F": "Silver",
           "PL=F": "Platinum", "HG=F": "Copper", "ZW=F": "Wheat", "ZC=F": "Corn", "ZS=F": "Soybeans",
           "KC=F": "Coffee", "SB=F": "Sugar", "CC=F": "Cocoa"}
MONTH_CODES = "FGHJKMNQUVXZ"      # CME delivery-month letters, January to December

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


def last_session(now: datetime | None = None) -> date:
    """The latest weekday whose US session has closed: today after 21:15 UTC (16:15 in New York
    in winter, an hour after the close in summer), otherwise the weekday before. WEB_AS_OF
    (YYYY-MM-DD) overrides it, for a rebuild of a given day."""
    import os
    if os.environ.get("WEB_AS_OF"):
        return date.fromisoformat(os.environ["WEB_AS_OF"])
    now = now or datetime.now(timezone.utc)
    d = now.date() if now.hour * 60 + now.minute >= 21 * 60 + 15 else now.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def day_signals(series: pd.Series, spec: dict, as_of: pd.Timestamp, window: int = 756, min_obs: int = 250,
                stale_days: int = 4) -> tuple[dict | None, str | None]:
    """The weekly board's arithmetic (data/processors/signals.py) applied to single sessions:
    the latest session's move against the root mean square of the `window` session moves
    before it (three years, as the weekly board uses 156 weeks). Moves run from one
    observation to the next, so a holiday is never a move."""
    s = series.dropna()
    if getattr(s.index, "tz", None) is not None:
        s = s.copy()
        s.index = s.index.tz_localize(None)
    s = s.sort_index()
    s = s[s.index.normalize() <= as_of]
    if len(s) < 3:
        return None, "no data"
    last = s.index[-1]
    if (as_of - last.normalize()).days > stale_days:
        return None, f"no price since {last.day} {last:%b}"
    moves = (s.diff() * 100) if spec["measure"] == "bp" else (s.pct_change(fill_method=None) * 100)
    move = float(moves.iloc[-1])
    if not math.isfinite(move):
        return None, "no move on the day"
    history = moves.iloc[:-1].dropna()
    win = history.iloc[-window:]
    if len(win) < min_obs:
        return None, f"only {len(win)} sessions of history"
    typical = math.sqrt(float((win ** 2).mean()))
    if typical == 0:
        return None, "no movement in the past three years"
    as_large = history[history >= move] if move > 0 else history[history <= move] if move < 0 else history.iloc[:0]
    return {"id": spec["id"], "name": spec["name"], "group": spec["group"], "measure": spec["measure"], "fmt": spec["fmt"],
            "level": round(float(s.iloc[-1]), 6), "move": round(move, 4), "typical": round(typical, 4),
            "multiple": round(move / typical, 3),
            "since": as_large.index[-1].date().isoformat() if len(as_large) else None,
            "history_from": history.index[0].date().isoformat(), "last_price": last.date().isoformat()}, None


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


class Recording:
    """Hands every call to the fetcher it wraps, and keeps each return series it gives
    the scoreboard, so the page can chart those same series beyond their 52 weeks."""

    KEPT = ("get_total_return_series", "get_price_return_series", "get_nifty50_tri")

    def __init__(self, inner):
        self._inner, self.series = inner, {}

    def __getattr__(self, name):
        attr = getattr(self._inner, name)
        if name not in self.KEPT:
            return attr

        def call(*args, **kwargs):
            out = attr(*args, **kwargs)
            self.series["NIFTY 50 TRI" if name == "get_nifty50_tri" else args[0]] = out
            return out
        return call


def weekly_closes(s: pd.Series, years: int) -> pd.Series | None:
    """The last observation of each Saturday-to-Friday week, as the scoreboard's sparkline
    takes it, over `years` to the cutoff, plus the close on or before each window start
    the page offers (6 months, the year end, 1, 3 and 5 years back), so a window's return
    is the scoreboard's own. Observed closes only: no week is filled in."""
    s = clean_index(pd.to_numeric(s, errors="coerce")).dropna()
    s = s[s > 0]
    if s.empty:
        return None
    latest = s.index[-1]
    s = s[s.index >= latest - pd.DateOffset(years=years)]
    weeks = s.groupby(s.index.to_period("W-FRI")).tail(1)
    starts = [latest - pd.DateOffset(months=6), pd.Timestamp(latest.year - 1, 12, 31),
              *(latest - pd.DateOffset(years=y) for y in (1, 3, 5))]
    extra = [s[s.index <= t].tail(1) for t in starts]
    return pd.concat([weeks, *extra]).pipe(lambda x: x[~x.index.duplicated()]).sort_index()


def week_last(s: pd.Series, keep: list | None = None) -> pd.Series:
    """The last observation of each Saturday-to-Friday week, on the day it was observed (so the
    latest point is the latest close, not a Friday still to come), plus any days in `keep`, which
    the page marks with a dot that should sit on the line."""
    s = s.dropna()
    out = s.groupby(s.index.to_period("W-FRI")).tail(1)
    if keep:
        out = pd.concat([out, s[s.index.isin(keep)]])
    return out[~out.index.duplicated()].sort_index()


def thin(s: pd.Series, daily_years: int = DAILY_YEARS) -> pd.Series:
    """Every close over the last `daily_years`, and one a week before that: a long history
    for the wide ranges at a fraction of the size, still daily where a short range can see it."""
    s = s.dropna()
    cut = s.index[-1] - pd.DateOffset(years=daily_years)
    return pd.concat([week_last(s[s.index < cut]), s[s.index >= cut]])


def spans(flag: pd.Series, min_days: int, join_days: int) -> list[list[str]]:
    """[start, end] of each run of True in a dated series, joining runs fewer than `join_days`
    apart and dropping any shorter than `min_days`."""
    out: list[list[pd.Timestamp]] = []
    for d in flag.index[flag.fillna(False).astype(bool)]:
        if out and (d - out[-1][1]).days < join_days:
            out[-1][1] = d
        else:
            out.append([d, d])
    return [[a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")] for a, b in out if (b - a).days >= min_days]


def quiet(fn, *args, **kwargs):
    """Call a fetcher whose miss is expected (a delisted futures contract), without its warning."""
    import contextlib
    import io
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return fn(*args, **kwargs)
    except Exception:  # noqa: BLE001
        return None


def futures_ladder(yf, root: str, exchange: str, months: int = 20) -> list[dict]:
    """Every monthly contract Yahoo still quotes, from this month forward: its delivery month,
    latest settlement, and the settlements a month and three months before the latest date.
    A contract whose quotes stop before the others' (it has expired) is left out."""
    got = []
    for i in range(months):
        mm = TODAY.month + i
        yy, mm = TODAY.year + (mm - 1) // 12, (mm - 1) % 12 + 1
        ticker = f"{root}{MONTH_CODES[mm - 1]}{str(yy)[-2:]}.{exchange}"
        df = quiet(yf.fetch, ticker, period="1y")
        if df is None or df.empty or "Close" not in df:
            continue
        s = clean_index(df["Close"]).dropna()
        s = s[s > 0]
        if len(s) >= 20:
            got.append((date(yy, mm, 1), ticker, s))
    if not got:
        return []
    latest = max(s.index[-1] for _, _, s in got)
    out = []
    for month, ticker, s in got:
        if (latest - s.index[-1]).days > 5:
            continue                     # expired, or no longer quoted
        row = {"m": month.strftime("%Y-%m"), "ticker": ticker, "t": s.index[-1].strftime("%Y-%m-%d"), "now": sig(s.iloc[-1], 6)}
        for key, days in (("m1", 30), ("m3", 91)):
            target = latest - pd.Timedelta(days=days)
            before = s[s.index <= target]
            # Only a settlement within a week of the date: no contract is carried back before it traded.
            row[key] = sig(before.iloc[-1], 6) if len(before) and (target - before.index[-1]).days <= 7 else None
        out.append(row)
    return out


def commodity_extras(data: dict, yf, fr, start: str) -> None:
    """Agricultural futures, the WTI and Brent futures curves, commodity breadth since 2008,
    and the copper/gold ratio against the 10-year Treasury yield."""
    print("Agricultural futures")
    rows = []
    agri_start = (TODAY - timedelta(days=400)).isoformat()      # the bars' longest horizon is a year
    for ticker, id_, name, unit in AGRI:
        s = yahoo(yf, ticker, start=agri_start)
        if s is not None and len(s) > 200:
            rows.append({"id": id_, "name": name, "ticker": ticker, "unit": unit, **payload(s)})
    if len(rows) >= 6:
        data["agri"] = {"source": "Yahoo Finance (CBOT, CME and ICE front-month futures)", "series": rows}
    else:
        problems.append(f"Agricultural futures: only {len(rows)} of {len(AGRI)} fetched, chart left out")

    print("Oil futures curves")
    curves = {}
    for key, root, name in (("wti", "CL", "WTI"), ("brent", "BZ", "Brent")):
        ladder = futures_ladder(yf, root, "NYM")
        if len(ladder) >= 8:
            curves[key] = {"name": name, "contracts": ladder}
        else:
            problems.append(f"{name} futures curve: only {len(ladder)} live contracts")
    if curves:
        data["oil_curve"] = {"source": "Yahoo Finance (NYMEX WTI and Brent monthly futures)", **curves}

    print("Commodity breadth")
    status = {}
    for ticker, name in BREADTH.items():
        s = yahoo(yf, ticker, period="max")
        if s is None or len(s) < 250:
            problems.append(f"Commodity breadth: no usable history for {name}, chart left out")
            status = None
            break
        ma = s.rolling(200).mean()
        # 1 above its own 200-day average, 0 below, empty until the average has 200 closes.
        status[name] = (s > ma).astype(float).where(ma.notna())
    if status:
        # A reading is carried over a holiday or two, never further; a day counts only with at
        # least 12 of the 13 trading (Yahoo's platinum has two-month holes in 2008-09).
        above = pd.concat(status, axis=1).sort_index().ffill(limit=5)
        above = above.loc[above.apply(lambda c: c.first_valid_index()).max():]
        above = above[above.notna().sum(axis=1) >= len(BREADTH) - 1]
        share = above.mean(axis=1) * 100
        smooth = share.rolling(63).mean().dropna()
        if share.index[0] > pd.Timestamp("2009-01-01"):
            problems.append(f"Commodity breadth starts in {share.index[0]:%b %Y}: a member's history was cut short")
        else:
            last = above.iloc[-1]
            data["breadth"] = {"source": "Yahoo Finance (13 energy, metal and agricultural futures)",
                               "as_of": above.index[-1].strftime("%Y-%m-%d"),
                               "above": [n for n in above.columns if last[n] == 1],
                               "below": [n for n in above.columns if last[n] == 0],
                               "daily_now": sig(share.iloc[-1], 4),
                               "series": [{"id": "smooth", "name": "3-month average", **payload(week_last(smooth), 4)},
                                          {"id": "daily", "name": "Daily reading", **payload(week_last(share), 4)}]}

    print("Copper/gold ratio")
    cu, au, y10 = yahoo(yf, "HG=F", period="max"), yahoo(yf, "GC=F", period="max"), fred(fr, "DGS10", 27)
    if cu is not None and au is not None and y10 is not None:
        cg = (pd.concat({"cu": cu, "au": au}, axis=1).dropna().pipe(lambda d: d["cu"] / d["au"]) * 1000)
        cg = cg[cg.index >= "2000-09-01"]
        y10 = y10[y10.index >= cg.index[0]]
        data["copper_gold"] = {"source": "Yahoo Finance (COMEX copper and gold futures); FRED DGS10",
                               "series": [{"id": "ratio", "name": "Copper ÷ gold", **payload(week_last(cg), 5)},
                                          {"id": "y10", "name": "10-year Treasury yield", **payload(week_last(y10), 4)}]}


def fed_path(data: dict, yf, fr) -> None:
    """The fed funds rate the futures market prices for each coming month (100 less the
    contract price), against the Fed's own median projections and the rate today."""
    print("Fed funds futures")
    ladder = futures_ladder(yf, "ZQ", "CBT")
    effr, lo, hi = fred(fr, "EFFR", 1), fred(fr, "DFEDTARL", 1), fred(fr, "DFEDTARU", 1)
    if len(ladder) < 8 or effr is None or lo is None or hi is None:
        problems.append(f"Fed funds futures: {len(ladder)} contracts, chart left out")
        return
    for row in ladder:
        for k in ("now", "m1", "m3"):
            row[k] = None if row[k] is None else round(100 - row[k], 4)
    sep = {}
    try:
        for sid, key in (("FEDTARMD", "median"), ("FEDTARRL", "low"), ("FEDTARRH", "high")):
            s = fr.fred.get_series(sid, observation_start=f"{TODAY.year - 1}-01-01", observation_end=f"{TODAY.year + 6}-12-31").dropna()
            for d, v in s.items():
                sep.setdefault(str(d.year), {})[key] = float(v)
        lr = fred(fr, "FEDTARMDLR", 2)
        sep_date = lr.index[-1].strftime("%Y-%m-%d") if lr is not None else None
        longer = float(lr.iloc[-1]) if lr is not None else None
    except Exception as e:  # noqa: BLE001
        problems.append(f"Fed projections (FEDTARMD): {e}")
        sep, sep_date, longer = {}, None, None
    data["fed_path"] = {"source": "Yahoo Finance (CBOT 30-day fed funds futures); FRED (EFFR, target range, Summary of Economic Projections)",
                        "contracts": ladder, "effr": {"t": effr.index[-1].strftime("%Y-%m-%d"), "v": float(effr.iloc[-1])},
                        "range": [float(lo.iloc[-1]), float(hi.iloc[-1])], "sep": sep, "sep_date": sep_date, "longer_run": longer}


def stock_bond(data: dict, yf) -> None:
    """Whether bonds still hedge equities: the 60-session correlation of SPY and TLT daily
    returns since TLT's launch in 2002, as the Weekly edition's chart 15 draws it."""
    print("Stock-bond correlation")
    spy, tlt = yahoo(yf, "SPY", period="max"), yahoo(yf, "TLT", period="max")
    if spy is None or tlt is None:
        return
    both = pd.concat({"spy": spy, "tlt": tlt}, axis=1).dropna()
    if len(both) < 5000:
        problems.append(f"Stock-bond correlation: only {len(both)} days of SPY and TLT")
        return
    ret = both.pct_change().dropna()
    corr = ret["spy"].rolling(60).corr(ret["tlt"]).dropna()
    regime = pd.Timestamp("2021-01-01")
    before, after = corr[corr.index < regime], corr[corr.index >= regime]
    data["stock_bond"] = {"source": "Yahoo Finance (SPY, TLT daily returns)", "window": 60,
                          "regime": regime.strftime("%Y-%m-%d"), "start": corr.index[0].strftime("%Y-%m-%d"),
                          "share_before": round(float((before > 0).mean() * 100), 1),
                          "share_after": round(float((after > 0).mean() * 100), 1),
                          "now": {"t": corr.index[-1].strftime("%Y-%m-%d"), "v": round(float(corr.iloc[-1]), 4)},
                          **payload(week_last(corr, keep=[corr.index[-1]]), 3)}


def em_vol(data: dict, fr) -> None:
    """CBOE's emerging-markets ETF volatility index (VXEEM) against the VIX, both closes from FRED."""
    print("Emerging-market volatility")
    em, vix = fred(fr, "VXEEMCLS", 16), fred(fr, "VIXCLS", 16)
    if em is None or vix is None:
        return
    if (CUTOFF - em.index[-1]).days > 10:
        problems.append(f"VXEEM: no close since {em.index[-1]:%d %b %Y}, chart left out")
        return
    vix = vix[vix.index >= em.index[0]]
    gap = pd.concat({"em": em, "vix": vix}, axis=1).dropna().pipe(lambda d: d["em"] - d["vix"])
    data["em_vol"] = {"source": "CBOE via FRED (VXEEMCLS, VIXCLS)", "since": gap.index[0].strftime("%Y-%m-%d"),
                      # Over every day both closed: the average gap and the share of days it was wider than now.
                      "gap_avg": round(float(gap.mean()), 2), "gap_wider": round(float((gap > gap.iloc[-1]).mean() * 100), 1),
                      "series": [{"id": "em", "name": "EM volatility (VXEEM)", **payload(thin(em), 4)},
                                 {"id": "vix", "name": "VIX", **payload(thin(vix), 4)}]}


def crypto(data: dict, yf, fr) -> None:
    """The Weekly edition's four crypto charts (generate_weekly.py, 26 and 28-30): bitcoin's
    MVRV Z-score, its correlation with global M2 beside the Z-score, bitcoin against global M2,
    and the ETH/BTC ratio. Same sources and the same definitions."""
    print("Crypto")
    import numpy as np
    from data.fetchers.coinmetrics_fetcher import fetch_btc_mvrv, mvrv_zscore
    from generate_weekly import _global_m2_weekly, _turning_points
    out: dict = {}
    try:
        cm = fetch_btc_mvrv()
        cm["z"] = mvrv_zscore(cm)
    except Exception as e:  # noqa: BLE001
        problems.append(f"Coin Metrics (bitcoin MVRV): {e}; the bitcoin cycle charts are left out")
        cm = None
    try:
        gm2 = _global_m2_weekly(fr)
    except Exception as e:  # noqa: BLE001
        problems.append(f"Global M2: {e}; the global M2 charts are left out")
        gm2 = None

    if cm is not None:
        price = cm["price"].dropna()
        ath_day = price.idxmax()
        out["btc"] = {"t": price.index[-1].strftime("%Y-%m-%d"), "v": float(price.iloc[-1]),
                      "ath": {"t": ath_day.strftime("%Y-%m-%d"), "v": float(price.max())}}

        # MVRV Z-score since 2011, with each cycle's peak and each spell below zero.
        d = cm[cm.index >= "2011-01-01"]
        HOT, COLD = 7.0, 0.0
        z_week = d["z"].resample("W-FRI").last().dropna()
        peaks = []
        for when, _, kind in _turning_points(z_week, 3.0, log=False):
            if kind != "high":
                continue
            near = d["z"][when - pd.Timedelta(weeks=6): when + pd.Timedelta(weeks=6)]
            peaks.append((near.idxmax(), float(near.max())))
        below = d["z"][d["z"] < COLD]
        spell = (below.index.to_series().diff() > pd.Timedelta(days=183)).cumsum()
        lows = [(s.idxmin(), float(s.min())) for _, s in below.groupby(spell.values)]
        marked = [t for t, _ in peaks + lows]
        out["mvrv"] = {"source": "Coin Metrics Community API",
                       "hot": HOT, "cold": COLD, "last_hot": d.index[d["z"] > HOT].max().strftime("%Y-%m-%d"),
                       "peaks": [{"t": t.strftime("%Y-%m-%d"), "v": round(v, 2)} for t, v in peaks],
                       "lows": [{"t": t.strftime("%Y-%m-%d"), "v": round(v, 2)} for t, v in lows],
                       "now": {"t": d.index[-1].strftime("%Y-%m-%d"), "z": round(float(d["z"].iloc[-1]), 3),
                               "mv": float(d["mcap"].iloc[-1]), "rv": float(d["rcap"].iloc[-1])},
                       # Market and realised value in US$ billions.
                       "series": [{"id": "mv", "name": "Market value (MV)", **payload(week_last(d["mcap"] / 1e9), 4)},
                                  {"id": "rv", "name": "Realised value (RV)", **payload(week_last(d["rcap"] / 1e9), 4)},
                                  {"id": "z", "name": "MVRV Z-score", **payload(week_last(d["z"], keep=marked), 4)}]}

    if cm is not None and gm2 is not None:
        # Bitcoin against global M2 since 2013, shaded where global M2 is below a year earlier
        # for two months or more (spells under eight weeks apart joined).
        btc = cm["price"][cm.index >= "2013-01-01"].dropna()
        m2 = gm2[gm2.index >= "2013-01-01"]
        if len(btc) < 3000 or len(m2) < 500:
            problems.append(f"Bitcoin vs global M2: only {len(btc)} days of price and {len(m2)} weeks of M2")
        else:
            out["btc_m2"] = {"source": "Coin Metrics; OECD broad money of seven economies in US dollars at FRED exchange rates",
                             "spells": spans(m2.pct_change(52) < 0, 56, 56),
                             "series": [{"id": "btc", "name": "Bitcoin", **payload(week_last(btc), 5)},
                                        {"id": "m2", "name": "Global M2", **payload(m2, 5)}]}

        # Bitcoin's 52-week correlation with global M2 (weekly closes, in logs), beside the Z-score.
        wk = pd.DataFrame({"btc": cm["price"].resample("W-FRI").last(), "z": cm["z"].resample("W-FRI").last(), "m2": gm2}).dropna()
        wk["corr"] = np.log(wk["btc"]).rolling(52).corr(np.log(wk["m2"]))
        wk = wk[wk.index >= "2012-01-01"].dropna()
        if len(wk) < 300:
            problems.append("Bitcoin's correlation with global M2: too little overlapping history")
        else:
            turns = _turning_points(cm["z"][cm.index >= "2011-01-01"].resample("W-FRI").last().dropna(), 3.0, log=False)
            falls = []
            for i, (when, _, kind) in enumerate(turns):
                if kind == "high":
                    end = next((w for w, _, k in turns[i + 1:] if k == "low"), wk.index[-1])
                    if end > wk.index[0]:
                        falls.append((max(when, wk.index[0]), end))
            falling = pd.Series(False, index=wk.index)
            for a, b in falls:
                falling |= (wk.index >= a) & (wk.index <= b)
            neg = wk["corr"] < 0
            run = neg.astype(int)[::-1].cumprod()[::-1] if bool(neg.iloc[-1]) else None    # the current spell below zero
            out["z_m2"] = {"source": "Coin Metrics; OECD broad money of seven economies in US dollars at FRED exchange rates",
                           "falls": [[a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d")] for a, b in falls],
                           "avg_fall": round(float(wk["corr"][falling].mean()), 3), "avg_other": round(float(wk["corr"][~falling].mean()), 3),
                           "share_pos": round(float((wk["corr"] > 0).mean() * 100), 1), "mean": round(float(wk["corr"].mean()), 3),
                           "low": {"t": wk["corr"].idxmin().strftime("%Y-%m-%d"), "v": round(float(wk["corr"].min()), 3)},
                           "neg_weeks": int(run.sum()) if run is not None else 0,
                           "series": [{"id": "z", "name": "MVRV Z-score", **payload(wk["z"], 4)},
                                      {"id": "corr", "name": "Correlation with global M2", **payload(wk["corr"], 3)}]}

    # ETH/BTC since ether's Yahoo history begins (November 2017), with its 52-week mean. The
    # mean spans 365 calendar days: crypto trades every day, so 252 sessions would be 36 weeks.
    btc_y, eth_y = yahoo(yf, "BTC-USD", period="max"), yahoo(yf, "ETH-USD", period="max")
    if btc_y is not None and eth_y is not None:
        both = pd.concat({"btc": btc_y, "eth": eth_y}, axis=1).dropna()
        ratio = both["eth"] / both["btc"]
        mean52 = ratio.rolling("365D", min_periods=330).mean().dropna()
        out["eth_btc"] = {"source": "Yahoo Finance (BTC-USD, ETH-USD)",
                          "series": [{"id": "ratio", "name": "ETH/BTC", **payload(week_last(ratio), 4)},
                                     {"id": "mean52", "name": "52-week mean", **payload(week_last(mean52), 4)},
                                     {"id": "btc", "name": "Bitcoin", **payload(week_last(both["btc"]), 6)},
                                     {"id": "eth", "name": "Ether", **payload(week_last(both["eth"]), 6)}]}
    if out:
        data["crypto"] = out


# ── Liquidity, funding and positioning ──────────────────────────────────────
# US net liquidity: the Fed's balance sheet (WALCL) less the Treasury's account at the
# Fed (WTREGEN) and the overnight reverse repo facility (RRPONTSYD), each Wednesday.
# The facility's daily data run without a break from its launch in September 2013,
# so the series starts there rather than reading a gap as zero.
NYFED_REPO_URL = "https://markets.newyorkfed.org/api/rp/results/search.json"
REPO_FROM = "2019-09-01"          # the Fed resumed repo operations on 17 September 2019
SRF_START = "2021-07-28"          # the Standing Repo Facility was set up on 28 July 2021
CFTC_URL = "https://publicreporting.cftc.gov/resource/{}.json"
CFTC_TFF, CFTC_DISAGG = "gpe5-46if", "72hh-3qpy"     # futures-only reports
# Treasury futures by CFTC contract code, with each contract's face value in dollars.
TREASURY_FUTURES = {"042601": 200_000, "044601": 100_000, "043602": 100_000,
                    "043607": 100_000, "020601": 100_000, "020604": 100_000}
# Speculative positioning: leveraged funds in the financial futures (Traders in Financial
# Futures report), managed money in the commodities (Disaggregated report).
COT_MARKETS = [("spx", "S&P 500", "E-mini S&P 500", "tff", ["13874A"]),
               ("ust", "Treasuries", "Treasury futures, 2-year to Ultra bond", "tff", list(TREASURY_FUTURES)),
               ("dxy", "Dollar index", "ICE US Dollar Index", "tff", ["098662"]),
               ("jpy", "Yen", "CME Japanese yen", "tff", ["097741"]),
               ("wti", "Crude oil", "NYMEX WTI crude", "dis", ["067651"]),
               ("gold", "Gold", "COMEX gold", "dis", ["088691"])]
COT_Z_WEEKS = 156                 # three years of weekly reports


def peaks(s: pd.Series, floor: float, apart_days: int) -> list[dict]:
    """The highest points of a series that spikes: the largest value, then the largest
    at least `apart_days` from any already taken, while above `floor`."""
    taken: list[pd.Timestamp] = []
    for t, v in s.sort_values(ascending=False).items():
        if v < floor:
            break
        if all(abs((t - u).days) >= apart_days for u in taken):
            taken.append(t)
    return [{"t": t.strftime("%Y-%m-%d"), "v": sig(float(s[t]), 6)} for t in sorted(taken)]


def cftc(dataset: str, codes: list[str], fields: list[str]) -> pd.DataFrame:
    import requests
    where = ("cftc_contract_market_code in(" + ",".join(f"'{c}'" for c in codes) + ")"
             " AND report_date_as_yyyy_mm_dd >= '2006-01-01T00:00:00'")
    resp = requests.get(CFTC_URL.format(dataset), timeout=60, headers={"User-Agent": "Mozilla/5.0 (Monetaria web edition)"},
                        params={"$select": ",".join(["report_date_as_yyyy_mm_dd", "cftc_contract_market_code"] + fields),
                                "$where": where, "$order": "report_date_as_yyyy_mm_dd", "$limit": 50000})
    resp.raise_for_status()
    df = pd.DataFrame(resp.json())
    if df.empty:
        raise ValueError("no rows")
    df["t"] = pd.to_datetime(df.pop("report_date_as_yyyy_mm_dd")).dt.tz_localize(None).dt.normalize()
    for c in fields:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df.duplicated(["t", "cftc_contract_market_code"]).any():
        raise ValueError("duplicate report rows")
    return df.dropna(subset=fields)


def liquidity(data: dict, yf, fr) -> None:
    """US net liquidity against the S&P 500, bank reserves against Fedwire payments, the
    repo and fed funds rates against interest on reserves, dollar-funding stress (Fed swap
    lines and the New York Fed's repo operations), the volume of Treasury repo, and
    speculative positioning from the CFTC's Commitments of Traders."""
    print("Liquidity, funding and positioning")
    import requests
    out: dict = {}

    # Net liquidity, each Wednesday, with the S&P 500's close on the same day.
    walcl, tga, rrp = fred(fr, "WALCL", 15), fred(fr, "WTREGEN", 15), fred(fr, "RRPONTSYD", 15)
    spx = yahoo(yf, "^GSPC", start="2013-01-01")
    if walcl is not None and tga is not None and rrp is not None and spx is not None:
        w = pd.DataFrame({"fed": walcl / 1e3, "tga": tga / 1e3}).dropna()        # US$ billion
        on = lambda s, d: s[(s.index <= d) & (s.index > d - pd.Timedelta(days=7))]
        w["rrp"] = [on(rrp, d).iloc[-1] if len(on(rrp, d)) else float("nan") for d in w.index]
        w["spx"] = [on(spx, d).iloc[-1] if len(on(spx, d)) else float("nan") for d in w.index]
        # A week missing any part (the latest, before FRED has it) is left out, never filled.
        w = w[w.index >= "2013-09-25"].dropna()
        w["net"] = w.fed - w.tga - w.rrp
        out["netliq"] = {"source": "FRED WALCL, WTREGEN, RRPONTSYD; Yahoo Finance (^GSPC)",
                         "series": [{"id": k, "name": n, **payload(w[k], 6)} for k, n in
                                    [("net", "Net liquidity, US$ bn"), ("fed", "Fed total assets, US$ bn"),
                                     ("tga", "Treasury General Account, US$ bn"), ("rrp", "Overnight reverse repo, US$ bn"),
                                     ("spx", "S&P 500")]]}
    else:
        problems.append("Net liquidity: a FRED or Yahoo series is missing; the net liquidity charts are left out")

    # Central bank liquidity swaps: dollars lent to foreign central banks, Wednesday level.
    swpt = fred(fr, "SWPT", 20)
    if swpt is not None:
        s = (swpt / 1e3)[swpt.index >= "2007-01-01"]
        out["swaps"] = {"source": "FRED SWPT (Federal Reserve H.4.1)", **payload(s, 6), "peaks": peaks(s, 50, 730)}

    # The New York Fed's repo operations: amount outstanding on each operation day, which
    # since July 2021 is the Standing Repo Facility's take-up (its loans are overnight).
    try:
        end = (CUTOFF or pd.Timestamp(TODAY)).date()
        resp = requests.get(NYFED_REPO_URL, timeout=90, headers={"User-Agent": "Mozilla/5.0 (Monetaria web edition)"},
                            params={"startDate": REPO_FROM, "endDate": end.isoformat(), "operationTypes": "Repo"})
        resp.raise_for_status()
        ops = resp.json()["repo"]["operations"]
        rows = [(pd.Timestamp(o["operationDate"]), pd.Timestamp(o["settlementDate"]), pd.Timestamp(o["maturityDate"]),
                 float(o["totalAmtAccepted"]) / 1e9) for o in ops if o.get("auctionStatus") == "Results"]
        days = sorted({r[0] for r in rows})
        outstanding = pd.Series({d: sum(a for _, st, mt, a in rows if st <= d < mt) for d in days}).sort_index()
        if len(outstanding) < 500:
            raise ValueError(f"only {len(outstanding)} operation days")
        srf = outstanding[outstanding.index >= SRF_START]
        out["repo"] = {"source": "Federal Reserve Bank of New York, Markets Data API", "srf_start": SRF_START,
                       "n_ops": len(rows), **payload(outstanding, 6),
                       "peak": {"t": outstanding.idxmax().strftime("%Y-%m-%d"), "v": sig(float(outstanding.max()), 6)},
                       "srf_peak": {"t": srf.idxmax().strftime("%Y-%m-%d"), "v": sig(float(srf.max()), 6)}}
    except Exception as e:  # noqa: BLE001
        problems.append(f"New York Fed repo operations: {e}; the repo chart is left out")

    # Bank reserves at the Fed: the weekly level, and each month's average as a share of the
    # average day's Fedwire Funds payments, from January 2015, the first month Fedwire publishes.
    res = fred(fr, "WRESBAL", 13)
    try:
        if res is None:
            raise ValueError("FRED WRESBAL is missing")
        from charts.world_charts.banking_liquidity import weighted_monthly_reserves
        from data.fetchers.fedwire import fetch_monthly
        pay = fetch_monthly()
        if (pd.Timestamp(TODAY) - pay.index[-1].end_time.normalize()).days > 80:
            raise ValueError(f"Fedwire's latest month is {pay.index[-1]}, too old to publish")
        mon = weighted_monthly_reserves(res[res.index.dayofweek == 2])
        ratio = (100 * mon / pay).dropna().sort_index()
        # The Fed's own published readings: a gap above 2 points means the method has drifted.
        for month, expected in (("2022-06", 75), ("2025-03", 71)):
            got = ratio.get(pd.Period(month, freq="M"))
            if got is not None and abs(got - expected) > 2:
                raise ValueError(f"{month} reads {got:.1f}%, against the Fed's {expected}%")
        ratio.index = ratio.index.to_timestamp(how="end").normalize()
        level = res[res.index >= ratio.index[0] - pd.DateOffset(months=1)] / 1e6       # US$ trillion
        out["reserves"] = {"source": "FRED WRESBAL (Federal Reserve H.4.1); Federal Reserve Financial Services, Fedwire Funds monthly statistics",
                           "level": payload(level, 5), "ratio": payload(ratio, 4)}
    except Exception as e:  # noqa: BLE001
        problems.append(f"Bank reserves: {e}; the reserves chart is left out")

    # SOFR and the fed funds rate less the interest rate on reserve balances (IOER before IORB
    # replaced it on 29 July 2021), each day, from SOFR's first day in April 2018.
    sofr, effr, iorb, ioer = fred(fr, "SOFR", 10), fred(fr, "EFFR", 10), fred(fr, "IORB", 10), fred(fr, "IOER", 10)
    if sofr is not None and effr is not None and iorb is not None and ioer is not None:
        ior = pd.concat([ioer[ioer.index < iorb.index[0]], iorb])
        spread = ((sofr - ior.reindex(sofr.index)) * 100).dropna().round(1)
        fspread = ((effr - ior.reindex(effr.index)) * 100).dropna().round(1)
        out["sofr_iorb"] = {"source": "FRED SOFR, EFFR, IORB, IOER", "iorb_start": iorb.index[0].strftime("%Y-%m-%d"), **payload(spread, 4)}
        out["effr_iorb"] = payload(fspread[fspread.index >= spread.index[0]], 4)
    else:
        problems.append("SOFR and EFFR less IORB: a FRED series is missing; the chart is left out")

    # The daily volume of overnight Treasury repo behind SOFR, US$ billion.
    vol = fred(fr, "SOFRVOL", 10)
    if vol is not None:
        out["repo_volume"] = {"source": "FRED SOFRVOL (Federal Reserve Bank of New York)", **payload(vol, 5)}

    # Commitments of Traders: net positions as a share of open interest, and their 3-year z-scores.
    try:
        tf = ["open_interest_all", "lev_money_positions_long", "lev_money_positions_short",
              "asset_mgr_positions_long", "asset_mgr_positions_short"]
        df_ = ["open_interest_all", "m_money_positions_long_all", "m_money_positions_short_all"]
        tff = cftc(CFTC_TFF, [c for m in COT_MARKETS if m[3] == "tff" for c in m[4]], tf)
        dis = cftc(CFTC_DISAGG, [c for m in COT_MARKETS if m[3] == "dis" for c in m[4]], df_)
        markets = []
        for mid, name, contract, rep, codes in COT_MARKETS:
            src = tff if rep == "tff" else dis
            d = src[src.cftc_contract_market_code.isin(codes)].copy()
            lo, sh = ("lev_money_positions_long", "lev_money_positions_short") if rep == "tff" else \
                     ("m_money_positions_long_all", "m_money_positions_short_all")
            # Treasury contracts are summed at face value, so a 2-year note counts double.
            fv = d.cftc_contract_market_code.map(TREASURY_FUTURES).fillna(1) if mid == "ust" else 1
            for c in ["open_interest_all", lo, sh]:
                d[c] = d[c] * fv
            g = d.groupby("t")[["open_interest_all", lo, sh]].sum().sort_index()
            pct = (g[lo] - g[sh]) / g["open_interest_all"] * 100
            m, sd = pct.rolling(COT_Z_WEEKS, min_periods=COT_Z_WEEKS).mean(), pct.rolling(COT_Z_WEEKS, min_periods=COT_Z_WEEKS).std(ddof=0)
            z = ((pct - m) / sd).dropna()
            markets.append({"id": mid, "name": name, "contract": contract,
                            "group": "Leveraged funds" if rep == "tff" else "Managed money",
                            "pct": payload(pct, 4), "z": payload(z, 4)})
        t = tff[tff.cftc_contract_market_code.isin(TREASURY_FUTURES)].copy()
        fv = t.cftc_contract_market_code.map(TREASURY_FUTURES)
        g = t.assign(lev=(t.lev_money_positions_long - t.lev_money_positions_short) * fv / 1e9,
                     am=(t.asset_mgr_positions_long - t.asset_mgr_positions_short) * fv / 1e9).groupby("t")[["lev", "am"]].sum()
        last = max(pd.Timestamp(m["pct"]["d0"]) + pd.Timedelta(days=sum(m["pct"]["dd"])) for m in markets)
        out["cot"] = {"source": "CFTC Commitments of Traders, futures only (Traders in Financial Futures; Disaggregated)",
                      "as_of": last.strftime("%Y-%m-%d"), "z_weeks": COT_Z_WEEKS, "markets": markets,
                      "basis": {"lev": payload(g.lev, 6), "am": payload(g.am, 6)}}
    except Exception as e:  # noqa: BLE001
        problems.append(f"CFTC Commitments of Traders: {e}; the positioning charts are left out")

    if out:
        data["liquidity"] = out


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
    CUTOFF = max(pd.Timestamp(last_session()), pd.Timestamp(signals["week"]["to"]))
    print(f"Daily series to {CUTOFF.date()}")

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
    real = fred(fr, "DFII10", WEEKLY_YEARS)
    be = fred(fr, "T10YIE", WEEKLY_YEARS)
    if dgs10 is not None and real is not None and be is not None:
        data["real"] = {"source": "FRED DGS10, DFII10, T10YIE",
                        "series": [{"id": "nominal", "name": "10-year Treasury", **payload(dgs10, 4)},
                                   {"id": "real", "name": "10-year TIPS (real)", **payload(real, 4)},
                                   {"id": "breakeven", "name": "10-year breakeven inflation", **payload(be, 4)}]}
    # Real yields at five and ten years (the Weekly real-yields chart, 13), and the
    # breakevens beside them. The Treasury fits its TIPS curve from five years out,
    # so there is no 2-year real yield to show (FRED has no DFII2).
    real5 = fred(fr, "DFII5", WEEKLY_YEARS)
    be5 = fred(fr, "T5YIE", WEEKLY_YEARS)
    fwd = fred(fr, "T5YIFR", WEEKLY_YEARS)
    if real5 is not None and real is not None:
        data["tips"] = {"source": "FRED DFII5, DFII10, T5YIE, T10YIE, T5YIFR",
                        "series": [r for r in [
                            {"id": "real5", "name": "5-year TIPS", **payload(real5, 4)},
                            {"id": "real10", "name": "10-year TIPS", **payload(real, 4)},
                            {"id": "be5", "name": "5-year breakeven", **payload(be5, 4)} if be5 is not None else None,
                            {"id": "be10", "name": "10-year breakeven", **payload(be, 4)} if be is not None else None,
                            {"id": "fwd", "name": "5-year, 5-year forward", **payload(fwd, 4)} if fwd is not None else None,
                        ] if r]}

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

    print("Excess bond premium")
    try:
        import io
        import requests
        resp = requests.get(EBP_URL, timeout=30, headers={"User-Agent": "Mozilla/5.0 (Monetaria web edition)"})
        resp.raise_for_status()
        eb = pd.read_csv(io.StringIO(resp.text), parse_dates=["date"]).set_index("date").sort_index()
        need = {"gz_spread", "ebp", "est_prob"}
        if not need <= set(eb.columns):
            raise ValueError(f"columns changed: {', '.join(eb.columns)}")
        eb = eb[list(need)].apply(pd.to_numeric, errors="coerce").dropna()
        if len(eb) < 400 or (pd.Timestamp(TODAY) - eb.index[-1]).days > 120:
            raise ValueError(f"{len(eb)} months, latest {eb.index[-1]:%b %Y}")
        data["ebp"] = {"source": "Federal Reserve Board", "url": "https://www.federalreserve.gov/econres/notes/feds-notes/updating-the-recession-risk-and-the-excess-bond-premium-20161006.html",
                       "series": [{"id": "ebp", "name": "Excess bond premium", **payload((eb["ebp"] * 100).round(1), 4)},
                                  {"id": "gz", "name": "GZ credit spread", **payload((eb["gz_spread"] * 100).round(1), 4)},
                                  {"id": "prob", "name": "Recession probability", **payload((eb["est_prob"] * 100).round(1), 4)}]}
    except Exception as e:  # noqa: BLE001
        problems.append(f"Excess bond premium (Federal Reserve Board): {e}")

    print("Bank lending standards")
    # Senior Loan Officer Opinion Survey: the net share of banks tightening standards,
    # quarterly since 1990 (credit cards since 1996). FRED dates each survey by its quarter.
    sloos = {sid: fred(fr, sid, 40) for sid in ("DRTSCILM", "DRTSCIS", "DRTSCLCC")}
    if sloos["DRTSCILM"] is not None:
        names = {"DRTSCILM": ("large", "Business loans, large and mid-sized firms"),
                 "DRTSCIS": ("small", "Business loans, small firms"),
                 "DRTSCLCC": ("cards", "Credit cards")}
        data["sloos"] = {"source": "Federal Reserve Board, Senior Loan Officer Opinion Survey, via FRED",
                         "series": [{"id": names[k][0], "name": names[k][1], "fred": k, **payload(v, 4)}
                                    for k, v in sloos.items() if v is not None]}

    print("Volatility")
    vix = yahoo(yf, "^VIX", start=start)
    vix3m = fred(fr, "VXVCLS", DAILY_YEARS)
    move = yahoo(yf, "^MOVE", start=start)
    if vix is not None and vix3m is not None:
        data["vol"] = {"source": "Yahoo Finance (VIX, MOVE), FRED VXVCLS (VIX 3-month)",
                       "series": [{"id": "vix", "name": "VIX", **payload(vix, 4)},
                                  {"id": "vix3m", "name": "VIX 3-month", **payload(vix3m, 4)}]
                       + ([{"id": "move", "name": "MOVE", **payload(move, 4)}] if move is not None else [])}

    print("Rotation and risk appetite")
    def ratio(a: str, b: str, since: str | None) -> pd.Series | None:
        sa, sb = yahoo(yf, a, period="max"), yahoo(yf, b, period="max")
        if sa is None or sb is None:
            return None
        both = pd.concat({"a": sa, "b": sb}, axis=1).dropna()
        if since:
            both = both[both.index >= since]
        return (both["a"] / both["b"]).dropna()
    hb = ratio("SPHB", "SPLV", None)

    # Defensives against cyclicals, as generate_weekly.py builds it: each basket the mean
    # of its members' daily returns, compounded. Six years, so the 26-week average is
    # defined from the start of the longest (5-year) window.
    legs = {t: yahoo(yf, t, start=(TODAY - timedelta(days=int(6 * 365.25))).isoformat()) for t in {**DEFENSIVE, **CYCLICAL}}
    gone = [t for t, s in legs.items() if s is None or len(s) < 500]
    if gone:
        problems.append(f"Defensives vs cyclicals: no price history for {', '.join(gone)}")
    else:
        prices = pd.concat(legs, axis=1).dropna()
        daily = prices.pct_change().fillna(0)
        basket = lambda ts: (1 + daily[list(ts)].mean(axis=1)).cumprod()  # noqa: E731
        dc = basket(DEFENSIVE) / basket(CYCLICAL) * 100
        mean26 = dc.rolling(130).mean().dropna()      # about 26 weeks of sessions
        data["defcyc"] = {"source": "Yahoo Finance, SPDR sector ETFs", "defensive": DEFENSIVE, "cyclical": CYCLICAL,
                          "series": [{"id": "ratio", "name": "Defensives ÷ cyclicals", **payload(dc, 6)},
                                     {"id": "mean26", "name": "26-week average", **payload(mean26, 6)}]}
    usrec = fred(fr, "USREC", 60)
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
        if len(px) > 1:   # a day is the previous session, whatever the calendar gap
            out["d"] = sig((px.iloc[-1] / px.iloc[-2] - 1) * 100, 4)
            dates["d"] = px.index[-2].strftime("%Y-%m-%d")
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

    print("Scoreboard, rebuilt to the latest session")
    history: dict[str, dict] = {}
    try:
        import tempfile
        from data.fetchers.nse_tri import NiftyTRIFetcher
        from data.processors.market_matrix import build as build_matrix
        yrec = Recording(YFinanceFetcher())
        with tempfile.TemporaryDirectory() as tmp:
            nrec = Recording(NiftyTRIFetcher(audit_dir=Path(tmp)))
            fresh = build_matrix(yrec, CUTOFF, nse_fetcher=nrec)
        fresh["as_of"] = str(CUTOFF.date())
        if sum(len(g["rows"]) for g in fresh["groups"]) < 0.8 * sum(len(g["rows"]) for g in matrix["groups"]):
            raise ValueError("fewer than four in five of the edition's markets")
        matrix = fresh
        # The same return series the scoreboard measured, as weekly closes over ten years.
        kept = {**yrec.series, **nrec.series}
        for g in matrix["groups"]:
            for r in g["rows"]:
                s = kept.get(r["ticker_or_series"])
                wk = weekly_closes(s, WEEKLY_YEARS) if s is not None else None
                if wk is not None and len(wk) > 60:
                    history[r["id"]] = payload(wk, 6)
        if len(history) < sum(len(g["rows"]) for g in matrix["groups"]):
            problems.append("Weekly history missing for some scoreboard markets; they chart 52 weeks only")
    except Exception as e:  # noqa: BLE001
        problems.append(f"Scoreboard kept at the weekly edition ({matrix['as_of']}): {e}")

    print("Assets JSON")
    keep = ("id", "label", "group", "currency", "source", "source_url", "instrument_or_index", "ticker_or_series",
            "return_method", "latest_date", "latest_level", "returns", "anchor_dates", "off_high", "high_date",
            "trend_state", "distance_from_sma_pct")
    data["matrix"] = {
        "as_of": matrix["as_of"], "methodology": matrix["methodology"],
        "groups": [{"id": g["id"], "label": g["label"],
                    "rows": [{**{k: r.get(k) for k in keep},
                              "spark": {"t": [p["date"] for p in r["sparkline"]], "v": [sig(p["value"], 5) for p in r["sparkline"]]},
                              **({"hist": history[r["id"]]} if r["id"] in history else {})}
                             for r in g["rows"]]} for g in matrix["groups"]],
    }
    data["signals"] = {k: signals[k] for k in ("week", "window_weeks", "history_years", "notable", "rows")}

    print("Unusual moves on the day")
    import config.signals_settings as scfg
    day_rows, left = [], []
    for spec in scfg.SERIES:
        try:
            series = (yf.get_close_series(spec["code"], period=f"{scfg.HISTORY_YEARS}y") if spec["source"] == "yfinance"
                      else fr.fetch_series(spec["code"], period_years=scfg.HISTORY_YEARS))
            row, reason = day_signals(pd.to_numeric(series, errors="coerce"), spec, CUTOFF)
        except Exception as e:  # noqa: BLE001
            row, reason = None, f"download failed ({e})"
        if row is None:
            left.append(f"{spec['name']}: {reason}")
        else:
            day_rows.append(row)
    if len(left) > scfg.MAX_MISSING_SHARE * len(scfg.SERIES):
        problems.append(f"Unusual moves on the day left out: {len(left)} of {len(scfg.SERIES)} series could not be measured")
    else:
        data["signals_day"] = {"as_of": str(CUTOFF.date()), "window_sessions": 756, "notable": scfg.NOTABLE,
                               "rows": sorted(day_rows, key=lambda r: (-abs(r["multiple"]), r["name"])), "left_out": left}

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
            known = hs[hs.index <= CUTOFF]
            if len(known) and CUTOFF not in wk.index and (CUTOFF - known.index[-1]).days <= 45:
                wk.loc[CUTOFF] = known.iloc[-1]   # the rate in force on the latest session
            b["path"] = payload(wk.sort_index(), 4)
        data["pboc_cutover"] = ws.PBOC_POLICY_RATE_CUTOVER.isoformat()
    except Exception as e:  # noqa: BLE001
        problems.append(f"Policy-rate paths: {e}")
    data["central_banks"] = banks
    data["rate_cycle"] = world["rate_cycle"]
    data["calendar"] = world.get("calendar", [])

    commodity_extras(data, yf, fr, start)
    fed_path(data, yf, fr)
    stock_bond(data, yf)
    em_vol(data, fr)
    crypto(data, yf, fr)
    liquidity(data, yf, fr)

    # The latest close in the market series, which can trail CUTOFF when a source is late.
    closes = [pd.Timestamp(r["d0"]) + pd.Timedelta(days=sum(r["dd"])) for g in ("equities", "commodities", "fx")
              for r in data.get(g, {}).get("series", [])]
    data["edition"] = {"weekly": weekly_dir.name, "world": macro_dir.name,
                       "week_from": signals["week"]["from"], "week_to": signals["week"]["to"],
                       "as_of": (max(closes) if closes else CUTOFF).strftime("%Y-%m-%d"),
                       "built": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
    data["problems"] = problems
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB)")
    for p in problems:
        print(f"  Problem: {p}")


if __name__ == "__main__":
    main()
