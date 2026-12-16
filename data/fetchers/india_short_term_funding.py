"""RBI short-term funding issuance and rate ranges for India.

Source: monthly RBI Bulletin Current Statistics. The collector follows the
Bulletin archive, then reads its official Treasury-bill auction, CD and CP
tables. The stored rows retain the observation date, Bulletin release date,
and source-table URL so later charts can explain their coverage.

The Bulletin runs three to seven weeks behind. Until it catches up, the same
figures are read from the RBI's earlier releases: each week's "Treasury Bills:
Full Auction Result" press release, and the CD and CP tables of the Weekly
Statistical Supplement. A later Bulletin replaces them.

Run:
    python -m data.fetchers.india_short_term_funding --months 28
"""
from __future__ import annotations

import argparse
import csv
from html import escape
from io import BytesIO
import logging
import math
import os
import re
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import pdfplumber
from bs4 import BeautifulSoup

from data.fetchers.rbi_external import (
    BASE as RBI_SCRIPTS, OfficialClient, discover_wss_releases, leaf_tables, links_matching,
    parse_date, publication_date, soup_for, table_grid,
)
from data.paths import INDIA_SHORT_TERM_FUNDING_CSV

BASE = "https://www.rbi.org.in/Scripts/BS_ViewBulletin.aspx"
DEFAULT_PATH = INDIA_SHORT_TERM_FUNDING_CSV
COLUMNS = [
    "date", "instrument", "tenor_days", "gross_issuance_cr", "outstanding_cr",
    "rate_low_pct", "rate_high_pct", "notified_cr", "bids_received_cr",
    "release_date", "source_url", "fetched_at",
]
MONTHS = {name.lower(): index for index, name in enumerate(
    ("", "January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December")
) if name}
SHORT_MONTHS = {name[:3]: value for name, value in MONTHS.items()}
log = logging.getLogger(__name__)


class FundingDataError(ValueError):
    """An RBI source or observation failed the chart's data contract."""


def official_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {
        "rbi.org.in", "www.rbi.org.in", "rbidocs.rbi.org.in",
    }:
        raise FundingDataError(f"Unexpected source host: {url}")
    return url


def number(value: str, *, dash_is_zero: bool = False) -> float | None:
    value = str(value or "").strip().replace(",", "").replace("−", "-")
    if value in {"", "-", "–", "—", ".."}:
        return 0.0 if dash_is_zero else None
    if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value):
        raise FundingDataError(f"Invalid RBI number: {value!r}")
    result = float(value)
    if not math.isfinite(result):
        raise FundingDataError("Non-finite RBI number")
    return result


def _month_number(value: str) -> int:
    token = re.sub(r"\.$", "", value.strip()).lower()
    if token in MONTHS:
        return MONTHS[token]
    if token[:3] in SHORT_MONTHS:
        return SHORT_MONTHS[token[:3]]
    raise FundingDataError(f"Unknown month in RBI table: {value!r}")


def _table_date(value: str, year: int) -> date:
    match = re.fullmatch(r"\s*([A-Za-z]+\.?)\s+(\d{1,2})\s*", value or "")
    if not match:
        raise FundingDataError(f"Invalid RBI table date: {value!r}")
    return date(year, _month_number(match[1]), int(match[2]))


def _header_dates(grid: list[list[str]]) -> dict[int, date]:
    year_row = next((row for row in grid if any(
        re.fullmatch(r"\d{4}", cell.strip()) for cell in row
    )), None)
    date_row = next((row for row in grid if any(
        re.fullmatch(r"[A-Za-z]+\.?\s+\d{1,2}", cell.strip())
        for cell in row[1:]
    )), None)
    if year_row is None or date_row is None or len(year_row) != len(date_row):
        raise FundingDataError("RBI CD/CP table has no usable year/date header")
    dates = {}
    current_year = None
    for column in range(1, len(date_row)):
        year = year_row[column].strip()
        if re.fullmatch(r"\d{4}", year):
            current_year = int(year)
        if current_year is None or not date_row[column].strip():
            continue
        dates[column] = _table_date(date_row[column], current_year)
    if not dates:
        raise FundingDataError("RBI CD/CP table header produced no observation dates")
    return dates


