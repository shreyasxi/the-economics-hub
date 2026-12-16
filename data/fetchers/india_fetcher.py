"""
data/fetchers/india_fetcher.py

India Macro Data Fetcher — ETL pipeline with official-source reserves.
Writes monthly data into data/stores/india/india_macro.db; WSS reserves use a canonical CSV.

Sources:
  1. MoSPI / NSO      — quarterly GVA; CPI is updated separately before generation
     FRED helper is diagnostic only and is never called by run_append
  2. jugaad-data       — RBI repo rate (diagnostic); weekly FPI flows from NSE
  3. RBI DBIE Excel    — "50 Macroeconomic Indicators.xlsx" (manual drop required)
                         Parsed from: Monthly and Fortnightly sheets
                         Covers: historical trade, Bank Credit, Deposits, M3
     Commerce trade:   newest monthly merchandise exports/imports are discovered
                         from the Ministry's official release page and PDF. The
                         checked-in release archive fills DBIE gaps and remains
                         the fallback if live discovery is unavailable.
  4. RBI WSS           — automated weekly Total Reserves, US$ million
                         Stored in data/stores/india/rbi_wss_reserves.csv; preserves DBIE history
                         only after verifying at least five WSS overlaps.
     General IIP is updated separately by mospi_iip on the official 2022–23 base.

Usage:
  python data/fetchers/india_fetcher.py --append    # fetch latest, upsert to DB
  python data/fetchers/india_fetcher.py --seed      # one-time CSV → SQLite migration
  python data/fetchers/india_fetcher.py --dry-run   # print what would be fetched

DBIE EXCEL — MANUAL DROP REQUIRED FOR ITS SERIES:
  The RBI DBIE portal (https://data.rbi.org.in/DBIE/#/dbie/ind1) uses a stateful
  WAF that blocks automated downloads.  Download the file manually (clicking the
  link above), place it at:
      data/50 Macroeconomic Indicators.xlsx
  then run --append to parse and upsert.  If the file is missing, DBIE parsing
  is skipped gracefully — existing DB data is preserved. GitHub Actions reads
  only the workbook version committed to the workflow branch; a local edit is
  not available to the hosted run until it is committed and pushed.
"""

import argparse
import calendar
import json
import logging
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd

# ── Project path setup ────────────────────────────────────────────────────────
_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(_ROOT))

from data.processors.india_db_manager import (
    DB_PATH,
    init_db,
    seed_from_csv,
    upsert_monthly,
    upsert_weekly,
    get_latest_monthly_date,
    get_latest_weekly_date,
)

log = logging.getLogger("india.fetcher")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════

# Local DBIE Excel — update manually by downloading from:
# https://data.rbi.org.in/DBIE/#/dbie/ind1
from data.paths import DBIE_WORKBOOK, INDIA_TRADE_RELEASES, RBI_SENTINEL_DB, INDIA_MANUAL_CSV

DBIE_EXCEL_LOCAL = DBIE_WORKBOOK
TRADE_RELEASES_LOCAL = INDIA_TRADE_RELEASES

# FRED series IDs for India CPI (OECD-sourced, ~6-week lag)
FRED_SERIES = {
    "india_cpi_yoy":      "CPALTT01INM657N",   # CPI All Items India
    "india_food_cpi_yoy": "CPALFD01INM661N",   # Food & Non-Alcoholic Beverages India
    "india_core_cpi_yoy": "CPGRLE01INM657N",   # Core CPI ex-food & energy India
}

# Path to the rbi_sentinel DB for repo rate fallback
SENTINEL_DB = RBI_SENTINEL_DB

# Path to legacy CSV for --seed
DEFAULT_CSV = INDIA_MANUAL_CSV

# Column layout of the DBIE Excel (0-indexed, header row = row index 3)
# IIP deliberately stays out of the RBI map. The separate mospi_iip updater
# supplies canonical General / 2022–23-base published growth. --iip is an
# explicitly enabled emergency fallback, never a silent official overwrite.
_MONTHLY_COLS = {
    "period":     1,
    "net_portfolio": 13,  # Net Portfolio Investment (USD Million) — the monthly FPI chart
    "exports":    17,   # Foreign Trade Exports Total (USD Million)
    "imports":    18,   # Foreign Trade Imports Total (USD Million)
    "trade_bal":  19,   # Foreign Trade Balance Total (USD Million, negative = deficit)
}

_FORTNIGHTLY_COLS = {
    "period":    1,
    "deposits":  4,    # Aggregate Deposits of SCBs (₹ Crore)
    "credit":    5,    # Bank Credit to Commercial Sector (₹ Crore)
    "m3":        11,   # Broad Money M3 (₹ Crore)
}

_WEEKLY_COLS = {
    "period":         1,
    "forex_reserves": 17,   # Foreign Exchange Reserves (USD Million)
}

# Approximate INR/USD rate used to convert FPI flows from ₹ Crore → USD bn.
# This is intentionally a rough conversion constant — FPI flow direction and
# magnitude matter more than precision here.  Update annually if needed.
_INR_USD_RATE = 84.0


# ═══════════════════════════════════════════════════════════════════════════════
# SOURCE 1: FRED — CPI
# ═══════════════════════════════════════════════════════════════════════════════

