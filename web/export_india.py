"""Export the data behind the Monetaria web edition's India page.

Every dataset is read through the loader the India dashboard already uses
(generate_india.py, charts/india_charts and data/processors), so the web page
shows the same validated, official observations as the PNG charts. Where the
dashboard publishes a JSON sidecar beside a chart, that sidecar is read from
the latest edition under assets/india/.

Nothing is estimated or filled in. A dataset whose loader fails is left out and
listed under "problems"; the page then leaves that figure out.

    PYTHONPATH=. .venv/bin/python web/export_india.py
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import warnings
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from export_weekly import latest_dir, payload, sig, thin  # noqa: E402

OUT = ROOT / "web" / "data" / "india.json"
problems: list[str] = []
data: dict = {}


def month_series(frame: pd.DataFrame, col: str, month_col: str = "month") -> dict | None:
    s = frame[[month_col, col]].dropna()
    if s.empty:
        return None
    idx = pd.to_datetime(s[month_col].astype(str).str[:7] + "-01")
    return payload(pd.Series(s[col].astype(float).values, index=idx))


def attempt(name: str, fn) -> None:
    """Run one dataset's export; record the failure and carry on."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            value = fn()
        if value is not None:
            data[name] = value
    except Exception as exc:  # noqa: BLE001 - each source fails on its own
        problems.append(f"{name}: {type(exc).__name__}: {exc}"[:240])


def sidecar(folder: Path, name: str) -> dict:
    return json.loads((folder / name).read_text())


# ── Monthly macro (india_macro.db) ───────────────────────────────────────────
def monthly() -> dict:
    from data import paths
    with sqlite3.connect(f"file:{paths.INDIA_DB}?mode=ro", uri=True) as conn:
        df = pd.read_sql_query("SELECT * FROM india_monthly ORDER BY month", conn)
    out = {}
    for key, col in [("pmi_mfg", "india_mfg_pmi"), ("pmi_svc", "india_svc_pmi"), ("pmi_comp", "india_composite_pmi"),
                     ("cpi", "india_cpi_yoy"), ("cpi_food", "india_food_cpi_yoy"), ("cpi_core", "india_core_cpi_yoy"),
                     ("credit", "india_bank_credit_yoy"), ("deposits", "india_deposit_growth_yoy"), ("m3", "india_m3_yoy"),
                     ("exports", "india_exports_usd_bn"), ("imports", "india_imports_usd_bn"),
                     ("trade_deficit", "india_trade_deficit_usd_bn"), ("fpi_nsdl", "india_fpi_net_inr_cr")]:
        rows = df
        if key in ("cpi", "cpi_food"):
            # Only rates the store marks as official or checked manual entries: the unmarked
            # 2023 headline rows are not MoSPI's year-on-year rates and stay out.
            flags = df["source_flags"].map(lambda f: (json.loads(f or "{}") if isinstance(f, str) else {}).get(col))
            rows = df[flags.notna()]
        s = month_series(rows, col)
        if s:
            out[key] = s
    # The reporting date behind the latest bank credit figure: mid-month until the month-end one is out.
    bank = df.dropna(subset=["india_bank_credit_yoy"]).tail(1)
    if len(bank):
        flag = json.loads(bank.iloc[0]["source_flags"] or "{}").get("india_bank_credit_yoy", "")
        day = re.search(r"as_of=(\d{4}-\d{2}-\d{2})", flag)
        if day:
            out["credit_asof"] = day[1]
    mtd = df.dropna(subset=["india_fpi_mtd_inr_cr"]).tail(1)
    if len(mtd):
        r = mtd.iloc[0]
        out["fpi_mtd"] = {"month": r["month"], "value": sig(r["india_fpi_mtd_inr_cr"]), "asof": str(r["india_fpi_mtd_asof"])[:10]}
    return out


def iip() -> dict:
    from data import paths
    with sqlite3.connect(f"file:{paths.INDIA_DB}?mode=ro", uri=True) as conn:
        df = pd.read_sql_query("SELECT month, growth_rate, index_level, base_year FROM india_iip_monthly ORDER BY month", conn)
    return {"growth": month_series(df, "growth_rate"), "index": month_series(df, "index_level"), "base": df.base_year.iloc[-1]}


def iip_industries() -> dict:
    from charts.india_charts.india_mospi_activity import heatmap_data
    from data.fetchers import mospi_iip_industries as src
    h = heatmap_data(src.load())
    return {"months": [m["month"] for m in h["months"]], "latest": h["latest_month"],
            "breadth": {k: h["breadth"][k] for k in ("expanding", "contracting", "total", "median_growth")},
            "status": h["rows"][0]["cells"][-1]["status"], "base": h["base_year"], "source_url": h["source_url"],
            "rows": [{"name": r["display_name"], "nic": r["nic_code"],
                      "v": [None if c["value"] is None else sig(c["value"], 4) for c in r["cells"]]} for r in h["rows"]]}