def _rate_range(value: str) -> tuple[float | None, float | None]:
    value = str(value or "").strip().replace("–", "-").replace("−", "-")
    if value in {"", "-", "—", ".."}:
        return None, None
    values = re.findall(r"\d+(?:\.\d+)?", value)
    if len(values) == 1:
        rate = float(values[0])
        return rate, rate
    if len(values) != 2:
        raise FundingDataError(f"Invalid RBI rate range: {value!r}")
    lower, upper = map(float, values)
    if lower > upper or not 0 < lower <= upper < 30:
        raise FundingDataError(f"Invalid RBI rate range: {value!r}")
    return lower, upper


def _validate_row(row: dict) -> None:
    try:
        observation = date.fromisoformat(row["date"])
        release = date.fromisoformat(row["release_date"])
    except (KeyError, TypeError, ValueError) as exc:
        raise FundingDataError("Invalid observation/release date") from exc
    if observation > release + timedelta(days=45):
        raise FundingDataError("RBI observation is implausibly newer than its release")
    official_url(row["source_url"])
    if row["instrument"] not in {"T-Bill", "CD", "CP"}:
        raise FundingDataError(f"Unexpected instrument: {row['instrument']}")
    if row["instrument"] == "T-Bill" and int(row["tenor_days"] or 0) not in {91, 182, 364}:
        raise FundingDataError("T-bill tenor must be 91, 182 or 364 days")
    for field in ("gross_issuance_cr", "outstanding_cr", "rate_low_pct",
                  "rate_high_pct", "notified_cr", "bids_received_cr"):
        value = row.get(field)
        if value is not None and (not math.isfinite(float(value)) or float(value) < 0):
            raise FundingDataError(f"Invalid {field}: {value!r}")
    low, high = row.get("rate_low_pct"), row.get("rate_high_pct")
    if (low is None) != (high is None) or (low is not None and
            (not 0 < float(low) <= float(high) < 30)):
        raise FundingDataError("Invalid reported rate/yield")
    fetched = datetime.fromisoformat(row["fetched_at"])
    if fetched.tzinfo is None:
        raise FundingDataError("fetched_at must include a timezone")


class RbiClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
            "Accept": "text/html,application/xhtml+xml,*/*",
        })
        response = self.session.get(BASE, timeout=(10, 40))
        response.raise_for_status()
        self.page_url = official_url(response.url)
        self.page = self._html(response.text)

    @staticmethod
    def _html(raw: str) -> BeautifulSoup:
        soup = BeautifulSoup(raw, "html.parser")
        text = soup.get_text(" ", strip=True)
        if len(text) < 5000 or re.search(
            r"captcha|verify you are human|access denied|request rejected|enable JavaScript to view",
            text, re.I,
        ):
            raise FundingDataError("RBI returned an incomplete/challenge page")
        return soup

    def get(self, url: str) -> BeautifulSoup:
        official_url(url)
        time.sleep(.18)
        response = self.session.get(url, timeout=(10, 40))
        response.raise_for_status()
        official_url(response.url)
        if response.content.startswith(b"%PDF-"):
            return _pdf_table_soup(response.content)
        return self._html(response.text)

    def latest_month(self) -> str:
        text = " ".join(self.page.get_text(" ", strip=True).split())
        match = re.search(r"Reserve Bank of India Bulletin\s*-\s*([A-Za-z]+)\s+(\d{4})", text)
        if not match:
            raise FundingDataError("Could not identify the latest RBI Bulletin month")
        return f"{int(match[2]):04d}-{_month_number(match[1]):02d}"

    def archive(self, month: str) -> tuple[BeautifulSoup | None, date | None]:
        year, month_number = map(int, month.split("-"))
        form = self.page.find("form", id="form1")
        if form is None:
            raise FundingDataError("RBI Bulletin archive form changed")
        hidden = {
            field.get("name"): field.get("value", "")
            for field in form.select('input[type="hidden"][name]')
        }
        if "__VIEWSTATE" not in hidden:
            raise FundingDataError("RBI Bulletin archive state is missing")
        hidden.update({
            "hdnYear": str(year),
            "hdnMonth": str(month_number),
            "ddlSubSection": "0",
            "UsrFontCntr$btn": "",
        })
        target = urljoin(self.page_url, form.get("action") or BASE)
        time.sleep(.18)
        response = self.session.post(target, data=hidden, timeout=(10, 45))
        response.raise_for_status()
        self.page_url = official_url(response.url)
        self.page = self._html(response.text)
        text = " ".join(self.page.get_text(" ", strip=True).split())
        issue = re.search(r"Reserve Bank of India Bulletin\s*-\s*([A-Za-z]+)\s+(\d{4})", text)
        if not issue or f"{int(issue[2]):04d}-{_month_number(issue[1]):02d}" != month:
            return None, None
        release = re.search(
            r"Date\s*:\s*([A-Za-z]+ \d{1,2}, \d{4})\s*Reserve Bank of India Bulletin",
            text,
        )
        if not release:
            raise FundingDataError(f"Release date absent from RBI Bulletin {month}")
        return self.page, datetime.strptime(release[1], "%b %d, %Y").date()


