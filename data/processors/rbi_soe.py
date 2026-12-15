"""
RBI Bulletin — State of the Economy: fetching and reading the article.

The opening summary, conclusion and section comparisons come out of each edition
and are shown at the top of the India tab.

Everything here either returns RBI's own words and figures or raises. Nothing is
summarised, rounded up or filled in: an edition that cannot be read is reported
as missing, and the dashboard then shows no briefing rather than stale text.

Layout notes, from reading every kind of edition between Jan 2021 and Aug 2026:
  - the article sits in the table whose header cell reads "State of the Economy";
  - its paragraphs are plain <p>; section headings are <p class="head">, and
    footnotes <p class="footnote">;
  - section headings vary ("II. Global Setting" and "II. Global Section" are the
    same section), so Conclusion is matched on the word, not the numeral;
  - charts and the high-frequency tables III.1-III.5 are images, and are ignored.

The pure parsers (everything below "PARSERS") take HTML text and are covered by
tests/test_soe.py against saved editions; only the fetchers touch the network.
"""

from __future__ import annotations

import logging
from urllib.parse import urljoin, urlparse
import re
import time
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import date, datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from config.soe_settings import (
    ARTICLE_TITLE, ARTICLE_URL, BULLETIN_URL, CACHE_DIR, CONCLUSION_MAX_PARAGRAPHS,
    CHANGES_MAX, CHANGES_MIN_WORDS, CHART_REFERENCE, FIRST_EDITION, MAX_ATTEMPTS,
    PAUSE_SECONDS, REQUEST_TIMEOUT, SUMMARY_MAX_WORDS, SUMMARY_MIN_WORDS,
    TOPIC_SECTIONS, USER_AGENT,
)

log = logging.getLogger(__name__)

MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]


class SoeError(Exception):
    """The article could not be found, read or trusted."""


@dataclass(frozen=True)
class Edition:
    """One month's article: where it is and when RBI published it."""
    month: str          # "2026-08", the Bulletin's month
    article_id: str
    url: str
    pdf_url: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


# ═══════════════════════════════════════════
# FETCHING
# ═══════════════════════════════════════════

def build_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    })
    return s


def _request(session: requests.Session, method: str, url: str, **kwargs) -> str:
    """One page, with retries. Anything but a page of HTML is an error, not an empty string."""
    last: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = session.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
            resp.raise_for_status()
            text = resp.text
            if "text/html" not in resp.headers.get("Content-Type", "") or len(text) < 5000:
                raise SoeError(f"{url} did not return the Bulletin page "
                               f"({resp.headers.get('Content-Type')}, {len(text)} bytes)")
            return text
        except (requests.RequestException, SoeError) as exc:
            last = exc
            log.warning("RBI Bulletin fetch failed (attempt %d/%d): %s", attempt, MAX_ATTEMPTS, exc)
            if attempt < MAX_ATTEMPTS:
                time.sleep(PAUSE_SECONDS * attempt)
    raise SoeError(f"could not read {url}: {last}")


def _hidden_fields(page: str) -> dict[str, str]:
    """The ASP.NET state the Bulletin page needs back when asking for another month."""
    fields = {}
    for name in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION"):
        m = re.search(rf'id="{name}"\s+value="([^"]*)"', page)
        if m:
            fields[name] = m.group(1)
    if "__VIEWSTATE" not in fields:
        raise SoeError("the Bulletin page no longer carries __VIEWSTATE; the archive form has changed")
    return fields


def find_latest(session: requests.Session) -> Edition:
    """The newest published article, from the Bulletin's contents page."""
    page = _request(session, "GET", BULLETIN_URL)
    edition = _edition_from_contents(page)
    if edition is None:
        raise SoeError("the latest Bulletin contents page has no State of the Economy link")
    return edition


