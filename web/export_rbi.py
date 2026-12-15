"""Export the data behind the Monetaria web edition's RBI Sentinel page.

Reads the Sentinel database read-only: every MPC policy cycle since October
2016 with its rate decision, the composite tone and its three documents, the
five sub-dimensions, the saved executive summary, and the facts the dashboard
reads from each Resolution by fixed patterns (stated stance, projections, next
meeting, voting split). No model is called and nothing is written to the
database.

It also reads the RBI's own website for the Follow the RBI section: the
press-release and speech archives for this year and last, and the Monetary
Policy Report's page. Only titles, dates and links are kept; routine market
operations are left out. If the site does not answer, the section is left out
and the page says why.

    PYTHONPATH=. .venv/bin/python web/export_rbi.py
"""

from __future__ import annotations

import csv
import html
import json
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from data import paths  # noqa: E402
from rbi_sentinel.cleaners.archive_facts import rate_vote, stated_stance  # noqa: E402
from rbi_sentinel.cleaners.policy_facts import extract_policy_facts  # noqa: E402
from rbi_sentinel.config import DOC_GOVERNOR, DOC_MINUTES, DOC_RESOLUTION, SCORING_MODEL_VERSION  # noqa: E402
from rbi_sentinel.sentiment.score_normalizer import _DOC_WEIGHTS  # noqa: E402

OUT = ROOT / "web" / "data" / "rbi.json"
DIMS = ["inflation_stance", "growth_stance", "liquidity_stance", "rate_guidance", "fx_external_stance"]
DOC_KEY = {DOC_RESOLUTION: "res", DOC_MINUTES: "min", DOC_GOVERNOR: "gov"}


def r3(v):
    return None if v is None else round(float(v), 3)


def paragraphs(text: str | None) -> list[str]:
    """The saved narrative as plain paragraphs, without the dashboard's two section labels."""
    if not text:
        return []
    for label in ("How to read this document:", "Practical takeaway:"):
        text = text.replace("**" + label + "**", "").replace(label, "")
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def facts_json(f: dict) -> dict:
    out = {"stance": f.get("stated_stance"), "next": None, "cpi": None, "gdp": None}
    nm = f.get("next_meeting")
    if nm:
        out["next"] = nm if isinstance(nm, str) else {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in nm.items()} if isinstance(nm, dict) else str(nm)
    for k in ("cpi", "gdp"):
        p = f.get(k)
        if p:
            out[k] = {"fy": p["fy"], "v": float(p["value"])}
    return out


# ── Follow the RBI: titles, dates and links from rbi.org.in ─────────────────
RBI_SITE = "https://www.rbi.org.in/Scripts/"
RBI_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
FEED_DAYS = 365

# Press releases worth following, by kind. A title is tested against SKIP first,
# then against each kind in turn; one that matches nothing is routine (auctions,
# daily operations, penalties, licences) and is left out.
SKIP = re.compile(
    r"^Results?\b|Result:|Results?\s+of\s+(the\s+)?(OMO|Buyback|Underwriting|Yield|Swap|USD|Daily|Overnight|\d)|Detailed Result|Full Auction|"
    r"Money Market Operations|Auction of|T-Bill|Treasury Bills|Underwriting|Conversion/Switch|Buyback|Sovereign Gold Bond|"
    r"Weekly Statistical Supplement|Statement of Position|monetary penalty|Certificate of Registration|Section\s?35\s?A|"
    r"Co-?operative|Sahakari|Foreign Exchange Turnover|Calendar|Floating Rate|Withdrawal of ₹|Citizen|Executive Director|"
    r"FATF|Data Quality|licen[cs]e|Supersession|amalgamation|Second Schedule|Alert List|WhatsApp|Hackathon|Holiday|Hindi|"
    r"Banknotes|Ombudsman|launches|Launching of|Variable Rate|surrender|held on .{0,20}Cut-?Offs|Governor, Reserve Bank of India meets", re.I)