def _table_link(page: BeautifulSoup, pattern: str) -> str:
    links = []
    # RBI now publishes the Current Statistics tables as PDFs. Their PDF icon
    # links have no text, so identify them by the title in the containing row.
    for row in page.find_all("tr"):
        cells = row.find_all(["td", "th"], recursive=False)
        if not cells:
            continue
        label = " ".join(cells[0].get_text(" ", strip=True).split())
        if not re.fullmatch(pattern, label, re.I):
            continue
        row_links = []
        for anchor in row.select("a[href]"):
            url = official_url(urljoin(BASE, anchor["href"]))
            if (urlparse(url).path.lower().endswith(".pdf")
                    or re.search(r"BS_ViewBulletin\.aspx\?Id=\d+", url, re.I)):
                row_links.append(url)
        table_pages = [url for url in row_links
                       if re.search(r"BS_ViewBulletin\.aspx\?Id=\d+", url, re.I)]
        links.extend(table_pages or [url for url in row_links
                                     if urlparse(url).path.lower().endswith(".pdf")])
    # Preserve compatibility with older Bulletin pages where the link itself
    # carried the table title.
    for anchor in page.select("a[href]"):
        label = " ".join(anchor.get_text(" ", strip=True).split())
        if re.fullmatch(pattern, label, re.I):
            url = official_url(urljoin(BASE, anchor["href"]))
            if (urlparse(url).path.lower().endswith(".pdf")
                    or re.search(r"BS_ViewBulletin\.aspx\?Id=\d+", url, re.I)):
                links.append(url)
    links = list(dict.fromkeys(links))
    if len(links) != 1:
        raise FundingDataError(f"Expected one RBI table link for {pattern!r}; found {len(links)}")
    return links[0]


def _cell_lines(value: str | None) -> list[str]:
    lines = [line.strip() for line in str(value or "").splitlines() if line.strip()]
    return lines or [""]


def _expanded_pdf_row(row: list[str | None]) -> list[list[str]]:
    """Expand PDF cells that stack one value per date into separate rows."""
    cells = [_cell_lines(value) for value in row]
    count = max(map(len, cells), default=1)
    if any(len(values) not in {1, count} for values in cells):
        raise FundingDataError("RBI PDF table has misaligned stacked values")
    return [[values[index] if len(values) > 1 else values[0] for values in cells]
            for index in range(count)]