def gva() -> dict:
    from data import paths
    with sqlite3.connect(f"file:{paths.INDIA_DB}?mode=ro", uri=True) as conn:
        df = pd.read_sql_query("SELECT * FROM india_gva_quarterly ORDER BY quarter", conn)
    df = df.dropna(subset=["headline_yoy"])
    return {"base": df.base_year.iloc[-1], "release": df.release_date.iloc[-1],
            "rows": [{"q": r.quarter, "fy": r.fiscal_year, "fq": int(r.fiscal_quarter),
                      "primary": sig(r.primary_pp, 4), "secondary": sig(r.secondary_pp, 4),
                      "tertiary": sig(r.tertiary_pp, 4), "total": sig(r.headline_yoy, 4)} for r in df.itertuples()]}


def investment() -> dict:
    from data import paths
    g = pd.read_csv(paths.GMD_INVESTMENT_CSV)
    g = g[g.ISO3 == "IND"].dropna(subset=["finv_GDP"]).sort_values("year")
    return payload(pd.Series(g.finv_GDP.values, index=pd.to_datetime(g.year.astype(str) + "-01-01")), 4)


# ── Inflation ────────────────────────────────────────────────────────────────
def cpi_contributions() -> dict:
    from data.processors import cpi_contributions as cpi
    _, derived, manifest = cpi.load_current()
    buckets = list(derived[-1]["buckets"])
    return {"buckets": buckets, "latest": manifest["latest_month"],
            "rows": [{"m": d["month"], "b": [sig(float(d["buckets"][b]), 4) for b in buckets],
                      "headline": sig(float(d["published_headline"]), 4)} for d in derived]}


def cpi_items(folder: Path) -> dict:
    j = sidecar(folder, "06b_india_cpi_items.json")
    pick = lambda rows: [{"item": r["item_name"], "class": r.get("class"), "div": r.get("division"),
                          "v": sig(float(r["inflation"]), 4)} for r in rows]
    return {"month": j["latest_month"], "base": j["base_year"], "up": pick(j["increases"]), "down": pick(j["declines"])}


def expectations() -> dict:
    from data.processors import rbi_surveys as rbi
    records, _ = rbi.read_observations(rbi.discover_inflation(rbi.INFLATION_DIR))
    rows = [r for r in records if r.get("current") is not None]
    out = {}
    for key in ("current", "three_month", "one_year"):
        s = pd.Series({pd.Timestamp(r["date"]): r[key] for r in rows if r.get(key) is not None}).sort_index()
        out[key] = payload(s, 4)
    out["round"] = rows[-1]["round"]
    return out


def price_categories() -> dict:
    from data.processors import rbi_surveys as rbi
    rep = rbi.read_categories(rbi.discover_inflation(rbi.INFLATION_DIR))
    return {"date": str(rep["survey_date"])[:10], "round": rep["round"],
            "rows": [{"name": c["category"], "m3": sig(c["three_month"], 4), "y1": sig(c["one_year"], 4)} for c in rep["categories"]]}


# ── Money and liquidity ──────────────────────────────────────────────────────
def money_market() -> dict:
    from data.fetchers.rbi_money_market import read_rows
    from charts.india_charts.india_monetary import liquidity_average
    f = pd.DataFrame(read_rows())
    f["date"] = pd.to_datetime(f["date"])
    f = f.sort_values("date")
    num = lambda col: pd.to_numeric(f.set_index("date")[col], errors="coerce")
    s = lambda col: payload(num(col), 5)
    f["net_liquidity_injection_cr"] = pd.to_numeric(f["net_liquidity_injection_cr"], errors="coerce")
    avg = liquidity_average(f).dropna()
    return {"call": s("call_rate"), "treps": s("treps_rate"), "mrepo": s("market_repo_rate"),
            "repo": s("repo_rate"),
            "liq": payload(num("net_liquidity_injection_cr") / 100_000, 5),
            "liq_avg": payload(avg, 5), "source_url": f.source_url.iloc[-1]}


def liquidity_operations() -> dict:
    """What the RBI used each day to manage banks' cash, ₹ lakh crore, over the dashboard chart's
    twelve months. `net` is the RBI's own net figure turned round: absorption above zero."""
    from charts.india_charts.india_liquidity_operations import liquidity_operations_data
    from data.fetchers.rbi_liquidity import read_rows
    f = liquidity_operations_data(read_rows()).dropna(subset=["net_injection_cr"])
    cols = {"sdf": f.sdf_cr, "vrrr": f.variable_rate_reverse_repo_cr, "vrr": f.variable_rate_repo_cr,
            "msf": f.msf_cr, "net": -f.net_injection_cr}
    return {**{k: payload(v, 6) for k, v in cols.items()},
            "release": f"{f.release_date.iloc[-1]:%Y-%m-%d}", "source_url": f.source_url.iloc[-1]}