KINDS = [
    ("policy", re.compile(
        r"Monetary Policy Statement|Resolution of the Monetary Policy Committee|Minutes of the Monetary Policy Committee|"
        r"Governor[’']s Statement|Statement on Developmental and Regulatory Policies|Monetary Policy Framework|"
        r"Liquidity Management Framework|Measures to Manage Liquidity|inject liquidity|announces OMO|"
        r"Buy/Sell Swap|Cash Reserve Ratio|\bCRR\b|Trade Relief|Meeting of (the )?Central Board|Deputy Governor|"
        r"announces .{0,40}measures", re.I)),
    ("reports", re.compile(
        r"Financial Stability Report|Monetary Policy Report|Annual Report for the Year|RBI Bulletin|Trend and Progress|"
        r"State Finances|Currency and Finance|Payment System Report|Handbook|Statistical Tables|Report of the|"
        r"Working Paper|Mint Street Memo|Forward Looking Surveys|Professional Forecasters|Management of Foreign Exchange Reserves|"
        r"Financial Sector Assessment|National Strategy|Digital Payments Index|Systemic Risk Survey", re.I)),
    ("data", re.compile(
        r"Balance of Payments|External Debt|International Investment Position|Invisibles|Trade in Services|"
        r"Sectoral Deployment|Lending and Deposit Rates|Money Supply|Overseas Direct Investment|ECB\s?/\s?FCCB|"
        r"House Price Index|\bBSR\b|Basic Statistical Return|Sources of Variation|Private Corporate Business|"
        r"Forex inflows|Survey on", re.I)),
    ("rules", re.compile(
        r"Draft|comments|Discussion Paper|Master Direction|Directions|Framework|Guidelines|Consolidat|Regulatory|"
        r"Self-Regulatory|External Trade|Foreign Exchange Management|AD Banks|Sandbox|Systemically Important|"
        r"In-principle|Large Exposures|Unified Payments|UPI", re.I)),
]

# The publications to watch, each with the RBI's own schedule. "pr" is matched
# against press-release titles; the Monetary Policy Report is read from its page.
FLAGSHIPS = [
    {"id": "mpr", "name": "Monetary Policy Report", "cadence": "Twice a year, April and October", "page": "HalfYearlyPublications.aspx?head=Monetary%20Policy%20Report"},
    {"id": "fsr", "name": "Financial Stability Report", "cadence": "Twice a year, June and December", "pr": r"Financial Stability Report"},
    {"id": "bulletin", "name": "RBI Bulletin", "cadence": "Monthly", "pr": r"^RBI Bulletin\b"},
    {"id": "annual", "name": "Annual Report", "cadence": "Each year, at the end of May", "pr": r"^Annual Report for the Year"},
    {"id": "surveys", "name": "Forward-looking surveys", "cadence": "With each policy decision", "pr": r"results of Forward Looking Surveys"},
    {"id": "bop", "name": "Balance of payments", "cadence": "Each quarter", "pr": r"Developments in India.s Balance of Payments during"},
    {"id": "banking", "name": "Trend and Progress of Banking", "cadence": "Each year, in December", "pr": r"Trend and Progress of Banking"},
    {"id": "states", "name": "State Finances", "cadence": "Each year", "pr": r"^State Finances"},
]
MONTHS_RE = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
QUARTER = {"First": "Q1", "Second": "Q2", "Third": "Q3", "Fourth": "Q4"}


def rbi_get(session: requests.Session, page: str, form: dict | None = None) -> str:
    for attempt in range(3):
        try:
            r = (session.post(RBI_SITE + page, data=form, timeout=90) if form is not None
                 else session.get(RBI_SITE + page, timeout=60))
            r.raise_for_status()
            if "tableheader" not in r.text:
                raise ValueError(f"{page}: no listing in the response")
            return r.text
        except (requests.RequestException, ValueError):
            if attempt == 2:
                raise
            time.sleep(4 * (attempt + 1))
    raise RuntimeError("unreachable")