def _pdf_table_grids(payload: bytes) -> list[list[list[str]]]:
    """Normalize RBI's current-statistics PDF tables for the existing parsers."""
    grids: list[list[list[str]]] = []
    with pdfplumber.open(BytesIO(payload)) as pdf:
        for page in pdf.pages:
            for raw in page.extract_tables() or []:
                if not raw:
                    continue
                flat = " ".join(str(cell or "") for row in raw for cell in row)
                if re.search(r"Date of\s*Auction", flat, re.I):
                    header = [
                        "Date of Auction", "Notified Amount", "Bids Received Number",
                        "Bids Received Competitive", "Bids Received Non-Competitive",
                        "Bids Accepted Number", "Bids Accepted Competitive",
                        "Bids Accepted Non-Competitive", "Total Issue", "Cut-off Price",
                        "Implicit Yield",
                    ]
                    number_row = next((i for i, row in enumerate(raw)
                                       if "1" in _cell_lines(row[1] if len(row) > 1 else "")
                                       and any("10" in _cell_lines(cell) for cell in row)), None)
                    if number_row is None:
                        raise FundingDataError("RBI T-bill PDF column numbers are missing")
                    grid = [header]
                    for source_row in raw[number_row + 1:]:
                        expanded = _expanded_pdf_row(source_row)
                        for values in expanded:
                            if any(value.strip() for value in values):
                                grid.append((values + [""] * len(header))[:len(header)])
                    grids.append(grid)
                    continue

                header_row = next((i for i, row in enumerate(raw)
                                   if row and str(row[0] or "").strip().casefold() == "item"), None)
                data_row = next((row for row in raw if row and re.search(
                    r"Amount Outstanding", str(row[0] or ""), re.I
                )), None)
                if header_row is None or data_row is None:
                    continue
                dates_row = raw[header_row + 1] if header_row + 1 < len(raw) else []
                width = max(len(raw[header_row]), len(dates_row), len(data_row))
                years = ["Item"]
                year = ""
                for value in raw[header_row][1:width]:
                    text = " ".join(str(value or "").split())
                    if re.fullmatch(r"\d{4}", text):
                        year = text
                    years.append(year)
                dates = [""] + [
                    " ".join(str(dates_row[column] or "").split())
                    for column in range(1, width)
                ]
                labels = _cell_lines(data_row[0])
                value_columns = [_cell_lines(data_row[column] if column < len(data_row) else "")
                                 for column in range(1, width)]
                if not labels or any(len(column) != len(labels) for column in value_columns):
                    raise FundingDataError("RBI CD/CP PDF rows do not align with their dates")
                grid = [years[:width], dates[:width]]
                for index, label in enumerate(labels):
                    grid.append([label] + [column[index] for column in value_columns])
                grids.append(grid)
    return grids


def _pdf_table_soup(payload: bytes) -> BeautifulSoup:
    """Expose normalized PDF tables as simple HTML tables to the parsers."""
    markup = "".join(
        "<table>" + "".join(
            "<tr>" + "".join(f"<td>{escape(value)}</td>" for value in row) + "</tr>"
            for row in grid
        ) + "</table>"
        for grid in _pdf_table_grids(payload)
    )
    if not markup:
        raise FundingDataError("RBI PDF contains no recognizable funding tables")
    return BeautifulSoup(markup, "html.parser")


def _fortnight_rows(page: BeautifulSoup, instrument: str, release: date, url: str) -> list[dict]:
    target = "issued during the fortnight" if instrument == "CD" else "reported during the fortnight"
    for table in leaf_tables(page):
        grid = table_grid(table)
        text = " ".join(" ".join(row) for row in grid).lower()
        if target not in text or "rate of interest" not in text or "amount outstanding" not in text:
            continue
        dates = _header_dates(grid)
        issuance_row = next(row for row in grid if target in row[0].lower())
        outstanding_row = next(row for row in grid if "amount outstanding" in row[0].lower())
        rate_row = next(row for row in grid if "rate of interest" in row[0].lower())
        observations = []
        for column, obs_date in dates.items():
            low, high = _rate_range(rate_row[column])
            values = dict(
                date=obs_date.isoformat(), instrument=instrument, tenor_days="",
                gross_issuance_cr=number(issuance_row[column], dash_is_zero=True),
                outstanding_cr=number(outstanding_row[column], dash_is_zero=True),
                rate_low_pct=low, rate_high_pct=high, notified_cr=None,
                bids_received_cr=None, release_date=release.isoformat(),
                source_url=url, fetched_at=datetime.now(timezone.utc).isoformat(),
            )
            _validate_row(values)
            observations.append(values)
        return observations
    raise FundingDataError(f"{instrument} issuance/rate table is missing or changed")


