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
import sqlite3
import sys
import warnings
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))

import pandas as pd  # noqa: E402

from export_weekly import latest_dir, payload, sig  # noqa: E402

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
        s = month_series(df, col)
        if s:
            out[key] = s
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


def youth() -> dict:
    from data import paths
    p = pd.read_csv(paths.MOSPI_PLFS_CSV)
    p = p[(p.sector == "Urban") & (p.gender == "Persons") & (p.indicator == "UR")]
    return {g: month_series(p[p.age_group == g], "value_pct") for g in ("15–29", "15+")}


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
            "repo": s("repo_rate"), "sdf": s("sdf_rate"), "msf": s("msf_rate"),
            "liq": payload(num("net_liquidity_injection_cr") / 100_000, 5),
            "liq_avg": payload(avg, 5), "source_url": f.source_url.iloc[-1]}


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
                                              ("rv", "realized_vol_pct"), ("dd", "drawdown_pct")]}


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
    return {"cag": years, "gst": [{"m": r.month, "gross": int(r.gross_gst_crore), "net": int(r.net_gst_crore),
                                   "gross_yoy": sig(r.gross_yoy, 4), "net_yoy": sig(r.net_yoy, 4)} for r in gst.itertuples()],
            "interest": [{"fy": r.fy, "status": r.status, "share": sig(r.interest_share, 4)} for r in interest.itertuples()],
            "interest_ytd": [{"m": r.month, "share": sig(r.interest_share, 4)} for r in interest_months.itertuples()]}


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


def main() -> None:
    folder = latest_dir(ROOT / "assets" / "india")
    data["edition"] = {"month": folder.name, "exported": date.today().isoformat(),
                       "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
    attempt("monthly", monthly)
    attempt("iip", iip)
    attempt("iip_industries", iip_industries)
    attempt("gva", gva)
    attempt("investment", investment)
    attempt("youth", youth)
    attempt("cpi_contrib", cpi_contributions)
    attempt("cpi_items", lambda: cpi_items(folder))
    attempt("expectations", expectations)
    attempt("price_categories", price_categories)
    attempt("money", money_market)
    attempt("tbills", tbills)
    attempt("external", external)
    attempt("flows", flows)
    attempt("vol", volatility)
    attempt("valuations", valuations)
    attempt("rotation", lambda: rotation(folder))
    attempt("matrix", lambda: equity_matrix(folder))
    attempt("fiscal", public_finances)
    attempt("consumer", lambda: consumers(folder))
    soe = folder / "soe.json"
    if soe.exists():
        attempt("soe", lambda: json.loads(soe.read_text()))
    data["problems"] = problems
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB), edition {folder.name}")
    for p in problems:
        print("  left out:", p)


if __name__ == "__main__":
    main()