def fetch_fred_cpi(fred_api_key: str, dry_run: bool = False) -> dict[str, dict]:
    """
    Fetch all three India CPI series from FRED.
    Returns { "YYYY-MM": { "india_cpi_yoy": float, ... }, ... }
    Bounded to last 36 months to limit upsert scope.
    """
    try:
        from fredapi import Fred
    except ImportError:
        log.error("fredapi not installed. Run: pip install fredapi")
        return {}

    fred = Fred(api_key=fred_api_key)
    start = (date.today() - timedelta(days=36 * 31)).strftime("%Y-%m-%d")
    results: dict[str, dict] = {}

    for db_col, series_id in FRED_SERIES.items():
        try:
            raw = fred.get_series(series_id, observation_start=start)
            raw = raw.dropna()
            for dt, val in raw.items():
                month_key = dt.strftime("%Y-%m")
                results.setdefault(month_key, {})
                results[month_key][db_col] = round(float(val), 4)
                results[month_key].setdefault("_sources", {})[db_col] = f"fred_{series_id}"
            log.info("FRED %s (%s): %d observations", db_col, series_id, len(raw))
        except Exception as e:
            log.warning("FRED fetch failed for %s (%s): %s", db_col, series_id, e)

    if dry_run:
        log.info("[dry-run] FRED CPI: %d months would be upserted", len(results))
    return results


# ═══════════════════════════════════════════════════════════════════════════════
# SOURCE 2a: jugaad-data — RBI Repo Rate (diagnostic only)
# ═══════════════════════════════════════════════════════════════════════════════

def fetch_repo_rate_current(dry_run: bool = False) -> Optional[float]:
    """
    Diagnostic fetch of the current RBI repo rate.
    Not written to india_monthly — rate history lives in rbi_sentinel.db.
    Fallback: most recent value from rbi_sentinel.db mpc_meetings table.
    """
    rate = _fetch_via_jugaad()
    if rate is not None:
        log.info("jugaad-data repo rate: %.2f%%", rate)
        return rate

    rate = _fetch_repo_rate_from_sentinel_db()
    if rate is not None:
        log.warning("jugaad-data failed — sentinel DB fallback: repo rate = %.2f%%", rate)
        return rate

    log.error("Both jugaad-data and sentinel DB fallback failed for repo rate.")
    return None


def _fetch_via_jugaad() -> Optional[float]:
    try:
        from jugaad_data.rbi import RBI  # type: ignore
        rates = RBI().current_rates()
        for key in ("Policy Repo Rate", "repo_rate", "Repo Rate"):
            if key in rates:
                # Scraped value includes the '%' sign (e.g. '5.25%').
                # Some range values look like '8.35% - 9.90%' — take only the first number.
                raw = str(rates[key]).split("-")[0].replace("%", "").strip()
                return float(raw)
        log.warning("jugaad-data returned unexpected keys: %s", list(rates.keys()))
        return None
    except Exception as e:
        log.warning("jugaad-data RBI fetch failed: %s", e)
        return None


def _fetch_repo_rate_from_sentinel_db() -> Optional[float]:
    if not SENTINEL_DB.exists():
        return None
    try:
        with sqlite3.connect(SENTINEL_DB) as conn:
            row = conn.execute(
                "SELECT repo_rate_pct FROM mpc_meetings "
                "WHERE repo_rate_pct IS NOT NULL "
                "ORDER BY meeting_date DESC LIMIT 1"
            ).fetchone()
        return float(row[0]) if row else None
    except Exception as e:
        log.error("Sentinel DB repo rate read failed: %s", e)
        return None


# ═══════════════════════════════════════════════════════════════════════════════
# SOURCE 2b: jugaad-data — Latest-Day FPI Flows from NSE
# ═══════════════════════════════════════════════════════════════════════════════

# NSE FII/DII daily snapshot endpoint — returns the current/last trading day only.
# No historical range parameter exists on this endpoint.
_NSE_FIIDII_URL = "https://www.nseindia.com/api/fiidiiTradeReact"

def fetch_weekly_fpi_jugaad(dry_run: bool = False) -> dict[str, dict]:
    """
    Fetch the latest trading day's FII/FPI net cash-market flow from NSE.

    Uses jugaad-data's NSELive session (which already carries the correct NSE
    cookies and headers) to hit the /api/fiidiiTradeReact endpoint.

    The endpoint returns only the current/last trading day — there is no
    historical range.  Each weekly pipeline run upserts one entry:
        week_ending = the trading date embedded in the response
        fpi_net_flows_usd_bn = net FII/FPI cash flow (₹ Crore → USD bn)

    Conversion: ₹ Crore → USD bn = inr_crore × 10⁷ INR / (INR_USD × 10⁹)
                                  = inr_crore / (INR_USD × 100)

    Entirely wrapped in try/except — NSE changes must not crash the pipeline.
    Returns { "YYYY-MM-DD": { "fpi_net_flows_usd_bn": float } }
    """
    try:
        from jugaad_data.nse import NSELive  # type: ignore

        nse = NSELive()
        resp = nse.s.get(_NSE_FIIDII_URL, timeout=15)
        resp.raise_for_status()
        records = resp.json()

        # Find the FII/FPI record (category label varies: "FII/FPI" or "FII")
        fii_record = next(
            (r for r in records
             if isinstance(r, dict) and "fii" in str(r.get("category", "")).lower()),
            None,
        )
        if fii_record is None:
            log.warning("FII/FPI record not found in NSE response: %s", records)
            return {}

        # Parse net value — strip commas, cast to float
        net_inr_crore = float(str(fii_record["netValue"]).replace(",", "").strip())

        # Parse trading date from the record ("16-Apr-2026" format)
        trading_date = pd.to_datetime(fii_record["date"], format="%d-%b-%Y")
        date_str = trading_date.strftime("%Y-%m-%d")

        # Convert ₹ Crore → USD bn
        fpi_usd_bn = round(net_inr_crore / (_INR_USD_RATE * 100), 4)

        log.info(
            "NSE FPI snapshot: %s | net ₹%.0f Cr (%.4f USD bn)",
            date_str, net_inr_crore, fpi_usd_bn,
        )
        if dry_run:
            log.info("[dry-run] Would upsert FPI for %s: %.4f USD bn", date_str, fpi_usd_bn)
            return {}

        return {date_str: {"fpi_net_flows_usd_bn": fpi_usd_bn}}

    except Exception as e:
        log.warning("NSE FPI fetch failed (site may have changed): %s", e)
        return {}