def _auction_rows(page: BeautifulSoup, release: date, url: str) -> list[dict]:
    for table in leaf_tables(page):
        grid = table_grid(table)
        text = " ".join(" ".join(row) for row in grid).lower()
        if "date of auction" not in text or "total issue" not in text or "implicit yield" not in text:
            continue
        tenor = None
        fiscal_year = None
        observations = []
        for row in grid:
            label = row[0].strip()
            tenor_match = re.match(r"(?:(\d{2,3})-day\s+)?treasury bills", label, re.I)
            if tenor_match:
                tenor = int(tenor_match[1]) if tenor_match[1] else None
                continue
            fy = re.fullmatch(r"(\d{4})-(\d{2})", label)
            if fy:
                fiscal_year = int(fy[1])
                continue
            date_match = re.fullmatch(r"[A-Za-z]+\.?\s+\d{1,2}", label)
            if not date_match or tenor is None or fiscal_year is None or len(row) < 11:
                continue
            auction_month = _month_number(re.match(r"([A-Za-z]+)\.?", label)[1])
            auction_year = fiscal_year if auction_month >= 4 else fiscal_year + 1
            obs_date = _table_date(label, auction_year)
            yield_value = number(row[10])
            if yield_value is not None and not 0 < yield_value < 30:
                raise FundingDataError("Implausible T-bill auction yield")
            values = dict(
                date=obs_date.isoformat(), instrument="T-Bill", tenor_days=str(tenor),
                gross_issuance_cr=number(row[8], dash_is_zero=True),
                outstanding_cr=None, rate_low_pct=yield_value, rate_high_pct=yield_value,
                notified_cr=number(row[1], dash_is_zero=True),
                bids_received_cr=(number(row[3], dash_is_zero=True) or 0.0)
                                 + (number(row[4], dash_is_zero=True) or 0.0),
                release_date=release.isoformat(), source_url=url,
                fetched_at=datetime.now(timezone.utc).isoformat(),
            )
            _validate_row(values)
            observations.append(values)
        if observations:
            return observations
    raise FundingDataError("T-bill auction table is missing or changed")


def _amount(value: str) -> float:
    """A press-release amount in ₹ crore; a dash or 'Nil' means nothing was accepted."""
    if re.fullmatch(r"-+|nil\.?", value.strip(), re.I):
        return 0.0
    if not re.fullmatch(r"[\d,]+(?:\.\d+)?", value.strip()):
        raise FundingDataError(f"Unreadable auction amount: {value!r}")
    return float(value.replace(",", ""))


def _auction_result_rows(page: BeautifulSoup, url: str) -> list[dict]:
    """One week's 91, 182 and 364-day auctions, from the RBI's full-result press release.

    The RBI publishes it on the day of the auction. The total issue is the competitive
    and non-competitive bids accepted, as in the Bulletin's auction table.
    """
    release = publication_date(page)
    grids = [table_grid(t) for t in leaf_tables(page) if "Notified Amount" in t.get_text()]
    if len(grids) != 1:
        raise FundingDataError("Auction result table is missing or ambiguous")
    grid = grids[0]
    if not any("₹ crore" in cell for cell in grid[0]):
        raise FundingDataError("Auction result unit changed")
    heads = [row for row in grid if row[0] == "Auction Results"]
    tenors = [(col, m[1]) for col, cell in enumerate(heads[0] if len(heads) == 1 else [])
              if (m := re.fullmatch(r"(\d{2,3})-Day", cell))]
    if not tenors:
        raise FundingDataError("Auction result tenors are missing")

    def row_of(heading: str, label: str) -> list[str]:
        numeral = next((r[0] for r in grid if r[1] == heading), None)
        found = [r for r in grid if r[0] == numeral and r[1].startswith(label)]
        if len(found) != 1:
            raise FundingDataError(f"Auction result row changed: {heading} {label}")
        return found[0]

    notified = row_of("Notified Amount", "Notified Amount")
    bids = row_of("Competitive Bids Received", "(ii) Amount")
    accepted = row_of("Competitive Bids Accepted", "(ii) Amount")
    other = row_of("Non-Competitive Bids Accepted", "(ii) Amount")
    rows = []
    for col, tenor in tenors:
        total = round(_amount(accepted[col]) + _amount(other[col]), 3)
        cut_off = {m[1] for r in grid if (m := re.search(r"YTM:\s*([\d.]+)\s*%", r[col]))}
        if len(cut_off) > 1 or (total and not cut_off):
            raise FundingDataError("Auction cut-off yield is missing or ambiguous")
        rate = float(cut_off.pop()) if cut_off else None
        values = dict(
            date=release.isoformat(), instrument="T-Bill", tenor_days=tenor,
            gross_issuance_cr=total, outstanding_cr=None, rate_low_pct=rate, rate_high_pct=rate,
            notified_cr=_amount(notified[col]), bids_received_cr=_amount(bids[col]),
            release_date=release.isoformat(), source_url=url,
            fetched_at=datetime.now(timezone.utc).isoformat(),
        )
        _validate_row(values)
        rows.append(values)
    return rows


