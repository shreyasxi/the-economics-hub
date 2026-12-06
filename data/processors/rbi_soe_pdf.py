"""Convert text-based RBI article PDFs to validated briefing parser input."""
from __future__ import annotations

from datetime import datetime
from html import escape
import re

import fitz

from data.processors.rbi_soe import SoeError
from config.soe_settings import ARTICLE_TITLE


def _text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("\u00ad", "")).strip()


def pdf_to_article(payload: bytes, month: str, source_url: str) -> str:
    if not payload.startswith(b"%PDF-"):
        raise SoeError("not a PDF: RBI may have returned a CAPTCHA page")
    # RBI article filenames carry their publication date, not the data month.
    # RBI shortened the article prefix from ARTICLE to ART in November 2026.
    stamp = re.search(r"(?:ARTICLE|ART)(\d{8})", source_url, re.I)
    if not stamp:
        raise SoeError("PDF URL has no identifiable RBI publication date")
    try:
        published = datetime.strptime(stamp.group(1), "%d%m%Y")
    except ValueError as exc:
        raise SoeError("invalid publication date in RBI PDF URL") from exc
    if published.strftime("%Y-%m") != month:
        raise SoeError("PDF publication date does not match the requested edition")
    try:
        return _extract(payload, source_url, published)
    except SoeError:
        raise
    except Exception as exc:
        raise SoeError(f"could not extract RBI PDF: {exc}") from exc


def _prose(doc):
    """Reassemble body-size lines into paragraphs across columns and pages.

    RBI exports some paragraphs as one PDF block per line. Indentation marks a
    new paragraph; a column or page break does not. Smaller chart/footnote text
    is excluded, as are chart/table captions and running headers.
    """
    from collections import Counter
    sizes = Counter()
    for block in doc[0].get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                if 9 <= span["size"] <= 14:
                    sizes[round(span["size"])] += len(span["text"])
    if not sizes:
        raise SoeError("PDF has no readable body text")
    body_size = sizes.most_common(1)[0][0]
    paragraphs, pending = [], []
    def flush():
        if pending:
            text = ""
            for part in pending:
                text += ("" if not text or text.endswith("-") else " ") + part
            paragraphs.append(f"<p>{escape(text)}</p>")
            pending.clear()
    for page in doc:
        lines = []
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                full_text = _text("".join(s["text"] for s in line["spans"]))
                is_heading = re.fullmatch(r"(?:[IVX]+\.\s*)?(?:Introduction|Conclusion)|Annex(?:ure)?|References", full_text, re.I)
                spans = [s for s in line["spans"] if abs(s["size"]-body_size) < 0.6 or is_heading
                         or (s["flags"] & 1 and s["text"].strip() in {"st", "nd", "rd", "th"})]
                if not spans:
                    continue
                text = _text("".join(s["text"] for s in spans))
                if not text or text.rstrip("*").casefold() == ARTICLE_TITLE.casefold():
                    continue
                if re.match(r"(?i)^(RBI Bulletin|ARTICLE$|(?:Annex )?(?:Chart|Table)\s+[A-Z0-9])", text):
                    continue
                lines.append((line["bbox"], text, spans))
        # Left/right columns are determined by the line's left edge.
        lines.sort(key=lambda item: (item[0][0] >= page.rect.width/2, item[0][1]))
        # Fully justified text can be exported as separate word-sized lines.
        # Rejoin a baseline before using indentation to detect paragraphs.
        joined = []
        for bbox, text, spans in lines:
            if joined:
                prev, old_text, old_spans = joined[-1]
                if ((prev[0] >= page.rect.width/2) == (bbox[0] >= page.rect.width/2)
                        and abs(prev[1] - bbox[1]) < 1 and bbox[0] >= prev[2]-1):
                    joined[-1] = ((prev[0], min(prev[1], bbox[1]), bbox[2], max(prev[3], bbox[3])),
                                  old_text + " " + text, old_spans + spans)
                    continue
            joined.append((bbox, text, spans))
        lines = joined
        bases = {}
        for bbox, _, _ in lines:
            col = bbox[0] >= page.rect.width/2
            bases[col] = min(bases.get(col, bbox[0]), bbox[0])
        for bbox, text, spans in lines:
            heading = (re.fullmatch(r"(?:[IVX]+\.\s*)?(?:Introduction|Conclusion)|Annex(?:ure)?|References", text, re.I)
                       or (len(text.split()) < 14 and all("Bold" in s["font"] for s in spans)))
            if heading:
                flush()
                paragraphs.append(f'<p class="head">{escape(text)}</p>')
                if re.fullmatch(r"Annex(?:ure)?|References", text, re.I):
                    return paragraphs
            else:
                col = bbox[0] >= page.rect.width/2
                if bbox[0] - bases[col] > 10 and pending:
                    flush()
                pending.append(text)
    flush()
    return paragraphs


def _extract(payload, source_url, published):
    with fitz.open(stream=payload, filetype="pdf") as doc:
        if not doc.page_count:
            raise SoeError("empty RBI PDF")
        first = doc[0].get_text()
        if ARTICLE_TITLE.casefold() not in _text(first).casefold():
            raise SoeError("PDF is not a State of the Economy article")
        if not re.search(published.strftime("%B") + r"\s+" + published.strftime("%Y"), _text(first), re.I):
            raise SoeError("PDF's printed Bulletin month does not match its URL")
        paragraphs = _prose(doc)
    if not any(re.search(r">(?:I\.\s*)?Introduction<", p, re.I) for p in paragraphs):
        raise SoeError("PDF introduction heading not recognised; cannot safely identify its summary")
    return (f'<meta name="soe-source" content="{escape(source_url, quote=True)}">'
            f'<table><tr><td><b>{ARTICLE_TITLE}</b>'
            f'<p>Date : {published:%b %d, %Y}</p>' + "".join(paragraphs) + "</td></tr></table>")