_NSE_ALL_INDICES_URL = "https://www.nseindia.com/api/allIndices"

def fetch_nifty_sector_changes(index_names: list[str], *, include_snapshot=False):
    """
    Weekly and one-year % change for NSE sector indices, from NSE's allIndices snapshot.

    Yahoo Finance stopped updating most ^CNX* sector indices after 17 Jul 2026
    (it returns only the live quote, so there is no week-ago close). NSE's own
    feed carries the last value and the closes one week and one year ago for
    every index. These are price indices: the changes leave out dividends.

    Raises if NSE is unreachable or any requested index is missing, so the
    chart is never drawn with a silently shortened sector list.
    Returns { index_name: {"last", "week_ago", "week_ago_date", "change_pct",
                           "year_ago", "year_ago_date", "change_pct_1y"} }
    include_snapshot=True additionally returns the original payload so India
    can validate common observation dates without another network request.
    """
    import requests

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
        "Accept": "application/json",
        "Referer": "https://www.nseindia.com/",
    }
    s = requests.Session()
    s.get("https://www.nseindia.com/", headers=headers, timeout=15)  # sets cookies
    resp = s.get(_NSE_ALL_INDICES_URL, headers=headers, timeout=15)
    resp.raise_for_status()
    snapshot = resp.json()
    rows = {r["index"]: r for r in snapshot["data"]}

    missing = [n for n in index_names
               if n not in rows or not rows[n].get("oneWeekAgoVal") or not rows[n].get("oneYearAgoVal")]
    if missing:
        raise ValueError(f"NSE allIndices has no week-ago or year-ago value for: {', '.join(missing)}")

    out = {}
    for name in index_names:
        r = rows[name]
        last, week_ago, year_ago = float(r["last"]), float(r["oneWeekAgoVal"]), float(r["oneYearAgoVal"])
        out[name] = {
            "last": last,
            "week_ago": week_ago,
            "week_ago_date": r.get("oneWeekAgo"),
            "change_pct": round((last / week_ago - 1) * 100, 2),
            "year_ago": year_ago,
            "year_ago_date": r.get("date365dAgo"),
            "change_pct_1y": round((last / year_ago - 1) * 100, 2),
        }
    return (out, snapshot) if include_snapshot else out

# ═══════════════════════════════════════════════════════════════════════════════
# SOURCE 3: RBI DBIE — Local Excel File (manual drop)
# ═══════════════════════════════════════════════════════════════════════════════

def _yoy_by_date(levels: pd.Series) -> pd.Series:
    """YoY % change of a fortnightly level, each date against the nearest one a year earlier.

    The RBI reported by alternate Fridays until November 2025 and by calendar half-months
    since, so a month's last reading can fall weeks from the same month's a year before.
    Nearest dates reproduce the RBI's own published growth. Where two are equally near, the
    RBI does not use one date twice in a row. Dates with nothing within eight days are left out.
    """
    levels = levels.dropna().sort_index()
    growth, used = {}, None
    for day, level in levels.items():
        gaps = abs(levels.index - (day - pd.DateOffset(years=1)))
        near = [base for base, gap in zip(levels.index, gaps) if gap == gaps.min() and gap <= pd.Timedelta(days=8)]
        base = next((b for b in near if b != used), None) if len(near) > 1 else (near or [None])[0]
        used = base
        if base is not None:
            growth[day] = round((level / levels[base] - 1) * 100, 4)
    return pd.Series(growth, dtype=float)