def find_month(session: requests.Session, month: str) -> Edition | None:
    """
    The article for one month ("2026-08"), through the Bulletin page's month archive.

    Returns None when that month's Bulletin carries no such article, which is a
    fact about the archive (it starts in November 2020), not a failure.
    """
    _check_month(month)
    year, mon = month.split("-")
    page = _request(session, "GET", BULLETIN_URL)
    latest = _edition_from_contents(page)
    if latest is not None and latest.month == month:
        return latest
    data = {
        **_hidden_fields(page),
        "__EVENTTARGET": "",
        "__EVENTARGUMENT": "",
        "hdnYear": year,
        "hdnMonth": str(int(mon)),
        "ddlSubSection": "0",
    }
    archive = _request(session, "POST", BULLETIN_URL, data=data)
    return _edition_from_contents(archive, month=month)


def fetch_article(session: requests.Session, edition: Edition, *, use_cache: bool = True,
                  pdf_file: Path | None = None) -> str:
    """Prefer validated HTML; fall back to the edition's PDF, never a CAPTCHA page.

    A supplied PDF is for a manual download when RBI blocks automated access.
    Briefing text is validated before caching or returning.
    """
    cached = CACHE_DIR / f"{edition.month}.html"
    error = "no HTML article linked"
    if not edition.url.lower().endswith(".pdf"):
        try:
            page = (cached.read_text(encoding="utf-8") if use_cache and cached.exists()
                    else _request(session, "GET", edition.url))
            parse_briefing(page, edition)
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cached.write_text(page, encoding="utf-8")
            return page
        except SoeError as exc:
            error = str(exc)
            log.warning("HTML article unavailable or unreadable: %s; trying PDF", exc)
    pdf_url = edition.pdf_url or (edition.url if edition.url.lower().endswith(".pdf") else None)
    if not pdf_url:
        raise SoeError(f"{error}; no PDF linked for {edition.month}")
    pdf_cache = CACHE_DIR / f"{edition.month}.pdf"
    if pdf_file is not None:
        payload = pdf_file.read_bytes()
    elif use_cache and pdf_cache.exists():
        payload = pdf_cache.read_bytes()
    else:
        payload = _request_pdf(session, pdf_url)
    from data.processors.rbi_soe_pdf import pdf_to_article
    page = pdf_to_article(payload, edition.month, pdf_url)
    parse_briefing(page, edition)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    pdf_cache.write_bytes(payload)
    return page


def _request_pdf(session: requests.Session, url: str) -> bytes:
    last = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT, headers={
                "Referer": BULLETIN_URL, "Accept": "application/pdf,*/*",
            })
            resp.raise_for_status()
            if not resp.content.startswith(b"%PDF-"):
                raise SoeError("RBI returned a non-PDF response (possibly a CAPTCHA). "
                               "Download the report in your browser and use --pdf-file with --month.")
            return resp.content
        except requests.RequestException as exc:
            last = exc
            if attempt < MAX_ATTEMPTS:
                time.sleep(PAUSE_SECONDS * attempt)
    raise SoeError(f"could not download {url}: {last}")


def _check_month(month: str) -> None:
    if not re.fullmatch(r"\d{4}-\d{2}", month or ""):
        raise SoeError(f"month must look like 2026-08, not {month!r}")
    if month < FIRST_EDITION:
        raise SoeError(f"State of the Economy starts in {FIRST_EDITION}; {month} is before it")


# ═══════════════════════════════════════════
# PARSERS — HTML in, RBI's own words and figures out
# ═══════════════════════════════════════════

def _soup(page: str) -> BeautifulSoup:
    return BeautifulSoup(page, "lxml")


def _edition_from_contents(page: str, month: str | None = None) -> Edition | None:
    """Find the State of the Economy link on a Bulletin contents page."""
    soup = _soup(page)
    # The article title can be plain text when RBI publishes only a PDF.
    for row in soup.find_all("tr"):
        cells = row.find_all(["td", "th"], recursive=False)
        if not cells or cells[0].get_text(" ", strip=True).casefold() != ARTICLE_TITLE.casefold():
            continue
        html_url = None
        pdf_url = None
        article_id = ""
        for link in row.find_all("a", href=True):
            url = urljoin(BULLETIN_URL, link["href"])
            host = urlparse(url).hostname or ""
            if host != "rbi.org.in" and not host.endswith(".rbi.org.in"):
                continue
            match = re.search(r"[?&]Id=(\d+)", url, re.I)
            if match:
                article_id = match.group(1)
                html_url = ARTICLE_URL.format(article_id=article_id)
            elif urlparse(url).path.lower().endswith(".pdf"):
                pdf_url = url
        if html_url or pdf_url:
            return Edition(month or _bulletin_month(page), article_id,
                           html_url or pdf_url, pdf_url)
    return None