def rbi_archive(session: requests.Session, page: str, years: list[int]) -> list[dict]:
    """Every row of an RBI archive page (press releases, speeches) for whole years."""
    first = rbi_get(session, page)
    form = {}
    for tag in re.findall(r"<input[^>]+>", first):
        name, value = re.search(r'name="([^"]+)"', tag), re.search(r'value="([^"]*)"', tag)
        kind = re.search(r'type="([^"]+)"', tag)
        if name and (kind is None or kind.group(1).lower() in ("hidden", "text")):
            form[name.group(1)] = html.unescape(value.group(1)) if value else ""
    rows = []
    for y in years:
        rows += rbi_rows(rbi_get(session, page, {**form, "hdnYear": str(y), "hdnMonth": "0"}))
    seen, out = set(), []
    for r in rows:
        if r["url"] not in seen:
            seen.add(r["url"]); out.append(r)
    return out


def rbi_rows(text: str) -> list[dict]:
    """Date headers and the items under them: title, page link, PDF and its size."""
    items, day = [], None
    for tr in re.split(r"<tr[\s>]", text):
        head = re.search(r'class="tableheader"[^>]*>\s*<b>\s*([A-Za-z]{3} \d{1,2}, \d{4})', tr)
        if head:
            day = datetime.strptime(head.group(1), "%b %d, %Y").date().isoformat()
            continue
        a = next((m for m in re.finditer(r"<a\s[^>]*?href=['\"]?([^'\" >]+)['\"]?[^>]*>(.*?)</a>", tr, re.S)
                  if not m.group(1).startswith(("#", "javascript", "http"))), None)
        if not a or not day:
            continue
        title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", a.group(2)))).strip()
        if not title:
            continue
        href = a.group(1)
        url = href if href.startswith("http") else RBI_SITE + href.lstrip("./")
        pdf = re.search(r"href=['\"](https://rbidocs\.rbi\.org\.in/[^'\"]+\.pdf)['\"]", tr, re.I)
        size = re.search(r'aria-hidden="true">\s*([\d.,]+)\s*kb', tr, re.I)
        items.append({"date": day, "title": title, "url": url, "pdf": pdf.group(1) if pdf else None,
                      "kb": int(float(size.group(1).replace(",", ""))) if size else None})
    return items


def release_kind(title: str) -> str | None:
    if SKIP.search(title):
        return None
    return next((k for k, rx in KINDS if rx.search(title)), None)


def edition(title: str) -> str | None:
    """The issue a flagship title names: a month, a quarter or a fiscal year."""
    q = re.search(r"(First|Second|Third|Fourth) Quarter.*?(\d{4}-\d{2})", title)
    if q:
        return f"{QUARTER[q.group(1)]} {q.group(2)}"
    m = re.findall(MONTHS_RE + r",? \d{4}", title)
    if m:
        return m[-1].replace(",", "")
    fy = re.findall(r"\d{4}-\d{2}\b", title)
    return fy[-1] if fy else None


def speech(row: dict) -> dict:
    """Split a speech title into its subject, speaker, role and occasion."""
    t = re.sub(r"\[\d+\]|(?<=[a-z’'])\d\b", "", row["title"]).strip()
    name = role = None
    for m in re.finditer(r"(?:(?:Shri|Smt|Dr)\.?\s+|\bby\s+)([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3}),?\s*(Deputy Governor|Governor|Executive Director)", t):
        if m.group(1) not in ("RBI", "Deputy", "The"):
            name, role = m.group(1), m.group(2)
            break
    if name is None:
        m = re.search(r"(Deputy Governor|Governor)\s+(?:Shri\.?|Smt\.?|Dr\.?)?\s*([A-Z][\w.]*(?:\s+[A-Z][\w.]*){0,3})", t)
        if m and not m.group(2).startswith(("In", "On", "At", "Of")):
            name, role = m.group(2), m.group(1)
    if name:
        name = re.sub(r"\b([A-Z])\.\s*", r"\1 ", re.sub(r"^(?:Shri|Smt|Dr)\.?\s+", "", name)).strip()
    if role is None and re.search(r"\bGovernor\b|गवर्नर", t):
        role = "Governor" if not re.search(r"Deputy Governor", t) else "Deputy Governor"
    # The subject is what precedes "- Address by ...", "[Address by ...", "(Address by ...".
    cut = re.search(r"\s*[-–\[(]\s*(?=[^-–\[(]{0,80}?\b(?:by|delivered|Lecture)\b)", t)
    subject = t[:cut.start()].strip(" -–") if cut and cut.start() > 12 else None
    venue = re.search(r"\bat (?:the )?(.+?)(?:,? (?:in|on) " + MONTHS_RE + r"|,? " + MONTHS_RE + r" \d|,? on \w+day|\]|\)|$)", t[cut.start():] if cut else t)
    occasion = re.sub(r"\s*\([^)]*$", "", venue.group(1)).strip(" ,.-–‘’'\"") if venue else None
    if occasion:
        occasion = re.split(r"[’'] at ", occasion)[0]
    if occasion and len(occasion) > 90:
        occasion = occasion[:88].rsplit(" ", 1)[0] + "…"
    return {"date": row["date"], "title": subject or t, "full": row["title"], "who": name, "role": role,
            "at": occasion if subject else None, "url": row["url"], "pdf": row["pdf"]}