def _parse_period_monthly(raw: str) -> Optional[str]:
    """Convert 'Mar-2026' or 'Mar-26' → 'YYYY-MM'. Returns None on failure."""
    for fmt in ("%b-%Y", "%b-%y"):
        try:
            return pd.to_datetime(raw, format=fmt).strftime("%Y-%m")
        except Exception:
            continue
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Plausibility bounds
# ─────────────────────────────────────────────────────────────────────────────
# A minimal version of a series contract. These are not forecasts — they are
# the outer edge of what each series can physically do in a month. A value
# outside the bound means the source changed underneath us (a rebasing, a
# column shift, a units change), not that the economy did something dramatic.
#
# This exists because RBI silently re-based the DBIE IIP column in September
# 2026 and the pipeline published a fabricated -8.7% industrial contraction
# without complaint. Anything rejected here is logged loudly and left NULL,
# which shows up as a gap in the chart rather than a false number.
_SANITY_BOUNDS = {
    "india_bank_credit_yoy":      (-10, 40),
    "india_deposit_growth_yoy":   (-10, 40),
    "india_m3_yoy":               (-10, 40),
    "india_iip_yoy":              (-30, 30),
    "india_exports_usd_bn":       (5, 120),
    "india_imports_usd_bn":       (5, 160),
    "india_trade_deficit_usd_bn": (-40, 80),
    "india_cpi_yoy":              (-5, 25),
    "india_fpi_flows":            (-40, 40),
}


def _reject_implausible(month: str, row: dict) -> dict:
    """Drop values outside their contract rather than publishing them."""
    clean = {}
    for key, value in row.items():
        lo_hi = _SANITY_BOUNDS.get(key)
        if lo_hi is not None and isinstance(value, (int, float)):
            lo, hi = lo_hi
            if not (lo <= value <= hi):
                log.error(
                    "REJECTED %s for %s: %.4g is outside %s-%s. The source "
                    "series has probably been re-based or re-ordered — verify "
                    "the workbook column before trusting this run.",
                    key, month, value, lo, hi,
                )
                continue
        clean[key] = value
    return clean


def fetch_dbie_monthly(source: Path) -> dict[str, dict]:
    """
    Parse Monthly sheet: Exports, Imports, Trade Deficit and Net Portfolio
    Investment (the monthly FPI flows chart, USD bn). RBI publishes portfolio
    flows with a lag of about two to three months and revises recent months,
    so every run rewrites them from the latest workbook.
    """
    try:
        df = pd.read_excel(source, sheet_name="Monthly", header=None)
    except Exception as e:
        log.warning("Failed to read Monthly sheet: %s", e)
        return {}

    data = df.iloc[4:].copy()
    data = data[data.iloc[:, _MONTHLY_COLS["period"]].notna()].reset_index(drop=True)
    data["_month"] = data.iloc[:, _MONTHLY_COLS["period"]].astype(str).apply(_parse_period_monthly)
    data = data[data["_month"].notna()].sort_values("_month").reset_index(drop=True)

    def _col(key):
        return pd.to_numeric(data.iloc[:, _MONTHLY_COLS[key]], errors="coerce")

    exports  = (_col("exports")   / 1000).round(4)
    # Guard against RBI moving columns (as happened to IIP in 2026): only read
    # portfolio flows if the header still says so.
    fpi_header = str(df.iloc[3, _MONTHLY_COLS["net_portfolio"]])
    if "portfolio" in fpi_header.lower():
        fpi = (_col("net_portfolio") / 1000).round(4)
    else:
        log.error("REJECTED FPI: Monthly column %d is %r, not Net Portfolio Investment. "
                  "Find the column in the workbook and update _MONTHLY_COLS.",
                  _MONTHLY_COLS["net_portfolio"], fpi_header)
        fpi = None
    imports  = (_col("imports")   / 1000).round(4)
    deficit  = (-_col("trade_bal") / 1000).round(4)

    results: dict[str, dict] = {}
    for i, month in enumerate(data["_month"]):
        row: dict = {}
        if pd.notna(exports.iloc[i]):
            row["india_exports_usd_bn"] = float(exports.iloc[i])
        if pd.notna(imports.iloc[i]):
            row["india_imports_usd_bn"] = float(imports.iloc[i])
        if pd.notna(deficit.iloc[i]):
            row["india_trade_deficit_usd_bn"] = float(deficit.iloc[i])
        if fpi is not None and pd.notna(fpi.iloc[i]):
            row["india_fpi_flows"] = float(fpi.iloc[i])
        if row:
            row["_sources"] = {k: "dbie_excel_monthly" for k in row}
            results[month] = _reject_implausible(month, row)

    log.info("DBIE Monthly sheet: %d months parsed", len(results))
    return results


def fetch_trade_releases(dbie_monthly: dict[str, dict],
                         source: Path = TRADE_RELEASES_LOCAL) -> dict[str, dict]:
    """Supplement missing DBIE trade months with verified Commerce quick estimates.

    The checked-in release file preserves the inputs and publication provenance.
    A complete DBIE pair takes precedence, including subsequent revisions.
    """
    if not source.exists():
        return {}
    results = {}
    for release in json.loads(source.read_text())["releases"]:
        month = release["month"]
        datetime.strptime(month + "-01", "%Y-%m-%d")
        datetime.strptime(release["published_on"], "%Y-%m-%d")
        exports = float(release["exports_usd_bn"])
        imports = float(release["imports_usd_bn"])
        if not (5 <= exports <= 120 and 5 <= imports <= 160):
            raise ValueError(f"Invalid merchandise trade values for {month}")
        source_url = release["source_url"]
        if not (source_url.startswith("https://www.pib.gov.in/")
                or source_url.startswith("https://www.commerce.gov.in/")):
            raise ValueError(f"Expected official PIB or Commerce Ministry source for {month}")
        existing = dbie_monthly.get(month, {})
        if all(existing.get(k) is not None for k in
               ("india_exports_usd_bn", "india_imports_usd_bn")):
            continue
        row = {
            "india_exports_usd_bn": exports,
            "india_imports_usd_bn": imports,
            "india_trade_deficit_usd_bn": round(imports - exports, 4),
        }
        provenance = (f"commerce:pib:quick_estimate:published={release['published_on']}:"
                      f"{release['source_url']}")
        row["_sources"] = {key: provenance for key in row}
        results[month] = row
    log.info("Commerce releases: %d missing DBIE trade months supplemented", len(results))
    return results


