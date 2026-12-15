"""Export the data behind the World sections of the Monetaria web edition's Global page.

Two sources, both the World dashboard's own:
- the published World snapshot (assets/macro/<month>/world_snapshot.json):
  global inflation breadth, government bond yields, supply chain pressure,
  European sectors, euro-area systemic stress and US financial conditions;
- the fetchers and calculations generate_macro.py uses for the rest: US
  inflation by category, the labour market, the Fed's balance sheet, the
  CFNAI, emerging-market borrowing costs and currencies, US
  equity valuations, country risk premiums and the OECD leading indicators.

Real policy rates put the two together: the BIS's policy rate for each economy
less its latest consumer price inflation. No figure on this page is entered by
hand, so the World dashboard's manual PMIs are not read here.

Nothing is estimated or filled in. A dataset that fails is left out and listed
under "problems"; the page then leaves that figure out.

    PYTHONPATH=. .venv/bin/python web/export_world.py
"""

from __future__ import annotations

import json
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))

import pandas as pd  # noqa: E402

from export_weekly import latest_dir, payload, sig  # noqa: E402

OUT = ROOT / "web" / "data" / "world.json"
problems: list[str] = []
data: dict = {}


def attempt(name: str, fn) -> None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            value = fn()
        if value is not None:
            data[name] = value
    except Exception as exc:  # noqa: BLE001 - each source fails on its own
        problems.append(f"{name}: {type(exc).__name__}: {exc}"[:240])


def months_payload(s: pd.Series, digits: int = 5) -> dict:
    """A monthly series on a full calendar, keeping missing months as null so a chart can show the gap."""
    s = s.copy()
    s.index = pd.DatetimeIndex(s.index).to_period("M")
    s = s[~s.index.duplicated(keep="last")].sort_index()
    cal = pd.period_range(s.index[0], s.index[-1], freq="M")
    s = s.reindex(cal)
    return {"m0": str(cal[0]), "v": [sig(x, digits) for x in s.values]}


# ── From the published snapshot ───────────────────────────────────────────
def from_snapshot(snap: dict) -> None:
    def breadth():
        ib = snap["inflation_breadth"]
        rows = []
        for c in ib["countries"]:
            h = (c.get("series") or {}).get("headline") or []
            if not h:
                continue
            rows.append({"code": c["code"], "label": c["label"], "aggregate": c.get("aggregate", False),
                         "m": [x["month"] for x in h], "v": [sig(x["value"], 4) for x in h],
                         "core": [sig(x["value"], 4) for x in (c["series"].get("core") or [])],
                         "core_m": [x["month"] for x in (c["series"].get("core") or [])]})
        return {"as_of": ib["as_of"], "breadth": ib["breadth"], "units": ib["units"], "rows": rows,
                "excluded": ib.get("excluded", []), "methodology": ib.get("methodology", ""),
                "sources": ib.get("sources", [])}
    attempt("inflation_breadth", breadth)

    def yields():
        gy = snap["global_yields"]
        rows = []
        for c in gy["countries"]:
            m = [x for x in c.get("monthly") or [] if x.get("value") is not None]
            if not m:
                continue
            s = pd.Series([x["value"] for x in m], index=pd.to_datetime([x["date"] for x in m]))
            rows.append({"code": c["code"], "label": c["label"], "region": c.get("region"),
                         "monthly": payload(s, 4), "latest": c.get("latest"), "stale": c.get("stale", False),
                         "note": c.get("monthly_note")})
        return {"as_of": gy["as_of"], "rows": rows, "methodology": gy.get("methodology", ""),
                "sources": gy.get("sources", []), "issues": gy.get("issues", [])}
    attempt("global_yields", yields)

    def supply():
        sc = snap["supply_chain"]
        s = pd.Series([r["value"] for r in sc["rows"]], index=pd.to_datetime([r["month"] + "-01" for r in sc["rows"]]))
        return {"series": months_payload(s, 4), "units": sc["units"], "as_of": sc["as_of"], "source_url": sc.get("source_url")}
    attempt("supply_chain", supply)

    def europe():
        try:
            return europe_daily()
        except Exception as e:  # noqa: BLE001
            problems.append(f"europe_sectors: daily refresh failed, World edition kept ({e})")
        es = snap["europe_sectors"]
        return {"as_of": es["as_of"], "latest": es.get("latest_observation"), "week_start": es.get("week_start"),
                "ttm_start": es.get("ttm_start"), "coverage": es.get("coverage"), "basis": es.get("return_basis"),
                "rows": [{"name": r["sector"], "w": sig(r["weekly"], 4), "y": sig(r["ttm"], 4)} for r in es["rows"]]}
    attempt("europe_sectors", europe)

    def ciss():
        ci = snap["ciss"]
        daily = pd.Series([r["CISS"] for r in ci["rows"]], index=pd.to_datetime([r["date"] for r in ci["rows"]]))
        drivers = ["SS_FIN", "SS_EMN", "SS_MMN", "SS_BMN", "SS_FXN", "SS_CON"]
        mrows = ci["monthly"]["rows"]
        return {"daily": payload(daily, 4), "as_of": ci["as_of"], "latest": ci.get("latest_observation"),
                "months": [r["month"] for r in mrows], "composite": [sig(r["SS_CIN"], 4) for r in mrows],
                "drivers": {k: [sig(r[k], 4) for r in mrows] for k in drivers}, "source_url": ci.get("source_url")}
    attempt("ciss", ciss)

    def nfci():
        nf = snap["nfci"]
        idx = pd.to_datetime([r["date"] for r in nf["rows"]])
        out = {k: payload(pd.Series([r[k] for r in nf["rows"]], index=idx), 4) for k in ("NFCI", "Risk", "Credit", "Leverage")}
        return {**out, "as_of": nf["as_of"], "latest": nf.get("latest_observation"), "source_url": nf.get("source_url")}
    attempt("nfci", nfci)


