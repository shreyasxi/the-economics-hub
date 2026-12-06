"""Read RBI's monthly State of the Economy article for the India dashboard.

The article's opening summary, conclusion and month-on-month section comparison
are quoted into soe.json. No figures are extracted from its tables.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config.soe_settings import BRIEFING_FILENAME, FIRST_EDITION, MAX_EDITION_AGE_DAYS, PROJECT_ROOT
from data.processors.rbi_soe import (
    Edition, SoeError, build_session, compare_editions, fetch_article, find_latest,
    find_month, parse_briefing,
)

INDIA_OUTPUT = PROJECT_ROOT / "output" / "india"


def _rel(path: Path) -> str:
    """A path as the project sees it, for printing; absolute when it sits outside."""
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def latest_edition_folder(base: Path = INDIA_OUTPUT) -> Path | None:
    """Newest India edition folder that already holds charts."""
    if not base.exists():
        return None
    folders = sorted((p for p in base.iterdir() if p.is_dir() and any(p.glob("*.png"))),
                     key=lambda p: p.name)
    return folders[-1] if folders else None


def previous_month(month: str) -> str:
    """Return the previous month for a YYYY-MM string."""
    year, mon = int(month[:4]), int(month[5:])
    return f"{year - 1}-12" if mon == 1 else f"{year}-{mon - 1:02d}"


def read_changes(session, edition: Edition, page: str, *, use_cache: bool) -> tuple[list[dict], str | None]:
    """Compare RBI's opening topic sentences with the previous available edition."""
    month = edition.month
    for _ in range(2):
        month = previous_month(month)
        if month < FIRST_EDITION:
            return [], None
        try:
            past = find_month(session, month)
            if past is None:
                continue
            changes = compare_editions(
                page, edition.month, fetch_article(session, past, use_cache=use_cache), month)
            if changes:
                return changes, month
        except SoeError as exc:
            print(f"   Could not compare with {month}: {exc}")
            return [], None
    return [], None


def main() -> int:
    parser = argparse.ArgumentParser(description="RBI Bulletin, State of the Economy, for the India tab")
    parser.add_argument("--out", type=Path, help="India edition folder to write soe.json into "
                                                 "(default: the newest edition that has charts)")
    parser.add_argument("--month", help="one edition, as 2026-07 (default: the latest published)")
    parser.add_argument("--no-cache", action="store_true", help="re-read pages instead of using the local cache")
    parser.add_argument("--pdf-file", type=Path, help="Manually downloaded PDF fallback; requires --month")
    args = parser.parse_args()
    if args.pdf_file and not args.month:
        parser.error("--pdf-file requires --month")

    session = build_session()
    use_cache = not args.no_cache
    try:
        edition = find_latest(session) if not args.month else find_month(session, args.month)
        if edition is None:
            print(f"No State of the Economy in the {args.month} Bulletin.")
            return 1
        page = fetch_article(session, edition, use_cache=use_cache, pdf_file=args.pdf_file)
        briefing = parse_briefing(page, edition)
        changes, compared_with = read_changes(session, edition, page, use_cache=use_cache)
        briefing["changes"] = changes
        briefing["compared_with"] = compared_with
    except SoeError as exc:
        print(f"Could not read the article: {exc}")
        return 1

    published = date.fromisoformat(briefing["published"])
    age = (date.today() - published).days
    print(f"State of the Economy, {published:%B %Y} (published {published:%d %b %Y}, {age} days ago)")
    print(f"   {edition.url}")
    print(f"   Summary: {len(briefing['summary'].split())} words; "
          f"conclusion: {len(briefing['conclusion'])} paragraph(s)")
    if changes:
        print(f"   Changed since {compared_with}: {', '.join(c['topic'] for c in changes)}")
    else:
        print("   No month-on-month comparison (last month's edition could not be read)")

    problems = []
    if age > MAX_EDITION_AGE_DAYS:
        problems.append("the newest edition is stale; an edition may have been missed")
    out_dir = args.out or latest_edition_folder()
    if out_dir is None:
        problems.append("no India edition folder with charts; soe.json was not written (run generate_india.py first)")
    else:
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / BRIEFING_FILENAME
        path.write_text(json.dumps(briefing, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{_rel(path)} written")

    if problems:
        print("\nFINISHED WITH PROBLEMS")
        for problem in problems:
            print(f"   - {problem}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