CD_HALF_MONTHS = pd.Timestamp("2025-12-01")   # CDs reported by calendar half-month from here, by fortnight before


def funding_by_borrower(rows: pd.DataFrame) -> dict:
    """Short-term money each borrower raised by month, ₹ lakh crore (`raised`), and the change on a year
    earlier of the latest three months together, % (`yoy`). Single months are too uneven to compare: issuance
    jumps at quarter-ends, and three months always hold exactly one. Only months reported in full count, in
    one unbroken run.

    The RBI moved CDs from fortnights ending on alternate Fridays to calendar half-months in December 2025.
    It published both 12 and 15 December; the first overlaps the second and is dropped. Three months of
    fortnights cover 84 or 98 days, not a quarter, so the change for CDs compares the amount raised per day
    covered."""
    rows = rows.assign(date=pd.to_datetime(rows.date), fetched=pd.to_datetime(rows.fetched_at.str[:10]))
    half_months = (rows.date.dt.day == 15) | rows.date.dt.is_month_end
    rows = rows[~((rows.instrument == "CD") & (rows.date >= CD_HALF_MONTHS) & ~half_months)]
    rows = rows.assign(month=lambda x: x.date.dt.to_period("M"))
    out = {}
    for key, name in (("cp", "CP"), ("cd", "CD"), ("tb", "T-Bill")):
        f = rows[rows.instrument == name].sort_values("date")
        raised = pd.to_numeric(f.gross_issuance_cr).groupby(f.month).sum() / 100_000
        if name == "T-Bill":   # weekly auctions: the first and the latest month may be part-covered
            first, end = f.month.min(), f.month.max()
            part = [first] if f.date.min().day > 7 else []
            month_end = end.to_timestamp(how="end").normalize()
            if f.date.max() + pd.Timedelta(days=8) <= month_end or f.fetched.max() <= month_end:
                part.append(end)
            raised = raised.drop(part)
        else:                  # two reports a month
            raised = raised[f.groupby("month").date.nunique() >= 2]
        raised = raised.reindex(pd.period_range(raised.index.min(), raised.index.max(), freq="M"))
        gaps = raised.index[raised.isna()]
        if len(gaps):
            raised = raised[raised.index > gaps[-1]]
        pace = raised.rolling(3).sum()
        if name == "CD":
            covered = np.where(f.date < CD_HALF_MONTHS, 14, np.where(f.date.dt.day == 15, 15, f.date.dt.day - 15))
            pace = pace / pd.Series(covered, index=f.month.values).groupby(level=0).sum().reindex(raised.index).rolling(3).sum()
        yoy = ((pace / pace.shift(12) - 1) * 100).dropna()
        if yoy.empty:
            raise ValueError(f"{name}: too little history for a change on the year")
        stamp = lambda x: pd.Series(x.values, index=x.index.to_timestamp())
        out[key] = {"raised": payload(stamp(raised), 5), "yoy": payload(stamp(yoy), 4)}
    return out


def short_term_funding() -> dict:
    from data.fetchers.india_short_term_funding import read_rows
    return funding_by_borrower(pd.DataFrame(read_rows()))


def tbills() -> dict:
    from data import paths
    f = pd.read_csv(paths.INDIA_SHORT_TERM_FUNDING_CSV, parse_dates=["date"])
    f = f[f.instrument == "T-Bill"]
    return {str(int(t)): payload(g.set_index("date").rate_high_pct.astype(float).sort_index(), 5)
            for t, g in f.groupby("tenor_days")}


# ── External ─────────────────────────────────────────────────────────────────
def external() -> dict:
    from data import paths
    w = pd.read_csv(paths.RBI_WSS_CSV, parse_dates=["date"]).sort_values("date")
    r = pd.read_csv(paths.RBI_REER_CSV, parse_dates=["date"]).sort_values("date")
    v = pd.read_csv(paths.INDIA_EXTERNAL_CSV, parse_dates=["date"]).sort_values("date")
    return {"reserves": payload(w.set_index("date").total_reserves_usd_mn / 1000, 5),
            "reserves_release": str(w.release_date.iloc[-1]),
            "reer": payload(r.set_index("date").reer.astype(float), 5),
            "reer_provisional": [str(d.date()) for d in r.loc[r.provisional.astype(str).str.lower() == "true", "date"]],
            "cab": payload(v.set_index("date").current_account_gdp_pct.astype(float), 4),
            "cab_usd": payload(v.set_index("date").current_account_usd_bn.astype(float), 4),
            "std": payload(v.set_index("date").short_term_debt_reserves_pct.astype(float), 4),
            "ext_debt": payload(v.set_index("date").external_debt_gdp_pct.astype(float), 4)}