def fetch_latest_commerce_trade_release(today: Optional[date] = None,
                                       lookback_months: int = 6) -> Optional[dict]:
    """Discover and parse the newest monthly merchandise trade release on Commerce.

    Drupal's official search page is queried by reference month, newest first.
    The matched node must link to an official PDF with explicit merchandise
    exports/imports and a publication date. Any site, PDF, or format issue is
    returned as ``None`` so the DBIE workbook and checked-in archive remain usable.
    """
    today = today or date.today()
    search_url = "https://www.commerce.gov.in/ministryofcommerce/search/node"
    headers = {"User-Agent": "EconomicsHub/1.0 (India trade data refresh)"}

    # Commerce typically releases the prior month's estimates around the 15th.
    # Continue backwards so early-month workflow runs can still use the latest
    # published observation while retaining its actual reference month.
    candidates = []
    for offset in range(1, max(1, lookback_months) + 1):
        index = today.year * 12 + today.month - 1 - offset
        year, month_index = divmod(index, 12)
        candidates.append((year, month_index + 1))

    try:
        import fitz
        import requests
        from bs4 import BeautifulSoup
        from urllib.parse import urljoin, urlparse

        with requests.Session() as session:
            session.headers.update(headers)
            for year, month_number in candidates:
                month_name = calendar.month_name[month_number]
                period = f"{year:04d}-{month_number:02d}"
                query = f"Monthly Press Release on India's Foreign Trade {month_name} {year}"
                response = session.get(search_url, params={"keys": query}, timeout=(15, 45))
                response.raise_for_status()
                search_soup = BeautifulSoup(response.content, "html.parser")

                title_pattern = re.compile(
                    r"Monthly\s+Press\s+Release\s+on\s+India(?:['’])?s\s+Foreign\s+Trade"
                    r"(?:\s+for)?\s+(?:the\s+month\s+of\s+)?([A-Za-z]+),?\s+(20\d{2})",
                    re.IGNORECASE,
                )
                node_url = None
                for anchor in search_soup.find_all("a", href=True):
                    title = " ".join(anchor.get_text(" ", strip=True).split())
                    match = title_pattern.search(title)
                    if not match:
                        continue
                    try:
                        title_period = (int(match.group(2)),
                                        list(calendar.month_name).index(match.group(1).title()))
                    except (ValueError, IndexError):
                        continue
                    if title_period != (year, month_number):
                        continue
                    candidate_url = urljoin(search_url, anchor["href"])
                    if (urlparse(candidate_url).hostname or "").lower() in {
                            "commerce.gov.in", "www.commerce.gov.in"}:
                        node_url = candidate_url
                        break
                if not node_url:
                    continue

                node_response = session.get(node_url, timeout=(15, 45))
                node_response.raise_for_status()
                node_soup = BeautifulSoup(node_response.content, "html.parser")
                node_text = " ".join(node_soup.get_text(" ", strip=True).split())
                published_match = re.search(
                    r"Date\s+of\s+Press\s+Release\s*(20\d{2}-\d{2}-\d{2})",
                    node_text,
                    re.IGNORECASE,
                )
                if not published_match:
                    raise ValueError(f"publication date missing on {node_url}")
                published_on = date.fromisoformat(published_match.group(1))
                if published_on > today or published_on.strftime("%Y-%m") <= period:
                    raise ValueError(f"invalid Commerce publication date {published_on} for {period}")

                pdf_url = None
                for anchor in node_soup.find_all("a", href=True):
                    candidate_url = urljoin(node_url, anchor["href"])
                    parsed = urlparse(candidate_url)
                    if ((parsed.hostname or "").lower() in {
                            "commerce.gov.in", "www.commerce.gov.in"}
                            and ".pdf" in parsed.path.lower()):
                        pdf_url = candidate_url
                        break
                if not pdf_url:
                    raise ValueError(f"official PDF link missing on {node_url}")

                pdf_response = session.get(pdf_url, timeout=(15, 60))
                pdf_response.raise_for_status()
                with fitz.open(stream=pdf_response.content, filetype="pdf") as document:
                    release_text = "\n".join(page.get_text() for page in document)

                def parse_value(kind: str) -> float:
                    pattern = re.compile(
                        rf"Merchandise\s+{kind}\s+during\s+{re.escape(month_name)}"
                        rf"\s+{year}\s+were\s+US\s*\$\s*([\d,]+(?:\.\d+)?)"
                        rf"\s*(?:Billion|Bn)\b",
                        re.IGNORECASE,
                    )
                    matches = pattern.findall(release_text)
                    if len(matches) != 1:
                        raise ValueError(
                            f"expected one explicit merchandise {kind} figure for {period}, "
                            f"found {len(matches)}"
                        )
                    return float(matches[0].replace(",", ""))

                exports = parse_value("exports")
                imports = parse_value("imports")
                if not (5 <= exports <= 120 and 5 <= imports <= 160):
                    raise ValueError(f"implausible Commerce merchandise values for {period}")

                log.info("Commerce release discovered: %s exports=$%.2fbn imports=$%.2fbn",
                         period, exports, imports)
                return {
                    "month": period,
                    "exports_usd_bn": exports,
                    "imports_usd_bn": imports,
                    "published_on": published_on.isoformat(),
                    "source_url": node_url,
                }
    except Exception as exc:
        log.warning("Automatic Commerce trade discovery failed; using workbook/archive fallback: %s",
                    exc)
        return None

    log.info("No monthly Commerce trade release found in the last %d months", len(candidates))
    return None