def follow(problems: list[str]) -> dict | None:
    today = date.today()
    years = [today.year - 1, today.year]
    s = requests.Session()
    s.headers["User-Agent"] = RBI_UA
    try:
        releases = rbi_archive(s, "BS_PressReleaseDisplay.aspx", years)
        speeches = rbi_archive(s, "BS_ViewSpeeches.aspx", years)
    except Exception as e:  # noqa: BLE001 - the rest of the page still builds
        problems.append(f"Follow the RBI is missing: the RBI's website did not answer ({type(e).__name__}).")
        return None
    releases.sort(key=lambda r: r["date"], reverse=True)
    speeches.sort(key=lambda r: r["date"], reverse=True)

    flags = []
    for f in FLAGSHIPS:
        hit = None
        if "page" in f:
            try:
                rows = rbi_rows(rbi_get(s, f["page"]))
                hit = max(rows, key=lambda r: r["date"]) if rows else None
            except Exception as e:  # noqa: BLE001
                problems.append(f"{f['name']}: the RBI's page did not answer ({type(e).__name__}).")
        else:
            rx = re.compile(f["pr"], re.I)
            hit = next((r for r in releases if rx.search(r["title"])), None)
        if hit:
            flags.append({"id": f["id"], "name": f["name"], "cadence": f["cadence"], "date": hit["date"],
                          "edition": edition(hit["title"]), "title": hit["title"], "url": hit["url"], "pdf": hit["pdf"]})

    since = (today - timedelta(days=FEED_DAYS)).isoformat()
    feed = []
    for r in releases:
        if r["date"] < since:
            break
        kind = release_kind(r["title"])
        if kind:
            feed.append({"date": r["date"], "kind": kind, "title": r["title"], "url": r["url"], "pdf": r["pdf"], "kb": r["kb"]})
    talks = [speech(r) for r in speeches if r["date"] >= (today - timedelta(days=2 * FEED_DAYS)).isoformat()]
    return {"fetched": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "releases_seen": sum(r["date"] >= since for r in releases),
            "releases": feed, "speeches": talks, "flagships": flags}


