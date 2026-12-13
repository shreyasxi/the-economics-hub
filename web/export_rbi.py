"""Export the data behind the Monetaria web edition's RBI Sentinel page.

Reads the Sentinel database read-only: every MPC policy cycle since October
2016 with its rate decision, the composite tone and its three documents, the
five sub-dimensions, the saved executive summary, and the facts the dashboard
reads from each Resolution by fixed patterns (stated stance, projections, next
meeting, voting split). No model is called and nothing is written to the
database.

    PYTHONPATH=. .venv/bin/python web/export_rbi.py
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path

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

    data = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "exported": date.today().isoformat(),
            "model_version": SCORING_MODEL_VERSION, "weights": {DOC_KEY[k]: v for k, v in _DOC_WEIGHTS.items()},
            "dims": DIMS, "cycles": out, "live": live}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False))
    scored = [c for c in out if c["score"] is not None]
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB): {len(out)} cycles, "
          f"{len(scored)} scored, {sum(bool(c['summary']) for c in out)} summaries, latest {out[-1]['cycle']}")


if __name__ == "__main__":
    main()