def fetch_dbie_fortnightly(source: Path, newer: Optional[list[dict]] = None) -> dict[str, dict]:
    """
    Parse Fortnightly sheet: Bank Credit YoY, Deposit Growth YoY, M3 YoY.
    Takes the last fortnightly reading per calendar month, against the nearest date a year earlier.

    `newer` is the RBI weekly supplement's credit and deposits (rbi_bank_business), used only
    for dates after the workbook's last, and only if the two agree on the dates they share.
    """
    try:
        df = pd.read_excel(source, sheet_name="Fortnightly", header=None)
    except Exception as e:
        log.warning("Failed to read Fortnightly sheet: %s", e)
        return {}

    data = df.iloc[4:]
    days = pd.to_datetime(data.iloc[:, _FORTNIGHTLY_COLS["period"]], errors="coerce")
    data = data[days.notna()]
    days = pd.DatetimeIndex(days[days.notna()])
    results: dict[str, dict] = {}
    for column, name in (("india_bank_credit_yoy", "credit"), ("india_deposit_growth_yoy", "deposits"),
                         ("india_m3_yoy", "m3")):
        levels = pd.Series(pd.to_numeric(data.iloc[:, _FORTNIGHTLY_COLS[name]], errors="coerce").values,
                           index=days).dropna().sort_index()
        origin = {}
        supplement = {pd.Timestamp(r["date"]): r for r in newer or []} if name != "m3" else {}
        shared = [d for d in supplement if d in levels.index]
        # The RBI revises these levels by up to about 0.15% between the two publications.
        off = [d for d in shared if abs(supplement[d][f"{name}_cr"] / levels[d] - 1) > 0.005]
        if off or (supplement and not shared):
            log.error("RBI weekly supplement not used for %s: %s", name,
                      f"differs from the workbook on {off[0].date()}" if off else "no date in common with the workbook")
        else:
            origin = {d: r for d, r in supplement.items() if d > levels.index[-1]}
            levels = pd.concat([levels, pd.Series({d: r[f"{name}_cr"] for d, r in origin.items()}, dtype=float)])
        growth = _yoy_by_date(levels)
        for day, value in growth.groupby(growth.index.strftime("%Y-%m")).tail(1).items():
            row = results.setdefault(day.strftime("%Y-%m"), {"_sources": {}})
            row[column] = float(value)
            row["_sources"][column] = (
                f"rbi_wss:as_of={day:%Y-%m-%d}:published={origin[day]['release_date']}:{origin[day]['source_url']}"
                if day in origin else f"dbie_excel_fortnightly:as_of={day:%Y-%m-%d}")

    results = {month: _reject_implausible(month, results[month]) for month in sorted(results)}
    log.info("DBIE Fortnightly sheet: %d months parsed", len(results))
    return results


def fetch_dbie_weekly(source: Path) -> dict[str, dict]:
    """
    Parse Weekly sheet: Forex Reserves (USD bn) + WoW change.
    Returns { "YYYY-MM-DD": { "forex_reserves_usd_bn": float, "forex_reserves_wow_chg": float } }
    """
    try:
        df = pd.read_excel(source, sheet_name="Weekly", header=None)
    except Exception as e:
        log.warning("Failed to read Weekly sheet: %s", e)
        return {}

    data = df.iloc[4:].copy()
    data = data[data.iloc[:, _WEEKLY_COLS["period"]].notna()].reset_index(drop=True)
    data["_dt"] = pd.to_datetime(data.iloc[:, _WEEKLY_COLS["period"]], errors="coerce")
    data = data[data["_dt"].notna()].copy()
    data["_date_str"] = data["_dt"].dt.strftime("%Y-%m-%d")
    data["_reserves"] = (
        pd.to_numeric(data.iloc[:, _WEEKLY_COLS["forex_reserves"]], errors="coerce") / 1000
    ).round(4)
    data = data.sort_values("_dt").reset_index(drop=True)
    data["_wow"] = data["_reserves"].diff().round(4)

    results: dict[str, dict] = {}
    for _, row in data.iterrows():
        if pd.isna(row["_reserves"]):
            continue
        results[row["_date_str"]] = {
            "forex_reserves_usd_bn": float(row["_reserves"]),
            "forex_reserves_wow_chg": float(row["_wow"]) if pd.notna(row["_wow"]) else None,
        }

    log.info("DBIE Weekly sheet: %d weeks parsed", len(results))
    return results