def main() -> None:
    db = Path(paths.RBI_SENTINEL_DB)
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")

    cycles = conn.execute(
        """SELECT m.meeting_id, m.policy_cycle, m.repo_rate_pct, m.rate_action, m.rate_change_bps,
                  k.composite_overall_score, k.resolution_score, k.minutes_score, k.governor_score,
                  k.composite_narrative
           FROM mpc_meetings m
           LEFT JOIN meeting_composites k ON k.meeting_id = m.meeting_id AND k.scoring_model_version = ?
           WHERE m.meeting_date = m.policy_cycle
           ORDER BY m.policy_cycle""", (SCORING_MODEL_VERSION,)).fetchall()

    out = []
    for c in cycles:
        docs = conn.execute(
            """SELECT d.doc_type, d.publication_date, d.source_url, d.word_count, d.raw_text,
                      s.overall_score, s.score_confidence, s.key_phrases,
                      s.inflation_stance, s.growth_stance, s.liquidity_stance, s.rate_guidance, s.fx_external_stance
               FROM rbi_documents d
               JOIN mpc_meetings m ON m.meeting_id = d.meeting_id
               LEFT JOIN sentiment_scores s ON s.doc_id = d.doc_id AND s.scoring_model_version = ?
               WHERE m.policy_cycle = ? AND d.source_kind = 'press_release' AND d.word_count > 0
               ORDER BY d.publication_date, d.doc_type""", (SCORING_MODEL_VERSION, c["policy_cycle"])).fetchall()
        resolution = next((d["raw_text"] for d in docs if d["doc_type"] == DOC_RESOLUTION), "")
        facts = facts_json(extract_policy_facts(resolution))
        facts["stance"] = facts["stance"] or stated_stance(resolution)
        # Sub-dimensions combined with the composite's document weights, as the dashboard does.
        dims = {}
        for dim in DIMS:
            parts = [(_DOC_WEIGHTS[d["doc_type"]], d[dim]) for d in docs
                     if d["doc_type"] in _DOC_WEIGHTS and d[dim] is not None]
            if parts:
                total = sum(w for w, _ in parts)
                dims[dim] = r3(sum(w * v for w, v in parts) / total)
        doc_rows = []
        for d in docs:
            try:
                phrases = json.loads(d["key_phrases"] or "[]")
            except (TypeError, ValueError):
                phrases = []
            doc_rows.append({"type": DOC_KEY.get(d["doc_type"], d["doc_type"]), "date": d["publication_date"],
                             "url": d["source_url"] if str(d["source_url"]).startswith("http") else None,
                             "words": d["word_count"], "score": r3(d["overall_score"]),
                             "conf": r3(d["score_confidence"]), "phrases": [str(p) for p in phrases][:5],
                             "dims": {k: r3(d[k]) for k in DIMS if d[k] is not None}})
        out.append({
            "cycle": c["policy_cycle"], "repo": c["repo_rate_pct"], "action": c["rate_action"],
            "bps": c["rate_change_bps"],
            "vote": rate_vote(resolution, c["rate_action"], c["rate_change_bps"]) if resolution else None,
            "score": r3(c["composite_overall_score"]),
            "res": r3(c["resolution_score"]), "min": r3(c["minutes_score"]), "gov": r3(c["governor_score"]),
            "dims": dims, "facts": facts, "docs": doc_rows, "summary": paragraphs(c["composite_narrative"]),
        })
    conn.close()

    live = []
    log = Path(paths.RBI_LIVE_LOG_CSV)
    if log.exists():
        with log.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                live.append({k: r.get(k) for k in ("policy_cycle", "scored_at_ist", "scored_before_close", "tone",
                                                   "previous_tone", "tone_change", "rate_action", "rate_change_bps",
                                                   "y10_previous_close", "y10_close", "y10_change_bps")})

    problems: list[str] = []
    feed = follow(problems)
    data = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "exported": date.today().isoformat(),
            "model_version": SCORING_MODEL_VERSION, "weights": {DOC_KEY[k]: v for k, v in _DOC_WEIGHTS.items()},
            "dims": DIMS, "cycles": out, "live": live, "follow": feed, "problems": problems}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
    scored = [c for c in out if c["score"] is not None]
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB): {len(out)} cycles, "
          f"{len(scored)} scored, {sum(bool(c['summary']) for c in out)} summaries, latest {out[-1]['cycle']}")
    if feed:
        kinds = {k: sum(r["kind"] == k for r in feed["releases"]) for k, _ in KINDS}
        print(f"  Follow the RBI: {len(feed['releases'])} of {feed['releases_seen']} press releases kept {kinds}, "
              f"{len(feed['speeches'])} speeches, {len(feed['flagships'])} of {len(FLAGSHIPS)} flagships")
    for p in problems:
        print("  problem:", p)


if __name__ == "__main__":
    main()