def _supplement_rows(page: BeautifulSoup, instrument: str, url: str) -> list[dict]:
    """The latest two half-months of CDs or CP, from the Weekly Statistical Supplement."""
    release = publication_date(page)
    grids = [table_grid(t) for t in leaf_tables(page) if "Amount Outstanding" in t.get_text()]
    if len(grids) != 1:
        raise FundingDataError(f"WSS {instrument} table is missing or ambiguous")
    head, rows = grids[0][1], []
    if [cell.lower() for cell in head] != [
        "fortnight ended", "amount outstanding (₹ crore)", "amount issued (₹ crore)",
        "rate of interest (per cent)",
    ]:
        raise FundingDataError(f"WSS {instrument} table columns changed: {head}")
    for label, outstanding, issued, rates in grids[0][3:]:
        low, high = _rate_range(rates)
        values = dict(
            date=parse_date(label).isoformat(), instrument=instrument, tenor_days="",
            gross_issuance_cr=number(issued), outstanding_cr=number(outstanding),
            rate_low_pct=low, rate_high_pct=high, notified_cr=None, bids_received_cr=None,
            release_date=release.isoformat(), source_url=url,
            fetched_at=datetime.now(timezone.utc).isoformat(),
        )
        _validate_row(values)
        rows.append(values)
    if not rows:
        raise FundingDataError(f"WSS {instrument} table is empty")
    return rows


def _merge(merged: dict, rows: list[dict]) -> None:
    """The latest publication wins; an unchanged row keeps its first fetch time."""
    for row in rows:
        key = _key(row)
        previous = merged.get(key)
        if previous is None or row["release_date"] >= previous["release_date"]:
            if previous is not None and all(
                row[field] == previous[field] for field in COLUMNS if field != "fetched_at"
            ):
                row["fetched_at"] = previous["fetched_at"]
            merged[key] = row


def _ordered(merged: dict) -> list[dict]:
    return sorted(merged.values(), key=lambda row: (row["date"], row["instrument"],
                                                    int(row["tenor_days"] or 0)))


def _month_sequence(latest: str, count: int) -> list[str]:
    year, month = map(int, latest.split("-"))
    serial = year * 12 + month - 1
    return [
        f"{(serial - offset) // 12:04d}-{(serial - offset) % 12 + 1:02d}"
        for offset in reversed(range(count))
    ]


def _key(row: dict) -> tuple[str, str, str]:
    return row["date"], row["instrument"], str(row.get("tenor_days") or "")


