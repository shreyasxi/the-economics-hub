"""Export the About page's content for the Monetaria web edition: web/data/about.json.

Everything comes from the files the Streamlit app's Research & About page
already reads, so the two sites say the same thing:

- config/resources.py: the opening in the owner's words, the methods notes and
  the grouped data sources;
- config/analysis.py: the Substack address and the pinned essays;
- data/processors/substack.py: the newsletter's posts, read from Substack's
  public archive (or its feed). Substack refuses GitHub's servers, so each
  successful read is saved to web/src/newsletter.json, which is committed; a
  run that cannot reach Substack uses that saved list. With neither, the page
  still builds, with links to the newsletter and no essay cards.

    PYTHONPATH=. .venv/bin/python web/export_about.py
"""

from __future__ import annotations

import html
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
sys.path.insert(0, str(ROOT))

from config import analysis, resources  # noqa: E402
import data.processors.substack as substack  # noqa: E402

# The Streamlit methods are written per dashboard page; the web edition folds
# Weekly Markets and World into its Global page.
METHOD_NAMES = {
    "Weekly Markets": "Global: markets",
    "World": "Global: the world economy",
    "RBI Sentinel &amp; Sentiment Archive": "RBI Sentinel and its archive",
}


# Substack refuses GitHub's servers (403 on the archive and the feed alike), so the
# workflow cannot read the posts itself. Whenever a run can, the list is saved here and
# committed; a run that cannot uses the last saved list instead of showing no essays.
SAVED = WEB / "src" / "newsletter.json"


def essays() -> dict:
    base = analysis.SUBSTACK_URL.rstrip("/")
    posts, problem = substack.fetch_posts(base)
    if posts:
        saved = [{**p, "date": p["date"].isoformat()} for p in posts]
        if not SAVED.exists() or json.loads(SAVED.read_text()) != saved:
            SAVED.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n")
            print(f"Saved {len(saved)} posts to {SAVED.relative_to(ROOT)}: commit it so the live site has them")
    elif SAVED.exists():
        posts = [{**p, "date": date.fromisoformat(p["date"])} for p in json.loads(SAVED.read_text())]
        print(f"Substack: {problem}; using the {len(posts)} posts saved in {SAVED.relative_to(ROOT)}")
        problem = None
    cards = substack.shelf(posts, analysis.PINNED, date.today(), analysis.NEW_FOR_DAYS) if posts else []
    return {
        "url": base + "/",
        "archive": base + "/archive",
        "posts": [{
            "title": html.unescape(c["title"]), "subtitle": html.unescape(c.get("subtitle") or ""), "url": c["url"],
            "date": c["date"].isoformat(), "minutes": substack.reading_minutes(c.get("words")),
            "cover": substack.cover_url(c.get("cover")), "new": bool(c.get("is_new")),
        } for c in cards],
        "problem": problem,
    }


def main() -> None:
    connect = dict(resources.FOOTER_COLUMNS).get("Connect", [])
    project = dict(resources.FOOTER_COLUMNS).get("The project", [])
    out = {
        "edition": {"exported": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")},
        "intro": resources.INTRO,
        "methods_intro": resources.METHODS_INTRO,
        "methods": [{"name": METHOD_NAMES.get(m["name"], m["name"]), "cadence": m["cadence"],
                     "points": [list(p) for p in m["points"]]} for m in resources.METHODS],
        "sources": [{"group": g, "items": [{"name": s["name"], "url": s["url"], "note": s["note"],
                                            "used": bool(s.get("used")), "paywall": bool(s.get("paywall"))}
                                           for s in items]} for g, items in resources.SOURCES],
        "newsletter": essays(),
        # Email addresses stay off the page; readers reach the author through the links.
        "links": [{"label": label, "url": url} for label, url in connect + project
                  if url.startswith("https://")],
    }
    if out["newsletter"]["problem"]:
        print(f"Substack: {out['newsletter']['problem']} (the page builds without essay cards)")
    path = WEB / "data" / "about.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"Wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.0f} KB): "
          f"{len(out['newsletter']['posts'])} essays, {sum(len(g['items']) for g in out['sources'])} sources")


if __name__ == "__main__":
    main()