def europe_daily() -> dict:
    """The World pipeline's own European sector calculation (data/fetchers/europe_sectors.py:
    the same ETFs, adjusted closes and common-date rules), run to the latest session, with
    the day's change added from the same common dates."""
    from datetime import timedelta
    from data.fetchers.europe_sectors import SECTORS, prepare
    from data.fetchers.yfinance_fetcher import YFinanceFetcher
    from export_weekly import last_session
    yf = YFinanceFetcher()
    hist = {t: yf.get_total_return_series(t, period="2y") for t in SECTORS}
    res = prepare(hist, today=last_session() + timedelta(days=1))
    naive = lambda d: (lambda x: x.tz_localize(None) if x.tzinfo else x)(pd.Timestamp(d)).normalize()
    frame = pd.concat({t: pd.Series(pd.to_numeric(h, errors="coerce").to_numpy(), index=[naive(d) for d in h.index])
                       for t, h in hist.items()}, axis=1).dropna()
    end = pd.Timestamp(res["latest_observation"])
    frame = frame[frame.index <= end]
    prev = frame.index[-2]
    day = {t: (frame.at[end, t] / frame.at[prev, t] - 1) * 100 for t in SECTORS}
    return {"as_of": res["as_of"], "latest": res["latest_observation"], "week_start": res["week_start"],
            "ttm_start": res["ttm_start"], "day_start": prev.strftime("%Y-%m-%d"), "coverage": res["coverage"],
            "basis": res["return_basis"],
            "rows": [{"name": r["sector"], "d": sig(day[r["ticker"]], 4), "w": sig(r["weekly"], 4), "y": sig(r["ttm"], 4)}
                     for r in res["rows"]]}


