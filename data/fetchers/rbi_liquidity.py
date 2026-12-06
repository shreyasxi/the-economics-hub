"""RBI WSS daily liquidity operations.

The collector retains the official daily facility observations and the RBI's
reported net injection/absorption figure. It does not infer missing values or
replace the net series with a calculated total.

Run: python -m data.fetchers.rbi_liquidity
"""
from __future__ import annotations

import argparse
import csv
import logging
import math
import os
import re
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from data.fetchers.rbi_external import (
    BASE, ExternalDataError, OfficialClient, discover_wss_releases, leaf_tables,
    links_matching, norm, number, official_url, parse_date, publication_date,
    soup_for, table_grid,
)
from data.paths import RBI_LIQUIDITY_OPERATIONS_CSV

DEFAULT_PATH = RBI_LIQUIDITY_OPERATIONS_CSV
TABLE_COLUMNS = [
    "date", "variable_rate_repo_cr", "variable_rate_reverse_repo_cr",
    "msf_cr", "sdf_cr", "net_injection_cr", "release_date", "source_url",
    "fetched_at",
]
LIQUIDITY_TABLE_URL = BASE + "BS_viewWssExtract.aspx"
MAX_ABS_CRORE = 50_000_000
log = logging.getLogger(__name__)
HISTORICAL_FALLBACKS = ({
    "issue_date": date(2026, 5, 15),
    "start": date(2026, 5, 4),
    "end": date(2026, 5, 10),
    "url": "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=62744",
},)
_WSS_DATE_PATTERN = re.compile(
    r"(?:\d{1,2}-[A-Za-z]{3,9}-\d{2,4}|[A-Za-z]{3,9}\.?\s+\d{1,2},\s+\d{4})$"
)


class LiquidityDataError(ValueError):
    """An RBI WSS page or stored observation failed validation."""


