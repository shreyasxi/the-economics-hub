"""Bank credit and deposits by fortnight, from the RBI's Weekly Statistical Supplement.

The DBIE workbook holds the long history but is downloaded by hand. The supplement's
"Scheduled Commercial Banks - Business in India" table has the same levels within two
weeks of each reporting date. The rows live in india_macro.db, in india_bank_business;
readers use them only for dates the workbook does not have yet.

Run: python -m data.fetchers.rbi_bank_business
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

TITLE = r"^Scheduled Commercial Banks\s*-\s*Business in India$"
ITEMS = {"deposits": ("2.1 Aggregate Deposits", "2.1a Growth (Per cent)"),
         "credit": ("7 Bank Credit", "7.1a Growth (Per cent)")}
COLUMNS = ["date", "deposits_cr", "credit_cr", "deposits_yoy_pct", "credit_yoy_pct",
           "release_date", "source_url", "fetched_at"]
SCHEMA = """CREATE TABLE IF NOT EXISTS india_bank_business (
 date TEXT PRIMARY KEY, deposits_cr REAL NOT NULL, credit_cr REAL NOT NULL,
 deposits_yoy_pct REAL NOT NULL, credit_yoy_pct REAL NOT NULL,
 release_date TEXT NOT NULL, source_url TEXT NOT NULL, fetched_at TEXT NOT NULL
)"""


class BankBusinessError(ValueError):
    """The RBI table or a value in it failed the contract."""


def _number(cell: str) -> float:
    if not re.fullmatch(r"-?[\d,]+(?:\.\d+)?", cell.strip()):
        raise BankBusinessError(f"Unreadable value: {cell!r}")
    return float(cell.replace(",", ""))


def parse_business(html, source_url: str) -> dict:
    soup = soup_for(html)
    release = publication_date(soup)
    grids = [g for g in (table_grid(t) for t in leaf_tables(soup))
             if any(row[0] == ITEMS["credit"][0] for row in g)]
    if len(grids) != 1 or "₹ Crore" not in grids[0][0][0]:
        raise BankBusinessError("Bank business table is missing, ambiguous or in another unit")
    grid = grids[0]
    as_on = re.fullmatch(r"Outstanding as on (.+)", grid[1][1])
    if not as_on or grid[2][-1] != "Year-on-Year":
        raise BankBusinessError(f"Bank business columns changed: {grid[1]} {grid[2]}")
    day = parse_date(as_on[1])
    if grid[3][-1] != str(day.year) or not day <= release <= day + timedelta(days=35):
        raise BankBusinessError(f"Bank business dates do not agree: {day}, published {release}")
    row = {"date": day.isoformat()}
    for key, (label, growth_label) in ITEMS.items():
        found = [[r for r in grid if r[0] == name] for name in (label, growth_label)]
        if [len(f) for f in found] != [1, 1]:
            raise BankBusinessError(f"Bank business row missing or repeated: {label}")
        level, change = _number(found[0][0][1]), _number(found[0][0][-1])
        growth = 100 * change / (level - change)
        # The printed growth, to one decimal, confirms the level and the change belong together.
        if level <= 0 or abs(growth - _number(found[1][0][-1])) > 0.051:
            raise BankBusinessError(f"{label}: growth does not match its level")
        row[f"{key}_cr"], row[f"{key}_yoy_pct"] = level, round(growth, 4)
    return dict(row, release_date=release.isoformat(), source_url=source_url, fetched_at=now())


def collect(client: OfficialClient, weeks: int = 8) -> list[dict]:
    rows: dict[str, dict] = {}
    for issue in discover_wss_releases(client.get(BASE + "BS_viewWssExtract.aspx"), weeks):
        links = links_matching(client.get(issue), TITLE)
        if len(links) != 1:
            raise BankBusinessError(f"Bank business link is missing or ambiguous: {issue}")
        row = parse_business(client.get(links[0]), links[0])
        if row["date"] not in rows or row["release_date"] >= rows[row["date"]]["release_date"]:
            rows[row["date"]] = row
    return [rows[k] for k in sorted(rows)]


def refresh(db: str | Path = INDIA_DB, client: OfficialClient | None = None, weeks: int = 8) -> list[dict]:
    rows = collect(client or OfficialClient(), weeks)
    conn = sqlite3.connect(db)
    try:
        with conn:
            conn.execute(SCHEMA)
            conn.executemany(
                f"INSERT INTO india_bank_business ({', '.join(COLUMNS)}) VALUES ({', '.join('?' * len(COLUMNS))}) "
                "ON CONFLICT(date) DO UPDATE SET "
                + ", ".join(f"{c}=excluded.{c}" for c in COLUMNS[1:])
                + " WHERE excluded.release_date >= india_bank_business.release_date",
                [[row[c] for c in COLUMNS] for row in rows])
    finally:
        conn.close()
    return rows


def read_rows(db: str | Path = INDIA_DB) -> list[dict]:
    """Stored dates, oldest first; none if the table has not been collected yet."""
    if not Path(db).exists():
        return []
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='india_bank_business'").fetchone():
            return []
        return [dict(r) for r in conn.execute("SELECT * FROM india_bank_business ORDER BY date")]
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--weeks", type=int, default=8, help="weekly issues to read")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    rows = refresh(weeks=args.weeks)
    print(f"Saved {len(rows)} dates of bank credit and deposits, to {rows[-1]['date']}")


if __name__ == "__main__":
    main()