def fetch_dbie_all(dry_run: bool = False) -> tuple[dict[str, dict], dict[str, dict]]:
    """
    Load local DBIE monthly/fortnightly sheets; reserves are collected via WSS.
    If the file is missing, logs an error and returns empty dicts.

    Returns:
        monthly_data  — { "YYYY-MM":    { column: value, ... } }
        forex_weekly  — empty compatibility return; no DBIE reserves in production
    """
    if not DBIE_EXCEL_LOCAL.exists():
        log.error(
            "DBIE Excel not found at %s. Download manually from "
            "https://data.rbi.org.in/DBIE/#/dbie/ind1 and place it there.",
            DBIE_EXCEL_LOCAL,
        )
        return {}, {}

    monthly_data: dict[str, dict] = {}

    for month, vals in fetch_dbie_monthly(DBIE_EXCEL_LOCAL).items():
        monthly_data.setdefault(month, {}).update(vals)

    from data.fetchers.rbi_bank_business import read_rows as read_bank_business
    for month, vals in fetch_dbie_fortnightly(DBIE_EXCEL_LOCAL, read_bank_business(DB_PATH)).items():
        monthly_data.setdefault(month, {}).update(vals)

    # Legacy parser retained for audits; production reserves come from WSS.
    forex_weekly = {}

    if dry_run:
        log.info("[dry-run] DBIE: %d months would be upserted", len(monthly_data))

    return monthly_data, forex_weekly


# ═══════════════════════════════════════════════════════════════════════════════
# ORCHESTRATOR
# ═══════════════════════════════════════════════════════════════════════════════

def _existing_flags(month: str) -> dict:
    """Stored source_flags for a month, or {} if none."""
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT source_flags FROM india_monthly WHERE month = ?", (month,)).fetchone()
    try:
        return json.loads(row[0]) if row and row[0] else {}
    except (ValueError, TypeError):
        return {}


def run_append(fred_api_key: Optional[str], dry_run: bool = False, *,
               include_gva: bool = True, include_trade_supplement: bool = True,
               include_commerce_discovery: bool = False,
               include_wss: bool = True) -> None:
    """
    Fetch latest data from all sources and upsert into india_macro.db.

      Source 1 (MoSPI)     — quarterly GVA (official catalogue + workbook)
      Source 2a (jugaad)   — repo rate diagnostic (not written to DB)
      Source 2b (jugaad)   — weekly FPI net flows → india_weekly.fpi_net_flows_usd_bn
      Source 3 (DBIE Excel)— historical monthly trade, FPI (net portfolio), credit, M3
      Source 3a (Commerce)— newest official monthly merchandise exports/imports
      Source 4 (RBI WSS)   — weekly forex reserves in canonical CSV; weekly bond and
                             bill yields → india_weekly_rates; bank credit and deposits
                             by fortnight → india_bank_business
    """
    # Quarterly production data is fetched here; chart generation stays offline.
    gva_error = None
    if include_gva:
        from data.fetchers.mospi_gva import fetch as fetch_gva
        try:
            fetch_gva(dry_run=dry_run)
        except Exception as exc:
            gva_error = exc
            log.error('GVA UPDATE FAILED; independent monthly/weekly updates continue: %s',exc)
    else:
        log.warning('GVA refresh skipped because its contract checks failed')
    init_db()

    monthly_data: dict[str, dict] = {}


    # Source 2a: jugaad-data repo rate (diagnostic only)
    fetch_repo_rate_current(dry_run=dry_run)

    # Bank credit and deposits for the fortnights the hand-downloaded DBIE workbook lacks.
    if include_wss and not dry_run:
        from data.fetchers.rbi_bank_business import refresh as refresh_bank_business
        try:
            business = refresh_bank_business()
            log.info("WSS bank business: %d dates, to %s", len(business), business[-1]["date"])
        except Exception as exc:
            log.error("WSS bank business refresh failed; stored dates preserved: %s", exc)

        # Source 3: DBIE Excel
    dbie_monthly, forex_weekly = fetch_dbie_all(dry_run=dry_run)
    for month, vals in dbie_monthly.items():
        monthly_data.setdefault(month, {}).update(vals)
    if include_trade_supplement:
        for month, vals in fetch_trade_releases(dbie_monthly).items():
            row = monthly_data.setdefault(month, {})
            row.setdefault("_sources", {}).update(vals["_sources"])
            row.update({key: value for key, value in vals.items() if key != "_sources"})
    else:
        log.warning('Commerce trade supplement skipped because its contract checks failed')

    if include_commerce_discovery:
        release = fetch_latest_commerce_trade_release()
        if release:
            period = release["month"]
            latest_complete = max(
                (month for month, row in monthly_data.items()
                 if row.get("india_exports_usd_bn") is not None
                 and row.get("india_imports_usd_bn") is not None),
                default=None,
            )
            if latest_complete and period < latest_complete:
                log.warning("Commerce release %s is older than the latest complete trade data %s; "
                            "keeping the newer workbook/archive observation",
                            period, latest_complete)
            else:
                exports = release["exports_usd_bn"]
                imports = release["imports_usd_bn"]
                provenance = (
                    f"commerce:ministry:monthly_press_release:published={release['published_on']}:"
                    f"{release['source_url']}"
                )
                row = monthly_data.setdefault(period, {})
                row.update({
                    "india_exports_usd_bn": exports,
                    "india_imports_usd_bn": imports,
                    "india_trade_deficit_usd_bn": round(imports - exports, 4),
                })
                row.setdefault("_sources", {}).update({
                    key: provenance for key in (
                        "india_exports_usd_bn", "india_imports_usd_bn",
                        "india_trade_deficit_usd_bn",
                    )
                })
                log.info("Commerce monthly release applied to %s", period)

    # ── Write monthly data ────────────────────────────────────────────────────
    if not dry_run:
        for month, row in monthly_data.items():
            # Merge provenance: keep flags for hand-entered columns (PMI, CPI, IIP…)
            source_flags = _existing_flags(month)
            source_flags.update(row.get("_sources", {}))
            clean_row = {k: v for k, v in row.items() if not k.startswith("_")}
            clean_row["source_flags"] = json.dumps(source_flags)
            upsert_monthly(month, clean_row)
        log.info("Upserted %d months into india_monthly", len(monthly_data))
    else:
        log.info("[dry-run] Would upsert %d months into india_monthly", len(monthly_data))

    # ── Weekly reserves: official WSS canonical CSV, independent of DBIE ─────
    if include_wss:
        from data.fetchers.rbi_external import refresh_wss
        try:
            reserves = refresh_wss(dry_run=dry_run)
            log.info("WSS reserves: %d canonical weekly observations", len(reserves))
        except Exception as exc:
            log.error("WSS refresh failed; canonical stored reserves preserved: %s", exc)
        # Weekly bond and bill yields for the weeks the hand-downloaded DBIE workbook lacks.
        if not dry_run:
            from data.fetchers.rbi_weekly_rates import refresh as refresh_rates
            try:
                rates = refresh_rates()
                log.info("WSS rates: %d weeks, to %s", len(rates), rates[-1]["week_ending"])
            except Exception as exc:
                log.error("WSS rates refresh failed; stored weeks preserved: %s", exc)
    else:
        log.warning('RBI WSS refresh skipped because external-source contract checks failed')

    # ── Summary ───────────────────────────────────────────────────────────────
    if not dry_run:
        log.info("DB state: latest monthly=%s, latest weekly=%s",
                 get_latest_monthly_date(), get_latest_weekly_date())
    else:
        log.info("[dry-run] Complete — no DB changes made")
    if gva_error:
        raise RuntimeError('GVA update failed; GVA chart must be omitted') from gva_error