def _bulletin_month(page: str) -> str:
    """"Reserve Bank of India Bulletin - August 2026" -> "2026-08"."""
    m = re.search(r"Bulletin\s*[-–]\s*([A-Z][a-z]+)\s+(\d{4})", page)
    if not m or m.group(1) not in MONTHS:
        raise SoeError("could not read which month this Bulletin is")
    return f"{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}"


def _article_table(page: str):
    """The table holding the article, found by its header cell."""
    soup = _soup(page)
    head = soup.find(lambda t: t.name == "b" and t.get_text(strip=True) == ARTICLE_TITLE)
    table = head.find_parent("table") if head else None
    if table is None:
        raise SoeError("this page is not a State of the Economy article")
    return table


def published_date(page: str) -> date:
    """The date RBI printed on the article ("Date : Aug 25, 2026")."""
    text = _article_table(page).get_text(" ", strip=True)
    m = re.search(r"Date\s*:\s*([A-Z][a-z]{2})\s+(\d{1,2}),\s*(\d{4})", text)
    if not m:
        raise SoeError("the article carries no publication date")
    return datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%b %d %Y").date()


def _paragraphs(table) -> list:
    """Body paragraphs and section headings, in the order they appear."""
    return [p for p in table.find_all("p")
            if "footnote" not in (p.get("class") or [])]


def _clean(node) -> str:
    """A paragraph as plain words: footnote markers and stray spaces removed."""
    for sup in node.find_all("sup"):
        sup.decompose()
    text = node.get_text(" ", strip=True)
    text = re.sub(r"\s+([,.;:)])", r"\1", text)      # the markup leaves gaps before punctuation
    text = re.sub(r"\(\s+", "(", text)
    return re.sub(r"\s+", " ", text).strip()


def mend_split_words(text: str, page: str) -> str:
    """
    Rejoin words RBI's page carries split, left over from the printed columns.

    The November 2026 article reads "pres-sures" and "In-dian" on the web page
    itself. A pair is joined only when the article prints it split once, prints
    the whole word at least twice, and never prints the second piece by itself.
    RBI's own hyphens ("south-west", "range-bound") fail one of these tests.
    """
    article = _article_table(page).get_text(" ", strip=True).lower()
    counts = Counter(re.findall(r"[a-z]+(?:-[a-z]+)*", article))

    def join(m: re.Match) -> str:
        first, second = m.groups()
        split = (counts[m.group(0).lower()] == 1 and counts[(first + second).lower()] >= 2
                 and not counts[second])
        return first + second if split else m.group(0)

    return re.sub(r"(?<![\w-])([A-Za-z]+)-([a-z]+)(?![\w-])", join, text)


def parse_summary(page: str) -> str:
    """
    The article's opening summary: RBI's own account of the month, verbatim.

    It is the first body paragraph, before the Introduction heading. A paragraph
    of an implausible length means the layout has changed, and that raises rather
    than putting the wrong text on the dashboard.
    """
    for para in _paragraphs(_article_table(page)):
        if para.get("class"):
            # The summary sits above the first heading (Introduction, or II.).
            # Reaching one first means the paragraph before it was not the
            # summary, and the next paragraph belongs to a section — quoting it
            # would put a section's opening line on the page as the month's
            # summary, so this stops instead.
            raise SoeError(f"the article reaches the heading {_clean(para)!r} before any "
                           "opening summary; the article's layout has changed")
        text = _clean(para)
        words = len(text.split())
        if words < 20:                               # the date line and other scraps
            continue
        if not (SUMMARY_MIN_WORDS <= words <= SUMMARY_MAX_WORDS):
            raise SoeError(f"the opening paragraph is {words} words, outside the expected "
                           f"{SUMMARY_MIN_WORDS}-{SUMMARY_MAX_WORDS}; the article's layout has changed")
        return text
    raise SoeError("the article has no opening summary")