# ── Equities ─────────────────────────────────────────────────────────────────
def flows() -> dict:
    from data.processors import nse_institutional_flows as nif
    from data.processors.nse_options_risk_premium import load_history
    daily, _ = nif.load()
    nifty, _ = load_history()
    wk = nif.weekly(daily)
    sessions = nifty["nifty50_close"].dropna().groupby(nifty.index.to_period("W-FRI")).size()
    out = []
    for t, r in wk.iterrows():
        expected = int(sessions.get(t.to_period("W-FRI"), 0))
        out.append({"w": t.strftime("%Y-%m-%d"), "fpi": sig(r.fpi_net_cr), "dii": sig(r.dii_net_cr),
                    "n": int(r.sessions), "complete": int(r.sessions) >= expected})
    d = daily.loc[daily.index >= daily.index.max() - pd.DateOffset(months=3)]
    return {"weekly": out, "daily": {"fpi": payload(d.fpi_net_cr, 6), "dii": payload(d.dii_net_cr, 6)}}


def volatility() -> dict:
    from data.processors.nse_options_risk_premium import load_risk_premium
    p, _ = load_risk_premium()
    p = p.dropna(subset=["realized_vol_pct"])
    return {k: payload(p[c], 5) for k, c in [("nifty", "nifty50_close"), ("vix", "india_vix_close"),
                                              ("rv", "realized_vol_pct")]}


def valuations() -> dict:
    from data.fetchers.nse_valuations.production import load_chart_data
    rows, meta = load_chart_data()
    return {"method": meta.get("percentile_method"),
            "rows": [{"name": r["label"], "metric": r["metric"], "now": r["current_multiple"], "pct": sig(r["percentile"], 4),
                      "n": r["historical_count"], "from": r["history_start"], "to": r["history_end"], "asof": r["observation_date"]} for r in rows]}


def rotation(folder: Path) -> dict:
    """NIFTY sector returns from the stored NSE allIndices snapshot, which the web build
    refreshes each weekday: the day (against the previous close), the week and the year,
    validated by the rotation chart's own checks (nse_sector_rotation.validate_snapshot).
    If the snapshot fails them, the published twelve-month chart is used alone."""
    from data import paths
    from data.fetchers.nse_sector_rotation import validate_snapshot
    try:
        status = json.loads((paths.NSE_ROTATION_DIR / "status.json").read_text())
        raw = json.loads((paths.NSE_ROTATION_DIR / "raw" / f"{status['sha256']}.json").read_text())
        rows, meta = validate_snapshot(raw["changes"], raw["snapshot"])
        live = {r["index"]: r for r in raw["snapshot"]["data"]}
        ch = raw["changes"]
        day = lambda i: sig((live[i]["last"] / live[i]["previousClose"] - 1) * 100, 4) if live[i].get("previousClose") else None
        return {"asof": meta["observation_date"], "from": meta["year_ago_date"],
                "week_from": datetime.strptime(ch[rows[0]["index"]]["week_ago_date"], "%d-%b-%Y").date().isoformat(),
                "basis": meta["return_type"],
                "rows": [{"name": r["label"], "v": r["return_pct"], "w": ch[r["index"]]["change_pct"], "d": day(r["index"]),
                          "last": r["last"]} for r in rows]}
    except Exception as e:  # noqa: BLE001
        problems.append(f"NIFTY sectors: the NSE snapshot failed its checks, twelve months only ({e})")
    j = sidecar(folder, "23_india_sector_rotation_12m_benchmark.json")
    return {"asof": j["observation_date"], "from": j["year_ago_date"], "week_from": None, "basis": j["return_type"],
            "rows": [{"name": r["label"], "v": r["return_pct"], "w": None, "d": None, "last": r["last"]} for r in j["rows"]]}


def equity_matrix(folder: Path) -> dict:
    """The India matrix rebuilt from the stored official NSE gross TRI histories, which the web
    build refreshes each weekday, with each index's day added from the same history. If the
    rebuild fails its checks, the monthly edition's matrix is used as published."""
    try:
        from config.india_equity_matrix import INDICES
        from data.fetchers.india_equity_tri import DEFAULT_PATH
        from data.processors.india_equity_matrix import build, validate_series
        snap = json.loads(Path(DEFAULT_PATH).read_text())
        j = build(snap, pd.Timestamp(date.today()))
        specs = {x["id"]: x for x in INDICES}
        hist = {e["id"]: validate_series(e, specs[e["id"]], snap["as_of"]) for e in snap["series"]}
        for g in j["groups"]:
            for r in g["rows"]:
                h = hist.get(r["id"])
                if r.get("status") == "available" and h is not None:
                    h = h.loc[:r["latest_date"]]
                    r["returns"]["1D"] = float((h.iloc[-1] / h.iloc[-2] - 1) * 100) if len(h) > 1 else None
    except Exception as e:  # noqa: BLE001
        problems.append(f"India equity matrix kept at the monthly edition: {e}")
        j = sidecar(folder, "india_equity_matrix.json")
    groups = []
    for g in j["groups"]:
        rows = []
        for r in g["rows"]:
            if r.get("status") != "available":
                continue
            sp = r.get("sparkline") or []
            rows.append({"id": r["id"], "label": r["label"], "returns": {k: sig(v, 4) for k, v in r["returns"].items()},
                         "off_high": sig(r.get("off_5y_high"), 4), "level": r["latest_level"], "asof": r["latest_date"],
                         "st": [p["date"] for p in sp], "sv": [sig(p["value"], 5) for p in sp]})
        groups.append({"label": g["label"], "rows": rows})
    return {"asof": j["as_of"], "method": j["return_method"], "note": j.get("methodology_note"), "groups": groups}


# ── Bonds: the 10-year, the 91-day bill and the repo rate ────────────────────
DBIE_COLS = {"g10": "10-Year G-Sec Yield (FBIL) (%)", "b91": "91-Day Treasury Bill (Primary) Yield (%)",
             "repo": "Policy Repo Rate (%)"}


def fred_client():
    from config.settings import FRED_API_KEY
    from data.fetchers.fred_fetcher import FredFetcher
    return FredFetcher(api_key=FRED_API_KEY)


def extend_yields(history: pd.Series, weekly: pd.Series) -> tuple[pd.Series, list]:
    """The hand-downloaded DBIE history, then the weeks only the RBI's weekly supplement has.

    The supplement prints two decimals and DBIE four, so on weeks in both they must agree to
    the rounding. Weeks that do not are returned, and the supplement is then left out."""
    weekly = weekly.dropna().sort_index()
    both = history.index.intersection(weekly.index)
    off = [t for t in both if abs(history[t] - weekly[t]) > 0.0051]
    newer = weekly[weekly.index > history.index[-1]]
    if off or newer.empty or both.empty:
        return history, off
    return pd.concat([history, newer]), []


def bonds() -> dict:
    """Weekly yields from the RBI's DBIE workbook (the 10-year from FBIL, the 91-day bill at
    the primary auction), carried on by its Weekly Statistical Supplement. The repo rate steps
    on each MPC decision date, from the RBI Sentinel archive, and runs to the latest
    money-market day."""
    from data.paths import DBIE_WORKBOOK, RBI_SENTINEL_DB
    from data.processors.world_snapshot import read_rbi_repo_history
    from data.fetchers.rbi_money_market import read_rows
    df = pd.read_excel(DBIE_WORKBOOK, sheet_name="Weekly", header=3)
    missing = [c for c in ["Period", *DBIE_COLS.values()] if c not in df.columns]
    if missing:
        raise ValueError(f"DBIE Weekly sheet has no {missing}: RBI changed the layout")
    idx = pd.to_datetime(df["Period"], errors="coerce")
    col = {}
    for k, c in DBIE_COLS.items():
        s = pd.Series(pd.to_numeric(df[c], errors="coerce").values, index=idx)
        col[k] = s[s.index.notna()].dropna().sort_index()
    from data import paths
    with sqlite3.connect(f"file:{paths.INDIA_DB}?mode=ro", uri=True) as conn:
        known = conn.execute("SELECT 1 FROM sqlite_master WHERE name='india_weekly_rates'").fetchone()
        wss = (pd.read_sql_query("SELECT * FROM india_weekly_rates", conn, parse_dates=["week_ending"])
               .set_index("week_ending") if known else None)
    for k, c in (("g10", "gsec_10y"), ("b91", "tbill_91d"), ("repo", "repo")):
        if wss is not None:
            col[k], off = extend_yields(col[k], wss[c].astype(float))
            if off:
                problems.append(f"bonds: {c} differs between DBIE and the weekly supplement, first {off[0].date()}; "
                                "weeks after the workbook left out")
    g10, b91 = col["g10"], col["b91"]

    dec = read_rbi_repo_history(RBI_SENTINEL_DB).sort_index().astype(float)
    on = lambda t: float(dec[dec.index <= t].iloc[-1])
    start = g10.index[0]
    if dec.index[0] > start:
        raise ValueError("RBI Sentinel decisions start after the DBIE yields")
    # The RBI's own weekly repo column must agree with the decisions on every week.
    off = [t for t, v in col["repo"].items() if t >= start and abs(v - on(t)) > 1e-9]
    if off:
        problems.append(f"bonds: weekly repo differs from MPC decisions on {len(off)} weeks, first {off[0].date()}")
    mm = pd.DataFrame(read_rows())
    last_day = max(g10.index[-1], dec.index[-1], pd.to_datetime(mm["date"]).max())
    pts = [(start, on(start))]
    for t, v in dec[dec.index > start].items():
        if v != pts[-1][1]:
            pts += [(t - pd.Timedelta(days=1), pts[-1][1]), (t, v)]
    pts.append((last_day, pts[-1][1]))
    repo = pd.Series([v for _, v in pts], index=pd.DatetimeIndex([t for t, _ in pts]))
    repo = repo[~repo.index.duplicated(keep="last")]
    return {"g10": payload(g10, 4), "b91": payload(b91, 4), "repo": payload(repo, 4),
            "decisions": [{"t": t.strftime("%Y-%m-%d"), "v": sig(v, 4)} for t, v in dec.items()],
            "source_url": "https://data.rbi.org.in/DBIE/"}


# ── Nifty valuations: earnings against re-rating, and the mid/small-cap premium ──
VAL_INDICES = {"n": "Nifty 50", "m": "Nifty Midcap 150", "s": "Nifty Smallcap 250"}
BASIS_CHANGE = "2021-03-31"   # NSE Indices: P/E on consolidated earnings from 31 March 2021


def nse_month_ends() -> pd.DataFrame:
    """Close and P/E of the Nifty 50, Midcap 150 and Smallcap 250 from the stored official NSE
    daily index files (archives.nseindia.com ind_close_all), the last file of each month."""
    from data.paths import NSE_VALUATIONS_DIR
    rows = []
    for d in sorted((NSE_VALUATIONS_DIR / "sources").iterdir()):
        f = d / "raw.csv"
        if not f.exists():
            continue
        x = pd.read_csv(f)
        x.columns = [c.strip() for c in x.columns]
        names = x["Index Name"].astype(str).str.strip()
        for k, name in VAL_INDICES.items():
            r = x[names == name]
            if len(r):
                rows.append({"date": pd.to_datetime(r.iloc[0]["Index Date"], format="%d-%m-%Y"), "k": k,
                             "close": pd.to_numeric(r.iloc[0]["Closing Index Value"], errors="coerce"),
                             "pe": pd.to_numeric(r.iloc[0]["P/E"], errors="coerce")})
    f = pd.DataFrame(rows).drop_duplicates(["date", "k"], keep="last")
    last = f.groupby([f.date.dt.to_period("M"), "k"]).date.transform("max")
    return f[f.date == last].sort_values("date")


def nifty_valuation() -> dict:
    """P/Es of the Nifty 50, Midcap 150 and Smallcap 250 at each month-end since NSE moved index
    P/Es to consolidated earnings."""
    f = nse_month_ends()
    pe = {k: f[(f.k == k) & (f.date >= pd.Timestamp(BASIS_CHANGE))].set_index("date").pe.dropna() for k in VAL_INDICES}
    return {"basis_change": BASIS_CHANGE, "pe": {k: payload(s[s > 0], 4) for k, s in pe.items()},
            "source_url": "https://archives.nseindia.com/content/indices/"}


# ── Drawdowns: the Nifty 50, Next 50, Midcap 150 and Smallcap 250 ─────────────
DD_INDICES = {"n50": "nifty-50", "nn50": "nifty-next-50", "m150": "nifty-midcap-150", "s250": "niftysmallcap250"}
DD_NAMES = {"n50": "Nifty 50", "nn50": "Nifty Next 50", "m150": "Nifty Midcap 150", "s250": "Nifty Smallcap 250"}


def drawdowns() -> dict:
    """Each index's fall from its highest close of the past 252 sessions, daily, from the stored
    official NSE gross total-return histories the India matrix uses, checked the same way."""
    from config.india_equity_matrix import INDICES
    from data.fetchers.india_equity_tri import DEFAULT_PATH
    from data.processors.india_equity_matrix import validate_series
    snap = json.loads(Path(DEFAULT_PATH).read_text())
    specs, entries = {x["id"]: x for x in INDICES}, {e["id"]: e for e in snap["series"]}
    out = {}
    for k, sid in DD_INDICES.items():
        x = validate_series(entries[sid], specs[sid], snap["as_of"])
        dd = (x / x.rolling(252, min_periods=252).max() - 1) * 100
        out[k] = {"name": DD_NAMES[k], "dd": payload(dd.dropna(), 4)}
    return {"asof": snap["as_of"], "basis": snap["return_method"], "series": out}


# ── NIFTY downside skew: put against call implied volatility ──────────────────
def downside_skew() -> dict:
    """The dashboard's weekly NIFTY option skew (30-day, 25-delta put less call implied volatility,
    from NSE F&O bhavcopies) over its three-year window. Only dates with both a skew and an
    official Nifty 50 close count, as in the dashboard."""
    from data.processors.nse_nifty_downside_skew import HISTORY_MONTHS, load_nifty_close_history, load_skew
    daily, meta = load_skew()
    nifty = load_nifty_close_history()
    daily = daily.loc[daily.index.intersection(nifty.index)].sort_index()
    last = daily.index[-1]
    if (pd.Timestamp(date.today()) - last).days > 10:
        raise ValueError(f"the latest matched skew, {last.date()}, is more than ten days old")
    daily = daily.loc[daily.index >= last - pd.DateOffset(months=HISTORY_MONTHS)]
    weekly = daily.groupby(daily.index.to_period("W-FRI"), sort=True).tail(1)
    if len(weekly) < 140:
        raise ValueError(f"only {len(weekly)} complete weeks of skew")
    if not np.isfinite(weekly["downside_skew_pp"].to_numpy(dtype=float)).all():
        raise ValueError("the skew has gaps")
    return {"skew": payload(weekly["downside_skew_pp"], 4), "put": payload(weekly["put_iv_25_30d_pct"], 4),
            "call": payload(weekly["call_iv_25_30d_pct"], 4), "months": HISTORY_MONTHS,
            "method": meta.get("calculation_version")}


# ── The rupee against its emerging-market peers ──────────────────────────────
EM_PEERS = {"CNY": ("DEXCHUS", "Chinese yuan"), "KRW": ("DEXKOUS", "Korean won"), "TWD": ("DEXTAUS", "Taiwan dollar"),
            "THB": ("DEXTHUS", "Thai baht"), "MYR": ("DEXMAUS", "Malaysian ringgit"), "BRL": ("DEXBZUS", "Brazilian real"),
            "MXN": ("DEXMXUS", "Mexican peso"), "ZAR": ("DEXSFUS", "South African rand")}


def rupee_peers() -> dict:
    """Each currency's value in dollars (1 / units per dollar) from the Federal Reserve's H.10
    noon rates on FRED, on the days every rate is published. The basket is the equal-weighted
    geometric mean of the eight peers, so its change over any window is the average of theirs
    in logs."""
    fr = fred_client()
    raw = {"INR": fr.fetch_series("DEXINUS", period_years=16)}
    for c, (sid, _) in EM_PEERS.items():
        raw[c] = fr.fetch_series(sid, period_years=16)
    df = pd.DataFrame({c: pd.to_numeric(s, errors="coerce") for c, s in raw.items()}).dropna()
    df.index = pd.to_datetime(df.index)
    value = 1 / df
    basket = np.exp(np.log(value[list(EM_PEERS)]).mean(axis=1))
    t1 = df.index[-1]
    j = df.index.searchsorted(t1 - pd.DateOffset(years=1))
    y1 = {c: sig(100 * (value[c].iloc[-1] / value[c].iloc[j] - 1), 4) for c in ["INR", *EM_PEERS]}
    return {"rupee": payload(thin(value["INR"]), 6), "basket": payload(thin(basket), 6), "per_usd": sig(df["INR"].iloc[-1], 6),
            "peers": [{"code": c, "name": n} for c, (_, n) in EM_PEERS.items()],
            "y1": y1, "y1_from": df.index[j].strftime("%Y-%m-%d")}


# ── Public finances ──────────────────────────────────────────────────────────
def public_finances() -> dict:
    import generate_india as gi
    from data.processors.gst_revenue import load_gst_growth
    from data.processors.fiscal_interest import load_interest_data
    monthly_acc, budget, _gdp = gi.load_cag_tables()
    years = {}
    for fy, g in monthly_acc.groupby("FY", sort=True):
        be = budget[(budget.FY == fy) & (budget.Month == "BE")]
        years[fy] = {"months": [m.split("-")[0] for m in g.Month],
                     "capex": [sig(x / 100_000, 4) for x in g["Capital Expenditure"]],
                     "revex": [sig(x / 100_000, 4) for x in g["Revenue Expenditure"]],
                     "fd": [sig(x / 100_000, 4) for x in g["Fiscal Deficit"]],
                     "capex_be": sig(be["Capital Expenditure"].iloc[0] / 100_000, 4) if len(be) else None,
                     "fd_be": sig(be["Fiscal Deficit"].iloc[0] / 100_000, 4) if len(be) and pd.notna(be["Fiscal Deficit"].iloc[0]) else None}
    gst = load_gst_growth()
    interest, interest_months = load_interest_data()
    return {"cag": years, "financing": deficit_financing(gi), "gst": [{"m": r.month, "gross": int(r.gross_gst_crore), "net": int(r.net_gst_crore),
                                   "gross_yoy": sig(r.gross_yoy, 4), "net_yoy": sig(r.net_yoy, 4)} for r in gst.itertuples()],
            "interest": [{"fy": r.fy, "status": r.status, "share": sig(r.interest_share, 4)} for r in interest.itertuples()],
            "interest_ytd": [{"m": r.month, "share": sig(r.interest_share, 4)} for r in interest_months.itertuples()]}