# ── Through generate_macro.py's fetchers and calculations ─────────────────
def from_fetchers() -> None:
    import generate_macro as gm
    from config.macro_settings import CPI_INDEXES, CPI_RELATIVE_IMPORTANCE, EM_FX_PEERS
    from config.settings import FRED_API_KEY
    from config.world_settings import OECD_CLI_COUNTRIES
    from data.fetchers.fred_fetcher import FredFetcher
    from data.processors.world_snapshot import fetch_oecd, monthly, yoy_by_date

    engine = gm.MacroDataEngine(FredFetcher(api_key=FRED_API_KEY))

    def us_inflation():
        indexes = pd.DataFrame({key: monthly(engine.fetch_raw(f"us_cpi_{key}")) for key in CPI_INDEXES})
        headline = yoy_by_date(indexes["all_items"])
        parts = gm.cpi_contributions(indexes, CPI_RELATIVE_IMPORTANCE)
        parts["services_ex_shelter"] = parts.pop("core_services") - parts["shelter"]
        latest = headline.index[-1]
        start = (latest - pd.DateOffset(months=gm.INFLATION_MONTHS - 1)).to_period("M")
        cal = pd.period_range(start, latest.to_period("M"), freq="M")
        def on_cal(s):
            s = s.copy(); s.index = pd.DatetimeIndex(s.index).to_period("M")
            return [sig(x, 4) for x in s[~s.index.duplicated(keep="last")].reindex(cal).values]
        pce = yoy_by_date(engine.fetch_raw("us_core_pce"))
        keys = [k for k, _, _ in gm.CPI_BARS]
        return {"months": [str(m) for m in cal], "parts": {k: on_cal(parts[k]) for k in keys},
                "names": {k: n for k, n, _ in gm.CPI_BARS}, "order": keys,
                "headline": on_cal(headline), "core_pce": on_cal(pce)}
    attempt("us_inflation", us_inflation)

    def labour():
        u = engine.get_transformed("us_unemployment")
        c = (engine.get_transformed("us_claims").rolling(4).mean() / 1000).dropna()
        p = engine.get_transformed("us_payrolls").dropna()
        return {"unemployment": payload(u, 4), "claims_4w": payload(c, 4),
                "payrolls": {"month": p.index[-1].strftime("%Y-%m"), "value": sig(p.iloc[-1], 4)} if not p.empty else None}
    attempt("us_labour", labour)

    def balance_sheet():
        bs = engine.get_transformed("fed_balance_sheet") / 1_000_000
        return {"assets": payload(bs, 5), "qe": ["2020-03-01", "2022-03-01"], "qt": ["2022-06-01", "2025-12-01"]}
    attempt("fed_balance_sheet", balance_sheet)

    def cfnai():
        from charts.world_charts.cfnai import prepare
        f = prepare(engine.fetch_raw("us_cfnai"), engine.fetch_raw("us_cfnai_ma3"))
        return {"monthly": months_payload(f["monthly"], 4), "ma3": months_payload(f["ma3"], 4)}
    attempt("cfnai", cfnai)

    def em_borrowing():
        lines = {"hy": "em_hy_yield", "ig": "em_ig_yield", "ust": "us_10y"}
        daily = {k: engine.get_transformed(i) for k, i in lines.items()}
        start = max(s.index[0] for s in daily.values())
        return {k: payload(gm.weekly_average(s[s.index >= start]), 4) for k, s in daily.items()}
    attempt("em_borrowing", em_borrowing)

    def em_dollar():
        series = {"em": engine.get_transformed("em_usd_index"), "inr": engine.get_transformed("usd_inr")}
        for key in EM_FX_PEERS:
            series[key] = engine.get_transformed(key)
        frame = pd.concat(series, axis=1).dropna()
        weekly = pd.DataFrame({col: gm.weekly_average(frame[col]) for col in frame})
        indexed = weekly / weekly.iloc[0] * 100
        names = {"em": "EM dollar index", "inr": "Indian rupee", **{k: v[1] for k, v in EM_FX_PEERS.items()}}
        return {"rows": [{"id": col, "name": names[col], "s": payload(indexed[col], 5)} for col in indexed]}
    attempt("em_dollar", em_dollar)

    def valuations():
        from data.processors.valuations import fetch_damodaran_erp, fetch_shiller
        sh = fetch_shiller()
        erp = fetch_damodaran_erp()["erp"].dropna()
        cape, ecy = sh["cape"].dropna(), sh["excess_cape_yield"].dropna()
        return {"cape": payload(cape, 4), "ecy": payload(ecy, 4), "erp": payload(erp, 4),
                "cape_avg": sig(float(cape.mean()), 4), "ecy_avg": sig(float(ecy.mean()), 4), "erp_avg": sig(float(erp.mean()), 4)}
    attempt("valuations", valuations)

    def country_risk():
        from data.processors.valuations import fetch_country_risk
        risk = fetch_country_risk()
        latest, before = risk["latest"], risk["year_ago"]
        rows = gm._g20_rows(latest["countries"])
        g20 = [{"name": r.label, "erp": sig(r.erp, 4), "crp": sig(r.crp, 4),
                "crp_cds": sig(r.crp_cds, 4) if pd.notna(r.crp_cds) else None,
                "rating": getattr(r, "rating", None) if isinstance(getattr(r, "rating", None), str) else None}
               for r in rows.itertuples()]
        now_r, old_r = latest["regions"], before["regions"]
        countries = latest["countries"]
        regions = []
        for reg in [r for r in now_r.index if r != "Global"]:
            members = countries.loc[countries["region"] == gm.REGION_MEMBERS.get(reg, reg), "erp"].dropna()
            regions.append({"name": reg, "now": sig(now_r[reg], 4), "before": sig(old_r[reg], 4) if reg in old_r.index else None,
                            "members": [{"name": n, "erp": sig(v, 4)} for n, v in members.sort_values().items()]})
        return {"date": latest["date"].strftime("%Y-%m-%d"), "before_date": before["date"].strftime("%Y-%m-%d"),
                "mature": sig(latest["mature"], 4), "g20": g20, "regions": regions,
                "global_now": sig(now_r.get("Global"), 4) if "Global" in now_r.index else None, "cap": gm.ERP_AXIS_CAP}
    attempt("country_risk", country_risk)

    def oecd_cli():
        cli = fetch_oecd("OECD.SDD.STES,DSD_STES@DF_CLI,4.1", f"{'+'.join(sorted(OECD_CLI_COUNTRIES))}.M.LI...AA...H", "2023-01")
        rows = []
        for area, name in OECD_CLI_COUNTRIES.items():
            s = cli.get(area)
            if s is None or s.dropna().empty:
                continue
            s = s.dropna()
            rows.append({"code": area, "name": name, "level": sig(float(s.iloc[-1]), 5), "phase": gm.cli_phase(s, months=3),
                         "period": pd.Timestamp(s.index[-1]).strftime("%Y-%m"), "s": months_payload(s, 5)})
        missing = [n for a, n in OECD_CLI_COUNTRIES.items() if a not in {r["code"] for r in rows}]
        if missing:
            problems.append(f"oecd_cli: no data for {', '.join(missing)}")
        return {"rows": rows}
    attempt("oecd_cli", oecd_cli)


