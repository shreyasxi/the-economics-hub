"""The 10-year yield and Treasury bill yields by week, from the RBI's Weekly Statistical Supplement.

The DBIE workbook holds the long history but is downloaded by hand. The supplement's
"Ratios and Rates" table carries the same series (FBIL's 10-year par yield and the
primary-auction bill yields, two decimals) and appears every Friday for the week
before. The rows live in india_macro.db, in india_weekly_rates, beside the other
India series; readers use them only for weeks the workbook does not have yet.

Run: python -m data.fetchers.rbi_weekly_rates
"""
from __future__ import annotations

from datetime import timedelta
import argparse
import logging
import re
import sqlite3
from pathlib import Path

from data.fetchers.rbi_external import (
    BASE, OfficialClient, discover_wss_releases, leaf_tables, links_matching, now,
    parse_date, publication_date, soup_for, table_grid,
)
from data.paths import INDIA_DB

log = logging.getLogger(__name__)

SERIES = {
    "repo": "Policy Repo Rate",
    "tbill_91d": "91-Day Treasury Bill (Primary) Yield",
    "tbill_182d": "182-Day Treasury Bill (Primary) Yield",
    "tbill_364d": "364-Day Treasury Bill (Primary) Yield",
    "gsec_10y": "10-Year G-Sec Par Yield (FBIL)",
}
COLUMNS = ["week_ending", *SERIES, "release_date", "source_url", "fetched_at"]
SCHEMA = """CREATE TABLE IF NOT EXISTS india_weekly_rates (
 week_ending TEXT PRIMARY KEY, repo REAL NOT NULL, tbill_91d REAL, tbill_182d REAL,
 tbill_364d REAL, gsec_10y REAL, release_date TEXT NOT NULL, source_url TEXT NOT NULL,
 fetched_at TEXT NOT NULL
)"""


class WeeklyRatesError(ValueError):
    """The RBI table or a value in it failed the contract."""


def _rate(cell: str) -> float | None:
    if cell.strip() in {"..", "-", ""}:      # no auction, or no benchmark, that week
        return None
    if not re.fullmatch(r"\d+\.\d+", cell.strip()) or not 0 < float(cell) < 30:
        raise WeeklyRatesError(f"Implausible rate: {cell!r}")
    return float(cell)


def parse_rates(html, source_url: str) -> list[dict]:
    soup = soup_for(html)
    release = publication_date(soup)
    grids = [g for g in (table_grid(t) for t in leaf_tables(soup))
             if any(row[0] == "Item/Week Ended" for row in g)]
    if len(grids) != 1 or not any("Per cent" in cell for cell in grids[0][0]):
        raise WeeklyRatesError("Ratios and Rates table is missing, ambiguous or in another unit")
    grid = grids[0]
    start = next(i for i, row in enumerate(grid) if row[0] == "Item/Week Ended")
    years, days = grid[start], grid[start + 1]
    weeks = [parse_date(f"{day}, {year}") for day, year in zip(days[1:], years[1:])]
    # The first column is the same week a year earlier; the rest run up to the latest.
    recent = weeks[1:]
    if (len(recent) < 4 or any(b - a != timedelta(days=7) for a, b in zip(recent, recent[1:]))
            or not recent[-1] <= release <= recent[-1] + timedelta(days=14)):
        raise WeeklyRatesError(f"Unexpected weeks in Ratios and Rates: {weeks}")
    found = {}
    for key, label in SERIES.items():
        rows = [row for row in grid[start + 2:] if row[0] == label]
        if len(rows) != 1:
            raise WeeklyRatesError(f"Row missing or repeated in Ratios and Rates: {label}")
        found[key] = [_rate(cell) for cell in rows[0][1:]]
    if any(v is None for v in found["repo"]):
        raise WeeklyRatesError("The policy repo rate is blank")
    return [dict(week_ending=week.isoformat(), **{k: v[i + 1] for k, v in found.items()},
                 release_date=release.isoformat(), source_url=source_url, fetched_at=now())
            for i, week in enumerate(recent)]


def collect(client: OfficialClient, weeks: int = 8) -> list[dict]:
    rows: dict[str, dict] = {}
    for issue in discover_wss_releases(client.get(BASE + "BS_viewWssExtract.aspx"), weeks):
        links = links_matching(client.get(issue), r"^Ratios and Rates$")
        if len(links) != 1:
            raise WeeklyRatesError(f"Ratios and Rates link is missing or ambiguous: {issue}")
        for row in parse_rates(client.get(links[0]), links[0]):
            old = rows.get(row["week_ending"])
            if old is None or row["release_date"] >= old["release_date"]:
                rows[row["week_ending"]] = row
    return [rows[k] for k in sorted(rows)]


def refresh(db: str | Path = INDIA_DB, client: OfficialClient | None = None, weeks: int = 8) -> list[dict]:
    rows = collect(client or OfficialClient(), weeks)
    fields = ", ".join(COLUMNS)
    conn = sqlite3.connect(db)
    try:
        with conn:
            conn.execute(SCHEMA)
            conn.executemany(
                f"INSERT INTO india_weekly_rates ({fields}) VALUES ({', '.join('?' * len(COLUMNS))}) "
                "ON CONFLICT(week_ending) DO UPDATE SET "
                + ", ".join(f"{c}=excluded.{c}" for c in COLUMNS[1:])
                + " WHERE excluded.release_date >= india_weekly_rates.release_date",
                [[row[c] for c in COLUMNS] for row in rows])
    finally:
        conn.close()
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--weeks", type=int, default=8, help="weekly issues to read")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    rows = refresh(weeks=args.weeks)
    print(f"Saved {len(rows)} weeks of RBI rates, to {rows[-1]['week_ending']}")


if __name__ == "__main__":
    main()