def deficit_financing(gi) -> dict | None:
    """How the latest fiscal year's deficit is financed, year to date at each month and in the Budget
    Estimate, from the checked financing rows of the CGA monthly accounts (the dashboard's own groups).
    A blank row within a group counts as zero: the load checks prove the rest add up to the total."""
    fin = gi.load_cag_financing()
    if fin.empty:
        return None
    fy = fin["FY"].max()
    rows = fin[fin["FY"] == fy]
    months = rows[~rows["Month"].isin(["BE", "RE"])]
    months = months.iloc[sorted(range(len(months)), key=lambda i: gi._fiscal_sort_key(fy, months["Month"].iloc[i]))]
    budget = rows[rows["Month"] == "BE"]

    def one(r, label):
        parts = [sig(sum(0.0 if pd.isna(r[c]) else float(r[c]) for c in cols) / 100_000, 4) for _, _, cols in gi.FINANCING_GROUPS]
        return {"m": label, "parts": parts, "deficit": sig((float(r["fin_external"]) + float(r["fin_domestic"])) / 100_000, 4)}
    return {"fy": fy, "groups": [g[0] for g in gi.FINANCING_GROUPS],
            "months": [one(r, r["Month"].split("-")[0]) for _, r in months.iterrows()],
            "budget": one(budget.iloc[0], "BE") if len(budget) else None}


# ── Consumer confidence ──────────────────────────────────────────────────────
def consumers(folder: Path) -> dict:
    from data.processors import rbi_surveys as rbi
    c = rbi.load_consumer_comparison(rbi.CONSUMER_DIR)
    out = {"latest": c["latest_date"], "previous": c["previous_date"],
           "series": {g: {"t": [r["date"] for r in rows], "csi": [sig(r["csi"], 4) for r in rows],
                          "fei": [sig(r["fei"], 4) for r in rows]} for g, rows in c["series"].items()}}
    spend = sidecar(folder, "27b_india_discretionary_spending_sentiment.json")
    out["spending"] = {g: {"t": [r["date"] for r in rows], "now": [sig(r["current_net"], 4) for r in rows],
                           "ahead": [sig(r["ahead_net"], 4) for r in rows]} for g, rows in spend["series"].items()}
    comps = []
    for name in ("28_india_consumer_confidence_urban_components.json", "29_india_consumer_confidence_rural_components.json"):
        j = sidecar(folder, name)
        for r in j["components"]:
            comps.append({"geo": r["geography"], "date": r["date"], "h": r["horizon"], "name": r["component"],
                          "net": sig(r["raw_balance"], 4), "up": r.get("increase_or_improve"), "down": r.get("decrease_or_worsen")})
    out["components"] = comps
    out["comp_dates"] = sorted({r["date"] for r in comps})
    return out


def rbi_briefing() -> dict:
    """The newest saved State of the Economy briefing. One India run can miss the article, so an
    earlier edition folder may hold it; past the Streamlit page's age limit it is not shown."""
    from config.soe_settings import MAX_EDITION_AGE_DAYS
    saved = [json.loads(p.read_text()) for p in (ROOT / "assets" / "india").glob("*/soe.json")]
    if not saved:
        raise ValueError("no saved edition")
    b = max(saved, key=lambda x: (x["month"], x["fetched_at"]))
    age = (date.today() - date.fromisoformat(b["published"])).days
    if age > MAX_EDITION_AGE_DAYS:
        raise ValueError(f"the newest saved edition is {b['month']}, published {age} days ago")
    return {k: b[k] for k in ("month", "published", "url", "summary", "conclusion", "changes", "compared_with")}


def main() -> None:
    folder = latest_dir(ROOT / "assets" / "india")
    data["edition"] = {"month": folder.name, "exported": date.today().isoformat(),
                       "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
    attempt("monthly", monthly)
    attempt("iip", iip)
    attempt("iip_industries", iip_industries)
    attempt("gva", gva)
    attempt("investment", investment)
    attempt("cpi_contrib", cpi_contributions)
    attempt("cpi_items", lambda: cpi_items(folder))
    attempt("expectations", expectations)
    attempt("price_categories", price_categories)
    attempt("money", money_market)
    attempt("liq_ops", liquidity_operations)
    attempt("funding", short_term_funding)
    attempt("tbills", tbills)
    attempt("external", external)
    attempt("flows", flows)
    attempt("vol", volatility)
    attempt("valuations", valuations)
    attempt("rotation", lambda: rotation(folder))
    attempt("matrix", lambda: equity_matrix(folder))
    attempt("bonds", bonds)
    attempt("nifty_val", nifty_valuation)
    attempt("drawdowns", drawdowns)
    attempt("skew", downside_skew)
    attempt("rupee_em", rupee_peers)
    attempt("fiscal", public_finances)
    attempt("consumer", lambda: consumers(folder))
    attempt("rbi_briefing", rbi_briefing)
    data["problems"] = problems
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB), edition {folder.name}")
    for p in problems:
        print("  left out:", p)


if __name__ == "__main__":
    main()
