"""
RBI Bulletin — State of the Economy: where it is read from and what must hold.

The article is the RBI's monthly account of the Indian economy, published in the
Bulletin around the 22nd-25th. Its opening summary and concluding assessment
are shown at the top of the India tab
(`data/processors/rbi_soe.py` -> soe.json -> app.py).

Access: prefer the HTML article linked from the Bulletin contents. When HTML is
absent or cannot be parsed, use the PDF linked in that same article row. RBI's
PDF server sometimes returns a CAPTCHA; that is reported, never cached as a PDF.
A manually downloaded report can be supplied with generate_soe.py --pdf-file.
Past editions come from the Bulletin page's month archive, an ASP.NET postback.

Nothing in the article is summarised or rewritten: the dashboard shows RBI's own
sentences or it shows nothing.
"""

from __future__ import annotations

from pathlib import Path

from data.paths import PROJECT_ROOT as REPO_ROOT, RBI_SOE_CACHE

PROJECT_ROOT = REPO_ROOT

# ─────────────────────────────────────────────
# SOURCE
# ─────────────────────────────────────────────

BULLETIN_URL = "https://rbi.org.in/Scripts/BS_ViewBulletin.aspx"
ARTICLE_URL = "https://rbi.org.in/scripts/BS_ViewBulletin.aspx?Id={article_id}"

# The link text on the Bulletin contents page. Constant since the article began
# in November 2020; a month whose contents page has no such link is reported as
# missing, never guessed at.
ARTICLE_TITLE = "State of the Economy"

# The article's first edition (RBI Bulletin, November 2020). Asking for an
# earlier month is a mistake in the caller, not an empty result.
FIRST_EDITION = "2020-11"

USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
REQUEST_TIMEOUT = 45          # seconds; the Bulletin page is large and slow
PAUSE_SECONDS = 2.0           # between requests, and a backfill reads one month at a time
MAX_ATTEMPTS = 3

CACHE_DIR = RBI_SOE_CACHE     # git-ignored
BRIEFING_FILENAME = "soe.json"                          # written into the India edition folder

# ─────────────────────────────────────────────
# BRIEFING
# ─────────────────────────────────────────────

# The opening summary has run between 77 and 101 words in every edition read
# (Jan 2021 to Aug 2026). Anything far outside that is not the summary: the page
# layout has changed and the run should fail rather than publish the wrong text.
SUMMARY_MIN_WORDS = 45
SUMMARY_MAX_WORDS = 320

# The concluding section, kept behind a disclosure on the page. Long conclusions
# are shown in full; the cap is a guard against swallowing the annex.
CONCLUSION_MAX_PARAGRAPHS = 3

# An edition older than this is not shown on the dashboard. The article appears
# monthly, so 45 days means one edition has been missed entirely.
MAX_EDITION_AGE_DAYS = 45

ATTRIBUTION = "Reserve Bank of India &middot; Bulletin"

# ─────────────────────────────────────────────
# WHAT CHANGED SINCE LAST MONTH
# ─────────────────────────────────────────────

# Each section of the article opens by saying what happened to its part of the
# economy, with the figures in it: "The headline consumer price index (CPI)
# inflation increased marginally to 4.45 per cent (y-o-y) in July 2026 from 4.38
# per cent in June". Taking that opening sentence from this edition and from the
# month before puts RBI's own verdict on each topic side by side, and carries the
# numbers without any figure being parsed out of the prose and re-presented.
#
# The section headings are stable where the summary's wording is not: over the 19
# editions from Feb 2025 to Aug 2026, Aggregate Supply and Financial Conditions
# appear in all 19, Global and Inflation in 19 and 18, Aggregate Demand in 18.
# Headings drift slightly ("II. Global Setting" and "II. Global Section" are the
# same section), so each is matched by pattern.
#
# A topic missing from either month is left out rather than filled in.
TOPIC_SECTIONS: list[tuple[str, str]] = [
    ("Inflation", r"(?i)^inflation$"),
    ("Demand", r"(?i)^aggregate demand$"),
    ("Supply", r"(?i)^aggregate supply$"),
    ("Money and credit", r"(?i)financial conditions$"),
    ("Global", r"(?i)^[IVX]+\.\s*(the\s+)?global\s"),
]

# Chart pointers are dropped from a quoted sentence: "(Chart III.5a)" is a
# direction to look at a picture that is not on this page. Nothing else in the
# sentence is touched.
CHART_REFERENCE = r"\s*[\[(](?:see\s+)?(?:Chart|Table)[^\])]*[\])]"

# Rows shown at most; five topics is the whole set.
CHANGES_MAX = 5

# A sentence shorter than this is a fragment, not a verdict worth quoting.
CHANGES_MIN_WORDS = 8