def _wss_date(value: str) -> date:
    value = norm(value)
    for fmt in ("%d-%b-%y", "%d-%B-%y", "%d-%b-%Y", "%d-%B-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    try:
        return parse_date(value)
    except ExternalDataError:
        pass
    raise LiquidityDataError(f"Unrecognised RBI liquidity observation date: {value!r}")


def _header_map(grid: list[list[str]]) -> dict[str, int]:
    """Resolve named WSS columns from the table's multi-row headings."""
    first_data = next((i for i, row in enumerate(grid)
                       if row and _WSS_DATE_PATTERN.fullmatch(row[0].strip())), None)
    if first_data is None:
        raise LiquidityDataError("WSS Liquidity Operations table has no dated rows")
    headers = grid[:first_data]
    width = max(map(len, headers), default=0)
    labels = []
    for col in range(width):
        labels.append([norm(row[col]) for row in headers
                       if col < len(row) and norm(row[col])])

    patterns = {
        "date": re.compile(r"\bdate\b", re.I),
        "variable_rate_repo_cr": re.compile(r"^variable rate repo$", re.I),
        "variable_rate_reverse_repo_cr": re.compile(r"^variable rate reverse repo$", re.I),
        "msf_cr": re.compile(r"^msf$|marginal standing facility", re.I),
        "sdf_cr": re.compile(r"^sdf$|standing deposit facility", re.I),
        "net_injection_cr": re.compile(r"net injection\s*\(\s*\+\s*\)\s*/?\s*absorption\s*\(\s*[−-]\s*\)", re.I),
    }
    result = {}
    for key, pattern in patterns.items():
        matches = []
        for col, column_labels in enumerate(labels):
            # Exact leaf labels avoid confusing the parent facility names with
            # their subcolumns. The net heading is intentionally matched by its
            # full RBI wording.
            leaf_labels = {label.lower() for label in column_labels}
            label = " ".join(column_labels)
            if key == "date":
                match = "date" in leaf_labels
            elif key in {"msf_cr", "sdf_cr"}:
                match = bool(leaf_labels & ({"msf", "marginal standing facility"} if key == "msf_cr" else {"sdf", "standing deposit facility"}))
            elif key in {"variable_rate_repo_cr", "variable_rate_reverse_repo_cr"}:
                match = "variable rate repo" in leaf_labels or "variable rate reverse repo" in leaf_labels
                match = match and ("variable rate reverse repo" in leaf_labels) == (key == "variable_rate_reverse_repo_cr")
            elif key == "net_injection_cr":
                match = bool(pattern.search(label))
            else:
                match = any(pattern.fullmatch(value.lower()) for value in column_labels)
            if match:
                matches.append(col)
        if len(matches) != 1:
            raise LiquidityDataError(f"WSS column {key} missing or ambiguous")
        result[key] = matches[0]
    return result


def _amount(text: str, *, signed: bool = False) -> float:
    value = norm(text).replace("−", "-")
    if value in {"-", "–", "—", ".."}:
        return 0.0
    try:
        result = number(value)
    except ExternalDataError as exc:
        raise LiquidityDataError(f"Invalid WSS liquidity amount: {text!r}") from exc
    if (not signed and result < 0) or abs(result) > MAX_ABS_CRORE:
        raise LiquidityDataError(f"Implausible WSS liquidity amount: {text!r}")
    return result


def parse_liquidity(html: bytes, source_url: str, fetched_at: str | None = None) -> list[dict]:
    """Parse the facility table and retain the net figure reported by RBI."""
    soup = soup_for(html)
    text = soup.get_text(" ", strip=True)
    if not re.search(r"Liquidity Operations by RBI", text, re.I):
        raise LiquidityDataError("Not the RBI WSS Liquidity Operations table")
    if not re.search(r"\(\s*₹\s*Crore\s*\)", text, re.I):
        raise LiquidityDataError("Liquidity Operations unit is not ₹ crore")
    tables = []
    for table in leaf_tables(soup):
        table_text = table.get_text(" ", strip=True)
        if re.search(r"Net Injection\s*\(\s*\+\s*\)\s*/?\s*Absorption\s*\(\s*[−-]\s*\)", table_text, re.I):
            grid = table_grid(table)
            if any(row and _WSS_DATE_PATTERN.fullmatch(row[0].strip()) for row in grid):
                tables.append(grid)
    if len(tables) != 1:
        raise LiquidityDataError("Liquidity Operations daily table missing or ambiguous")

    grid = tables[0]
    columns = _header_map(grid)
    release = publication_date(soup)
    source_url = official_url(source_url)
    fetched = fetched_at or datetime.now(timezone.utc).isoformat()
    rows = []
    for values in grid:
        date_column = columns["date"]
        if len(values) <= date_column or not _WSS_DATE_PATTERN.fullmatch(values[date_column].strip()):
            continue
        if max(columns.values()) >= len(values):
            raise LiquidityDataError("A WSS liquidity observation has incomplete columns")
        observed = _wss_date(values[columns["date"]])
        # RBI's weekly edition commonly appears about five days after the
        # final table observation; the first day of the seven-day table can
        # therefore predate publication by roughly eleven days.
        if observed > release or (release - observed).days > 14:
            raise LiquidityDataError("WSS publication and liquidity observation dates do not align")
        rows.append({
            "date": observed.isoformat(),
            "variable_rate_repo_cr": _amount(values[columns["variable_rate_repo_cr"]]),
            "variable_rate_reverse_repo_cr": _amount(values[columns["variable_rate_reverse_repo_cr"]]),
            "msf_cr": _amount(values[columns["msf_cr"]]),
            "sdf_cr": _amount(values[columns["sdf_cr"]]),
            "net_injection_cr": _amount(values[columns["net_injection_cr"]], signed=True),
            "release_date": release.isoformat(),
            "source_url": source_url,
            "fetched_at": fetched,
        })
    if not rows:
        raise LiquidityDataError("No RBI liquidity observations were parsed")
    return validate_rows(rows)


def _fallback_rows(client: OfficialClient, source: dict) -> list[dict]:
    rows = parse_liquidity(client.get(source["url"]), source["url"])
    expected = {(source["start"] + timedelta(days=offset)).isoformat()
                for offset in range((source["end"] - source["start"]).days + 1)}
    actual = {row["date"] for row in rows}
    if actual != expected:
        raise LiquidityDataError("RBI revised WSS fallback does not match its expected reporting week")
    return rows


def validate_rows(rows: list[dict]) -> list[dict]:
    if not rows:
        raise LiquidityDataError("Empty RBI liquidity history")
    seen = set()
    for row in rows:
        try:
            observed = date.fromisoformat(row["date"])
            release = date.fromisoformat(row["release_date"])
            fetched = datetime.fromisoformat(row["fetched_at"])
        except (TypeError, ValueError, KeyError) as exc:
            raise LiquidityDataError("Malformed stored liquidity dates") from exc
        if fetched.tzinfo is None:
            raise LiquidityDataError("Stored fetch time must include a timezone")
        if row["date"] in seen:
            raise LiquidityDataError(f"Duplicate RBI liquidity date: {row['date']}")
        seen.add(row["date"])
        if observed > release or (release - observed).days > 14:
            raise LiquidityDataError("Invalid WSS observation/release date pair")
        if observed > datetime.now(timezone.utc).date():
            raise LiquidityDataError("Future RBI liquidity observation")
        official_url(row["source_url"])
        for key in TABLE_COLUMNS[1:6]:
            value = float(row[key])
            if not math.isfinite(value) or abs(value) > MAX_ABS_CRORE:
                raise LiquidityDataError(f"Invalid stored RBI liquidity field: {key}")
            if key != "net_injection_cr" and value < 0:
                raise LiquidityDataError(f"Negative gross RBI liquidity facility: {key}")
    return sorted(rows, key=lambda row: row["date"])


def read_rows(path: str | Path = DEFAULT_PATH) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != TABLE_COLUMNS:
            raise LiquidityDataError("Stored RBI liquidity columns do not match the data contract")
        return validate_rows(list(reader))


def _write_rows(path: str | Path, rows: list[dict]) -> None:
    path = Path(path)
    checked = validate_rows(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=TABLE_COLUMNS)
            writer.writeheader()
            writer.writerows(checked)
            handle.flush()
            os.fsync(handle.fileno())
        read_rows(temp)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def collect_liquidity(client: OfficialClient, weeks: int) -> list[dict]:
    if not 1 <= weeks <= 104:
        raise LiquidityDataError("WSS liquidity backfill must be between 1 and 104 weeks")
    releases = discover_wss_releases(client.get(LIQUIDITY_TABLE_URL), weeks)
    rows = []
    for index, release_url in enumerate(releases):
        detail = client.get(release_url)
        tables = links_matching(detail, r"^Liquidity Operations by RBI$")
        if not tables:
            try:
                issue_date = datetime.strptime(release_url.rsplit("=", 1)[-1], "%m/%d/%Y").date()
            except ValueError:
                issue_date = None
            fallback = next((item for item in HISTORICAL_FALLBACKS
                             if item["issue_date"] == issue_date), None)
            if fallback:
                rows.extend(_fallback_rows(client, fallback))
            else:
                log.warning("RBI WSS issue %s has no Liquidity Operations table link; leaving its dates unfilled", issue_date)
            continue
        if len(tables) != 1:
            raise LiquidityDataError("RBI WSS Liquidity Operations link is ambiguous")
        rows.extend(parse_liquidity(client.get(tables[0]), tables[0]))
        # A small pause is polite to the official archive during a first-year
        # backfill; routine weekly refreshes visit only eight releases.
        if index < len(releases) - 1:
            time.sleep(0.1)
    by_date = {}
    for row in rows:
        prior = by_date.get(row["date"])
        if prior is None or row["release_date"] >= prior["release_date"]:
            by_date[row["date"]] = row
    return validate_rows(list(by_date.values()))


def refresh(path: str | Path = DEFAULT_PATH, weeks: int | None = None,
            client: OfficialClient | None = None) -> list[dict]:
    client = client or OfficialClient()
    old = read_rows(path)
    if weeks is None:
        # Seed enough weekly WSS issues for a full one-year chart, then refresh
        # a revision-friendly eight-week window on scheduled runs.
        needs_history = not old or (date.today() - date.fromisoformat(old[0]["date"])).days < 350
        weeks = 53 if needs_history else 8
    incoming = collect_liquidity(client, weeks)
    known_dates = {row["date"] for row in old + incoming}
    # Some RBI archive pages omit an individual table link even though its
    # revised WSS extract is available. Recover only named date windows from
    # those official replacement releases, and validate their exact coverage.
    for source in HISTORICAL_FALLBACKS:
        expected = {(source["start"] + timedelta(days=offset)).isoformat()
                    for offset in range((source["end"] - source["start"]).days + 1)}
        if not expected <= known_dates:
            recovered = _fallback_rows(client, source)
            incoming.extend(recovered)
            known_dates.update(row["date"] for row in recovered)
            log.info("Recovered %d daily rows from the RBI revised WSS extract", len(recovered))
    merged = {row["date"]: row for row in old}
    for row in incoming:
        prior = merged.get(row["date"])
        if prior is None or row["release_date"] >= prior["release_date"]:
            merged[row["date"]] = row
    result = validate_rows(list(merged.values()))
    _write_rows(path, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weeks", type=int, help="WSS issues to refresh (default: 53-week seed, then 8-week refresh)")
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH)
    args = parser.parse_args()
    try:
        rows = refresh(args.path, args.weeks)
    except Exception as exc:
        raise SystemExit(f"RBI liquidity refresh failed; existing history preserved: {exc}") from exc
    print(f"RBI liquidity: {len(rows)} daily observations, {rows[0]['date']} through {rows[-1]['date']}")


if __name__ == "__main__":
    main()