# Economies in the real-rates table: {BIS area: (OECD code, name)}. Argentina, Russia and Saudi Arabia are
# the G20 members left out: the first two lack a current policy rate or CPI, and the riyal is pegged.
REAL_RATE_AREAS = {
    "US": ("USA", "United States"), "XM": ("EA", "Euro area"), "GB": ("GBR", "United Kingdom"), "JP": ("JPN", "Japan"),
    "CA": ("CAN", "Canada"), "AU": ("AUS", "Australia"), "CH": ("CHE", "Switzerland"), "SE": ("SWE", "Sweden"),
    "NO": ("NOR", "Norway"), "PL": ("POL", "Poland"), "CN": ("CHN", "China"), "IN": ("IND", "India"),
    "KR": ("KOR", "South Korea"), "ID": ("IDN", "Indonesia"), "BR": ("BRA", "Brazil"), "MX": ("MEX", "Mexico"),
    "ZA": ("ZAF", "South Africa"), "TR": ("TUR", "Türkiye")}
SNAPSHOT_BANKS = {"US": "fed", "XM": "ecb", "GB": "boe", "JP": "boj"}      # announced moves the BIS has yet to post
SCOREBOARD_CPI = {"EA": "EA", "GBR": "UK", "JPN": "JP", "IND": "IN", "CHN": "CN"}
REAL_RATE_STALE_DAYS = 75          # a policy rate last reported longer ago than this is left out


