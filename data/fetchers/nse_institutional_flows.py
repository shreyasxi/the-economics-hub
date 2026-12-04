"""Seed and refresh six months of daily NSE FPI/DII cash flows.

Bootstrap: ``python -m data.fetchers.nse_institutional_flows --bootstrap``
Daily:     ``python -m data.fetchers.nse_institutional_flows``
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from data.paths import NSE_INSTITUTIONAL_FLOWS_DIR
from data.processors.nse_institutional_flows import (
    ARCHIVE_URL, DAILY_COLUMNS, HISTORY_MONTHS, NSE_DAILY_URL, NSE_HOME_URL,
    NSE_REPORT_URL, ROOT, VERSION,
    digest, load, parse_archive, parse_nse_daily, publish,
)

ARCHIVE_REFRESH_DAYS = 7


def session() -> requests.Session:
    # NSE moved the live site from nseindia.com to nseindia.in. Seed cookies
    # on the new host itself so the API request does not follow a cross-domain
    # redirect with cookies scoped to the old host.
    client = requests.Session()
    client.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": NSE_REPORT_URL,
    })
    client.mount("https://", HTTPAdapter(max_retries=Retry(
        total=3, backoff_factor=0.7, status_forcelist=(429, 500, 502, 503, 504))))
    for url in (NSE_HOME_URL, NSE_REPORT_URL):
        response = client.get(url, timeout=(10, 30))
        response.raise_for_status()
    return client


def _archive_session() -> requests.Session:
    client = requests.Session()
    client.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": ARCHIVE_URL,
    })
    client.mount("https://", HTTPAdapter(max_retries=Retry(
        total=3, backoff_factor=0.7, status_forcelist=(429, 500, 502, 503, 504))))
    return client


def _save_raw(root: Path, payload: bytes, suffix: str) -> dict:
    sha = digest(payload)
    relative = f"raw/{sha}.{suffix}"
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(payload)
    return {"path": relative, "sha256": sha, "bytes": len(payload)}


def _fetch_nse(client: requests.Session) -> tuple[pd.DataFrame, bytes]:
    response = client.get(NSE_DAILY_URL, timeout=(10, 30))
    response.raise_for_status()
    return parse_nse_daily(response.content), response.content


def _refresh_from_archive(root: Path, client: requests.Session, reason: str) -> tuple[pd.DataFrame, dict]:
    """Use the validated rolling archive when NSE blocks the daily API."""
    today = pd.Timestamp.now(tz="Asia/Kolkata").normalize().tz_localize(None)
    cutoff = str((today - pd.DateOffset(months=HISTORY_MONTHS)).date())
    response = client.get(ARCHIVE_URL, timeout=(10, 45))
    response.raise_for_status()
    frame = parse_archive(response.content, cutoff)
    frame = frame.loc[frame.index <= today].copy()
    if frame.empty:
        raise ValueError("Public institutional-flow archive returned no recent observations")

    last = frame.index[-1]
    age = (today - last).days
    if age > 7:
        raise ValueError(
            f"NSE daily API was denied ({reason}) and public archive is stale: "
            f"latest observation is {age} days old ({last.date()})"
        )

    root = Path(root)
    archive_raw = _save_raw(root, response.content, "html")
    row_sources = {str(day.date()): "third_party_historical_archive" for day in frame.index}
    manifest = {
        "version": VERSION,
        "history_months": HISTORY_MONTHS,
        "source_note": (
            "Six-month daily cash-market flow history from the validated public archive; "
            "used because NSE's daily API denied the collector. Latest available archive session is shown."
        ),
        "sources": {
            "historical_archive": {
                "url": ARCHIVE_URL,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                **archive_raw,
            }
        },
        "nse_daily_snapshots": [],
        "row_sources": row_sources,
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
    }
    published, metadata = publish(frame[DAILY_COLUMNS], manifest, root)
    print(
        f"NSE institutional-flow API denied access ({reason}); using validated public archive "
        f"through {metadata['last_date']} ({len(published)} sessions)"
    )
    return published, metadata


def bootstrap(root: Path = ROOT, client: requests.Session | None = None,
              latest_snapshot: tuple[pd.DataFrame, bytes] | None = None) -> tuple[pd.DataFrame, dict]:
    """Import archive history and reconcile its latest session to official NSE data."""
    root = Path(root)
    client = client or session()
    nse_frame, nse_payload = latest_snapshot or _fetch_nse(client)
    last = nse_frame.index[-1]
    cutoff = str((last - pd.DateOffset(months=HISTORY_MONTHS)).date())
    response = client.get(ARCHIVE_URL, timeout=(10, 45))
    response.raise_for_status()
    archive_frame = parse_archive(response.content, cutoff)
    nse_values = nse_frame.loc[last, DAILY_COLUMNS].astype(float)

    # The third-party archive can lag NSE's current daily endpoint or publish a
    # revised value. Keep its historical backfill, but make the latest official
    # observation authoritative so a routine archive lag cannot fail the run.
    # Ignore archive rows beyond NSE's latest session to keep the store's end
    # date aligned with the endpoint used by the daily refresh.
    archive_frame = archive_frame.loc[archive_frame.index <= last].copy()
    archive_has_latest = last in archive_frame.index
    archive_matches_latest = (
        archive_has_latest
        and (archive_frame.loc[last, DAILY_COLUMNS].astype(float).sub(nse_values).abs() <= 0.03).all()
    )
    if not archive_matches_latest:
        archive_frame.loc[last, DAILY_COLUMNS] = nse_values

    root.mkdir(parents=True, exist_ok=True)
    archive_raw = _save_raw(root, response.content, "html")
    nse_raw = _save_raw(root, nse_payload, "json")
    sources = {
        "historical_archive": {"url": ARCHIVE_URL, "retrieved_at": datetime.now(timezone.utc).isoformat(), **archive_raw},
    }
    nse_snapshots = [{"date": str(last.date()), "url": NSE_DAILY_URL,
                      "retrieved_at": datetime.now(timezone.utc).isoformat(), **nse_raw}]
    row_sources = {str(day.date()): "third_party_historical_archive" for day in archive_frame.index}
    row_sources[str(last.date())] = (
        "archive_cross_checked_against_nse" if archive_matches_latest
        else "nse_official_daily_provisional"
    )
    manifest = {
        "version": VERSION,
        "history_months": HISTORY_MONTHS,
        "source_note": "Historical rows from the public archive; latest session uses the official NSE daily endpoint and is cross-checked when the archive has matching values.",
        "sources": sources,
        "nse_daily_snapshots": nse_snapshots,
        "row_sources": row_sources,
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
    }
    frame, metadata = publish(archive_frame, manifest, root)
    print(f"Institutional flows seeded: {len(frame)} sessions; {frame.index[0].date()} to {last.date()}")
    return frame, metadata


def refresh(root: Path = ROOT, client: requests.Session | None = None) -> tuple[pd.DataFrame, dict]:
    """Refresh NSE daily flows and fall back to the validated archive if NSE is unavailable."""
    root = Path(root)
    frame, previous = load(root)
    try:
        client = client or session()
        daily, payload = _fetch_nse(client)
    except requests.RequestException as exc:
        status = exc.response.status_code if isinstance(exc, requests.HTTPError) and exc.response is not None else None
        reason = f"HTTP {status}" if status is not None else type(exc).__name__
        return _refresh_from_archive(root, client or _archive_session(), reason)
    day = daily.index[-1]
    last = frame.index[-1]
    row_sources = dict(previous.get("row_sources", {}))
    sources = dict(previous.get("sources", {}))
    nse_snapshots = list(previous.get("nse_daily_snapshots", []))

    if day < last:
        raise ValueError(f"NSE daily endpoint regressed from {last.date()} to {day.date()}")
    archive = previous.get("sources", {}).get("historical_archive", {})
    retrieved_at = archive.get("retrieved_at")
    try:
        archive_time = datetime.fromisoformat(str(retrieved_at).replace("Z", "+00:00")) if retrieved_at else None
    except (TypeError, ValueError):
        archive_time = None
    if archive_time is not None and archive_time.tzinfo is None:
        archive_time = archive_time.replace(tzinfo=timezone.utc)
    archive_stale = (
        archive_time is None
        or datetime.now(timezone.utc) - archive_time >= timedelta(days=ARCHIVE_REFRESH_DAYS)
    )
    gap = (day - last).days
    if archive_stale or gap > 1:
        if archive_stale:
            reason = "historical archive is due for reconciliation"
        else:
            reason = f"collector missed {gap} calendar days"
        print(f"NSE institutional-flow {reason}; rebuilding the rolling archive")
        return bootstrap(root, client=client, latest_snapshot=(daily, payload))

    if day == last:
        if not (frame.loc[day, DAILY_COLUMNS].astype(float).sub(daily.loc[day, DAILY_COLUMNS].astype(float)).abs() <= 0.03).all():
            raise ValueError("NSE latest observation differs from the stored same-date archive value")
        return frame, previous
    else:
        frame = pd.concat([frame, daily]).sort_index()
        row_sources[str(day.date())] = "nse_official_daily_provisional"
    raw = _save_raw(root, payload, "json")
    nse_snapshots.append({"date": str(day.date()), "url": NSE_DAILY_URL,
                          "retrieved_at": datetime.now(timezone.utc).isoformat(), **raw})

    cutoff = day - pd.DateOffset(months=HISTORY_MONTHS)
    frame = frame.loc[frame.index >= cutoff]
    row_sources = {key: value for key, value in row_sources.items() if pd.Timestamp(key) >= cutoff}
    nse_snapshots = [item for item in nse_snapshots if pd.Timestamp(item["date"]) >= cutoff]
    manifest = {
        "version": VERSION,
        "history_months": HISTORY_MONTHS,
        "source_note": "Six-month daily cash-market flow history; historical rows from the public archive, new rows from the provisional NSE daily endpoint.",
        "sources": sources,
        "nse_daily_snapshots": nse_snapshots,
        "row_sources": row_sources,
        "refreshed_at": datetime.now(timezone.utc).isoformat(),
    }
    frame, metadata = publish(frame[DAILY_COLUMNS], manifest, root)
    print(f"Institutional flows refreshed: {len(frame)} sessions; through {metadata['last_date']}")
    return frame, metadata


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=NSE_INSTITUTIONAL_FLOWS_DIR)
    parser.add_argument("--bootstrap", action="store_true")
    args = parser.parse_args()
    try:
        if args.bootstrap:
            bootstrap(args.root)
        else:
            refresh(args.root)
    except Exception as exc:
        print(f"NSE institutional-flow refresh failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