def run_seed(csv_path: Path = DEFAULT_CSV) -> None:
    """One-time migration: india_manual.csv → india_monthly table."""
    init_db()
    count = seed_from_csv(csv_path)
    log.info("Seeded %d months from %s", count, csv_path.name)
    log.info("Latest month in DB: %s", get_latest_monthly_date())


# ═══════════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="India Macro Data Fetcher — populates data/stores/india/india_macro.db"
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--append",  action="store_true",
                      help="Fetch latest data from all sources and upsert into DB")
    mode.add_argument("--seed",    action="store_true",
                      help="One-time migration: india_manual.csv → india_macro.db")
    mode.add_argument("--dry-run", action="store_true",
                      help="Fetch data but make no DB changes (logging only)")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV,
                        help="Path to india_manual.csv for --seed")
    parser.add_argument("--skip-gva", action="store_true",
                        help="Skip only the official GVA refresh; continue independent sources")
    parser.add_argument("--skip-trade-supplement", action="store_true",
                        help="Skip the checked-in Commerce release archive; continue DBIE updates")
    parser.add_argument("--skip-commerce-discovery", action="store_true",
                        help="Skip live Commerce release discovery; continue DBIE/archive updates")
    parser.add_argument("--skip-wss", action="store_true",
                        help="Skip only the RBI WSS refresh; continue independent sources")
    args = parser.parse_args()

    import os
    fred_api_key = os.environ.get("FRED_API_KEY")

    if args.seed:
        run_seed(args.csv)
    elif args.append:
        run_append(
            fred_api_key,
            dry_run=False,
            include_gva=not (args.skip_gva or os.environ.get("INDIA_FETCH_SKIP_GVA") == "true"),
            include_trade_supplement=not (
                args.skip_trade_supplement
                or os.environ.get("INDIA_FETCH_SKIP_TRADE_SUPPLEMENT") == "true"
            ),
            include_commerce_discovery=not (
                args.skip_commerce_discovery
                or os.environ.get("INDIA_FETCH_SKIP_COMMERCE_DISCOVERY") == "true"
            ),
            include_wss=not (args.skip_wss or os.environ.get("INDIA_FETCH_SKIP_WSS") == "true"),
        )
    elif args.dry_run:
        run_append(
            fred_api_key,
            dry_run=True,
            include_gva=not (args.skip_gva or os.environ.get("INDIA_FETCH_SKIP_GVA") == "true"),
            include_trade_supplement=not (
                args.skip_trade_supplement
                or os.environ.get("INDIA_FETCH_SKIP_TRADE_SUPPLEMENT") == "true"
            ),
            include_commerce_discovery=not (
                args.skip_commerce_discovery
                or os.environ.get("INDIA_FETCH_SKIP_COMMERCE_DISCOVERY") == "true"
            ),
            include_wss=not (args.skip_wss or os.environ.get("INDIA_FETCH_SKIP_WSS") == "true"),
        )


if __name__ == "__main__":
    main()