def real_rates(snap: dict) -> dict:
    """Policy rate less the latest year-on-year CPI inflation, now and a year earlier, for each economy.

    Policy rates are the BIS's daily series (the middle of the Fed's target range), carried to today with
    the moves the banks have announced since the BIS last posted. China is the exception: the BIS reports
    its loan prime rate, so the row uses the PBoC's overnight reverse repo rate from the snapshot and has
    no year-ago comparison, because the PBoC changed its operating rate in between. Inflation is the latest
    month published by the OECD or, where that is newer, by the national source the snapshot already reads.
    """
    from data.paths import RBI_SENTINEL_DB
    from data.processors.world_snapshot import extend_series, fetch_bis_policy, read_rbi_repo_history
    today = pd.Timestamp.today().normalize()
    bis = fetch_bis_policy((today - pd.DateOffset(years=2)).strftime("%Y-%m-%d"))
    banks = {b["id"]: b for b in snap["central_banks"]}
    cells = {r["country"]: (r.get("cells") or {}).get("cpi_yoy") or {} for r in snap["scoreboard"]}
    inflation = {r["code"]: dict(zip(r["m"], r["v"])) for r in data["inflation_breadth"]["rows"]}
    if data.get("us_inflation"):
        u = data["us_inflation"]
        inflation["USA"] = {**inflation.get("USA", {}), **{m: v for m, v in zip(u["months"], u["headline"]) if v is not None}}
    for code, cc in SCOREBOARD_CPI.items():
        x = cells.get(cc, {})
        if x.get("value") is not None and x.get("status") == "ok" and not x.get("manual"):
            inflation.setdefault(code, {}).setdefault(x["period"], x["value"])

    rows, left_out = [], []
    for area, (code, name) in REAL_RATE_AREAS.items():
        cpi = inflation.get(code) or {}
        if not cpi:
            left_out.append(f"{name} (no inflation)")
            continue
        month = max(cpi)
        before = f"{int(month[:4]) - 1}{month[4:]}"
        if area == "CN":
            b = banks.get("pboc") or {}
            if b.get("rate") is None:
                left_out.append(f"{name} (no policy rate)")
                continue
            rate, as_of, old, what = float(b["rate"]), b["as_of"], None, "Overnight reverse repo rate"
        else:
            s = bis.get(area)
            if s is None or s.dropna().empty:
                left_out.append(f"{name} (no policy rate)")
                continue
            s = s.dropna().sort_index()
            if area == "IN":
                s = extend_series(s, read_rbi_repo_history(RBI_SENTINEL_DB).sort_index().astype(float))
            elif area in SNAPSHOT_BANKS:
                mv = (banks.get(SNAPSHOT_BANKS[area]) or {}).get("last_move")
                if mv and pd.Timestamp(mv["date"]) > s.index[-1]:
                    s = pd.concat([s, pd.Series([float(s.iloc[-1]) + mv["bps"] / 100], index=[pd.Timestamp(mv["date"])])])
            if (today - s.index[-1]).days > REAL_RATE_STALE_DAYS:
                left_out.append(f"{name} (policy rate last reported {s.index[-1]:%Y-%m-%d})")
                continue
            year_ago = s[s.index <= today - pd.DateOffset(years=1)]
            rate, as_of, what = float(s.iloc[-1]), s.index[-1].strftime("%Y-%m-%d"), None
            old = float(year_ago.iloc[-1]) if len(year_ago) else None
        real = rate - cpi[month]
        prior = old - cpi[before] if old is not None and before in cpi else None
        rows.append({"code": code, "name": name, "rate": sig(rate, 5), "as_of": as_of, "what": what,
                     "rate_1y": sig(old, 5), "cpi": sig(cpi[month], 4), "month": month, "cpi_1y": sig(cpi.get(before), 4),
                     "real": round(real, 2), "real_1y": None if prior is None else round(prior, 2),
                     "chg": None if prior is None else round(real - prior, 2) + 0.0})
    if len(rows) < 12:
        raise ValueError(f"only {len(rows)} economies have a policy rate and inflation")
    if left_out:
        problems.append("real_rates: no row for " + "; ".join(left_out))
    return {"rows": sorted(rows, key=lambda r: -r["real"]), "source": "BIS central bank policy rates; RBI; PBoC; OECD, Eurostat and BLS consumer prices"}


def main() -> None:
    folder = latest_dir(ROOT / "assets" / "macro")
    snap = json.loads((folder / "world_snapshot.json").read_text())
    data["edition"] = {"month": folder.name, "snapshot_generated": snap.get("generated_at"),
                       "exported": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    from_snapshot(snap)
    from_fetchers()
    attempt("real_rates", lambda: real_rates(snap))
    data["problems"] = problems
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB), World edition {folder.name}")
    for p in problems:
        print("  left out:", p)


if __name__ == "__main__":
    main()