def _read_existing(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != COLUMNS:
            raise FundingDataError(f"Unexpected stored schema at {path}")
        rows = list(reader)
    for row in rows:
        row["tenor_days"] = row["tenor_days"] or ""
        for field in ("gross_issuance_cr", "outstanding_cr", "rate_low_pct",
                      "rate_high_pct", "notified_cr", "bids_received_cr"):
            row[field] = number(row[field]) if row[field] else None
        _validate_row(row)
    return rows


def _write_rows(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".india-short-term-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def collect_history(months: int = 28, path: Path = DEFAULT_PATH) -> list[dict]:
    if not 2 <= months <= 60:
        raise FundingDataError("Choose 2–60 RBI Bulletin months")
    client = RbiClient()
    latest = client.latest_month()
    merged = {_key(row): row for row in _read_existing(path)}
    retrieved = 0
    for month in _month_sequence(latest, months):
        archive, release = client.archive(month)
        if archive is None or release is None:
            log.warning("RBI Bulletin unavailable for %s; retaining existing observations", month)
            continue
        table_jobs = (
            (r"\d+\.?\s*Certificates of Deposit", "CD"),
            (r"\d+\.?\s*Commercial Paper", "CP"),
            (r"\d+\.?\s*Auctions of Treasury Bills", "T-Bill"),
        )
        for pattern, instrument in table_jobs:
            try:
                url = _table_link(archive, pattern)
                table_page = client.get(url)
                rows = (_auction_rows(table_page, release, url) if instrument == "T-Bill"
                        else _fortnight_rows(table_page, instrument, release, url))
            except (FundingDataError, requests.RequestException) as exc:
                log.warning("%s table unavailable for %s: %s", instrument, month, exc)
                continue
            _merge(merged, rows)
            retrieved += len(rows)
        log.info("Read RBI Bulletin %s (%s)", month, release.isoformat())
    ordered = _ordered(merged)
    if not ordered:
        raise FundingDataError("No valid RBI funding observations retrieved")
    _write_rows(ordered, path)
    if retrieved == 0:
        raise FundingDataError("No new observations retrieved; existing data retained")
    return ordered


def collect_recent(path: Path = DEFAULT_PATH, client: OfficialClient | None = None,
                   today: date | None = None, weeks: int = 6) -> list[dict]:
    """Add what the RBI has released since its latest Bulletin.

    Each source stands alone, so one changed page cannot hold back the others. Every
    weekly issue repeats the last two half-months; six issues leave no gap between
    the Bulletin's coverage and today's.
    """
    client = client or OfficialClient()
    today = today or date.today()
    merged = {_key(row): row for row in _read_existing(path)}
    # The Bulletin prints more decimals than the weekly tables, so its figures stand.
    final = {key for key, row in merged.items() if row["source_url"].startswith(BASE)}
    press = RBI_SCRIPTS + "BS_PressReleaseDisplay.aspx"
    failures = []

    def attempt(name: str, read) -> None:
        try:
            _merge(merged, [row for row in read() if _key(row) not in final])
        except (ValueError, requests.RequestException) as exc:
            log.warning("%s unavailable; retaining existing observations: %s", name, exc)
            failures.append(name)

    def auctions(year: int, month: int) -> list[dict]:
        listing = client.archive(press, year, month)
        return [row for url in links_matching(listing, r"^Treasury Bills: Full Auction Result")
                for row in _auction_result_rows(soup_for(client.get(url)), url)]

    def supplement(instrument: str, title: str) -> list[dict]:
        rows = []
        for issue in issues:
            links = links_matching(client.get(issue), title)
            if len(links) != 1:
                raise FundingDataError(f"WSS {instrument} link is missing or ambiguous: {issue}")
            rows += _supplement_rows(soup_for(client.get(links[0])), instrument, links[0])
        return sorted(rows, key=lambda row: row["release_date"])

    months = _month_sequence(f"{today:%Y-%m}", 2)
    for month in months:
        attempt(f"T-bill auction results for {month}",
                lambda: auctions(*map(int, month.split("-"))))
    try:
        issues = discover_wss_releases(client.get(RBI_SCRIPTS + "BS_viewWssExtract.aspx"), weeks)
    except (ValueError, requests.RequestException) as exc:
        log.warning("RBI weekly supplement unavailable; retaining existing observations: %s", exc)
        failures += ["CD", "CP"]
    else:
        attempt("CD", lambda: supplement("CD", r"^Certificates of Deposit$"))
        attempt("CP", lambda: supplement("CP", r"^Commercial Paper$"))
    rows = _ordered(merged)
    _write_rows(rows, path)
    if len(failures) == len(months) + 2:
        raise FundingDataError("No RBI release since the Bulletin could be read; existing data retained")
    return rows


def read_rows(path: Path = DEFAULT_PATH) -> list[dict]:
    rows = _read_existing(path)
    if not rows:
        raise FundingDataError(f"No stored RBI funding data: {path}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh RBI India short-term funding data")
    parser.add_argument("--months", type=int, default=28,
                        help="number of recent RBI monthly Bulletin editions to read")
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH)
    args = parser.parse_args()
    # A late or changed Bulletin must not hold back the newer releases, or the reverse.
    errors = []
    for collect in (lambda: collect_history(args.months, args.path), lambda: collect_recent(args.path)):
        try:
            rows = collect()
        except (ValueError, requests.RequestException) as exc:
            errors.append(exc)
    if errors:
        raise errors[0]
    latest = max(row["date"] for row in rows)
    print(f"Saved {len(rows):,} validated observations through {latest} to {args.path}")


if __name__ == "__main__":
    main()