def parse_conclusion(page: str) -> list[str]:
    """
    The concluding section, verbatim. Empty when an edition has none, which a
    few older editions do not.
    """
    out: list[str] = []
    seen_heading = False
    for para in _paragraphs(_article_table(page)):
        heading = bool(para.get("class"))
        text = _clean(para)
        if heading:
            if seen_heading:                          # the next section (Annex, References)
                break
            seen_heading = re.match(r"(?i)^[IVX]+\.?\s*conclu", text) is not None
            continue
        if seen_heading and len(text.split()) >= 20:
            out.append(text)
            if len(out) == CONCLUSION_MAX_PARAGRAPHS:
                break
    return out


def summary_sentences(summary: str) -> list[str]:
    """
    The summary as sentences, without cutting figures in half.

    "4.45 per cent" and "US$ 44.2 billion" carry full stops that a naive split
    turns into sentence breaks, which is how an early version of this parser
    reported CPI as "from 4."
    """
    guarded = re.sub(r"(\d)\.(\d)", "\\1\x00\\2", summary)
    guarded = re.sub(r"\b(US|Rs|No|Dr|Mr|vs|Prof)\.", "\\1\x00", guarded)
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z(])", guarded)
    return [p.replace("\x00", ".").strip() for p in parts if p.strip()]


def parse_topics(page: str) -> dict[str, str]:
    """
    Each section's opening verdict: {topic: RBI's first sentence under that heading}.

    Sections are used rather than the summary because they carry the month's
    figures in RBI's own sentence ("inflation increased marginally to 4.45 per
    cent (y-o-y) in July 2026 from 4.38 per cent in June"), and because the
    summary is already shown in full above. Only the chart pointers RBI writes
    for its own readers are removed; nothing else in the sentence is touched.
    """
    topics: dict[str, str] = {}
    heading: str | None = None
    for para in _paragraphs(_article_table(page)):
        text = _clean(para)
        if para.get("class"):
            heading = text
            continue
        if heading is None:
            continue
        label = next((name for name, pattern in TOPIC_SECTIONS if re.search(pattern, heading)), None)
        if label is None or label in topics:
            continue
        sentence = re.sub(CHART_REFERENCE, "", summary_sentences(text)[0]).strip()
        if len(sentence.split()) >= CHANGES_MIN_WORDS:
            topics[label] = mend_split_words(sentence, page)
    return topics


def compare_editions(page: str, month: str, previous_page: str, previous_month: str) -> list[dict]:
    """
    What RBI said about each topic this month, beside what it said last month.

    Only topics both editions cover are returned, in the order of SUMMARY_TOPICS,
    and both sides are quoted verbatim. Nothing here decides whether a topic got
    better or worse: the two sentences say that, in RBI's words.
    """
    now, before = parse_topics(page), parse_topics(previous_page)
    changes = []
    for label, _ in TOPIC_SECTIONS:
        if label in now and label in before and now[label] != before[label]:
            changes.append({
                "topic": label,
                "now": now[label],
                "now_month": month,
                "before": before[label],
                "before_month": previous_month,
            })
    return changes[:CHANGES_MAX]


def parse_briefing(page: str, edition: Edition) -> dict:
    """Everything the India tab shows from one edition."""
    published = published_date(page)
    if edition.month != f"{published:%Y-%m}":
        raise SoeError(f"the {edition.month} article is dated {published}; "
                       "the archive and the article disagree")
    return {
        "month": edition.month,
        "published": published.isoformat(),
        "url": (_soup(page).find("meta", attrs={"name": "soe-source"}) or {}).get("content", edition.url),
        "summary": mend_split_words(parse_summary(page), page),
        "conclusion": [mend_split_words(p, page) for p in parse_conclusion(page)],
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }
