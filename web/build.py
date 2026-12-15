"""Build the Monetaria web edition into web/dist/: the Global (index.html),
India (india.html), RBI Sentinel (rbi.html) and About (about.html) pages.

Each page is one self-contained file: the stylesheet, the chart scripts, its
data from web/data/ and the wordmark are written into it, so it works from any
static host, or opened straight from disk. A page whose data file is missing is
skipped, and the tab bar leaves it out.

    PYTHONPATH=. .venv/bin/python web/export_weekly.py   # Weekly data
    PYTHONPATH=. .venv/bin/python web/export_india.py    # India data
    PYTHONPATH=. .venv/bin/python web/export_rbi.py      # RBI Sentinel data
    PYTHONPATH=. .venv/bin/python web/export_about.py    # About page (config/resources.py, Substack)
    PYTHONPATH=. .venv/bin/python web/build.py           # write the pages

The footer and byline read config/resources.py, the file the Streamlit app's
footer reads, so a link changed there changes on both sites.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
sys.path.insert(0, str(ROOT))

from config import resources  # noqa: E402
from web.lead import global_headline  # noqa: E402

AUTHOR = "Shreyas Urgunde"
AUTHOR_URL = "https://shreyasxi.github.io/"
SITE_URL = "https://shreyasxi.github.io/the-economics-hub/"
# What a shared link to the site shows (WhatsApp, LinkedIn, X, Slack, a browser's share sheet).
SITE_TITLE = "Monetaria | Global macro, markets and RBI policy"
SITE_DESCRIPTION = "An automated platform that tracks key global macro indicators and the RBI’s monetary policy sentiment."
# The image a shared link shows, drawn by social_card.py and committed; copied into dist.
SOCIAL_CARD = WEB / "src" / "img" / "social.png"
# The Streamlit footer's "Email me" link, in the footer's Connect column. The
# owner chose to show it (13 Dec 2026); set False to take it off.
SHOW_EMAIL = True
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def wordmark() -> tuple[str, str]:
    """The Economics Hub wordmark as symbol contents that take the text colour."""
    svg = (WEB / "public" / "img" / "wordmark.svg").read_text()
    viewbox = re.search(r'viewBox="([^"]+)"', svg).group(1)
    body = svg[svg.index(">", svg.index("<svg")) + 1: svg.rindex("</svg>")]
    body = re.sub(r"<metadata>.*?</metadata>", "", body, flags=re.S)
    body = re.sub(r"<style[^>]*>.*?</style>", "", body, flags=re.S)   # its global * rule would restyle the page
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = body.replace("#6b7280", "currentColor").replace("#6B7280", "currentColor")
    return viewbox, re.sub(r"\s+", " ", body).strip()


def portrait() -> str | None:
    """The author's photo for the About page: web/src/img/author.jpg, cropped to a
    head-and-shoulders 4:5 portrait, resized and inlined as a data URI. The crop is
    set in fractions of the photo, so a replacement photo framed the same way works."""
    src = WEB / "src" / "img" / "author.jpg"
    if not src.exists():
        return None
    import base64
    import io

    from PIL import Image, ImageOps

    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    w, h = im.size
    cw = round(w * 0.78)
    ch = min(round(cw * 5 / 4), h)
    left = round((w - cw) * 0.48)
    top = round(h * 0.05)
    im = im.crop((left, top, left + cw, min(top + ch, h))).resize((400, 500), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def token_css() -> str:
    """CSS custom properties for both themes, straight from design/tokens.json."""
    tok = json.loads((ROOT / "design" / "tokens.json").read_text())
    names = {"surface": "paper", "ink": "ink", "ink_secondary": "ink2", "ink_muted": "mut", "ink_faint": "faint",
             "grid": "grid", "rule": "rule", "rule_light": "rule2", "row_alt": "wash", "accent": "acc"}
    out = []
    for mode, sel in (("light", ":root"), ("dark", ':root[data-theme="dark"]')):
        v = {names[k]: c for k, c in tok["color"][mode].items() if k in names}
        v.update({f"s{i + 1}": c for i, c in enumerate(tok["series"][mode])})
        v.update({f"c{i + 1}": c for i, c in enumerate(tok["context"][mode])})
        v.update(tok["gain_loss"][mode])
        if mode == "light":
            v.update({f"x{i + 1}": c for i, c in enumerate(tok["series_extra"]["light"])})
        out.append(sel + " { " + " ".join(f"--{k}: {c.lower()};" for k, c in v.items()) + " }")
    return "/* Generated from design/tokens.json */\n" + "\n".join(out) + "\n"


def script_json(obj) -> str:
    """JSON safe to place inside a <script> element."""
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")


DESKS = [
    {"id": "weekly", "name": "Global", "href": "index.html", "data": "weekly.json", "js": ["world.js", "weekly.js"],
     "extra": {"world": "world.json"}},
    {"id": "india", "name": "India", "href": "india.html", "data": "india.json", "js": ["india.js"]},
    {"id": "rbi", "name": "RBI Sentinel", "href": "rbi.html", "data": "rbi.json", "js": ["rbi.js"]},
    {"id": "about", "name": "About", "href": "about.html", "data": "about.json", "js": ["about.js"]},
]


def _link(label: str, href: str, internal: bool = False) -> str:
    label = html.escape(label)
    if internal:
        return f'<a href="{html.escape(href, quote=True)}">{label}</a>'
    return f'<a href="{html.escape(href, quote=True)}" target="_blank" rel="noopener">{label}<span class="ext" aria-hidden="true">↗</span></a>'


def footer_html(available: list[dict]) -> str:
    """The footer on every page: brand and tagline, three columns of links, and the legal line."""
    cols = dict(resources.FOOTER_COLUMNS)
    sections = [_link(d["name"], d["href"], internal=True) for d in available]
    sections.append(_link("Live dashboard", SITE_URL, internal=True))
    project = []
    for label, href in cols.get("The project", []):
        if href.startswith("/research"):          # Streamlit's Research & About page lives on About here
            project.append(_link(label, "about.html" + ("#methods" if "methods" in href else ""), internal=True))
        elif href.startswith("https://"):
            project.append(_link(label, href))
    connect = [_link(label, href, internal=href.startswith("mailto:")) for label, href in cols.get("Connect", [])
               if href.startswith("https://") or (SHOW_EMAIL and href.startswith("mailto:"))]
    col = lambda title, items: (f'<nav class="fcol" aria-label="{html.escape(title)}"><h2>{html.escape(title)}</h2><ul>'
                                + "".join(f"<li>{x}</li>" for x in items) + "</ul></nav>")
    licence, licence_url = resources.FOOTER_LICENCE
    return (
        '<div class="ftop">'
        '<div class="fbrand">'
        '<a class="brand" href="index.html">Monetaria</a>'
        f'<p>{html.escape(resources.FOOTER_TAGLINE)}</p>'
        f'<a class="subbtn" href="{html.escape(resources.FOOTER_SUBSCRIBE, quote=True)}" target="_blank" rel="noopener">'
        'Subscribe on Substack<span aria-hidden="true">↗</span></a>'
        '</div>'
        + col("Sections", sections) + col("The project", project) + col("Connect", connect) +
        '</div>'
        '<div class="fbottom">'
        f'<p>&copy; {date.today().year} {html.escape(AUTHOR)}. Charts and code are licensed '
        f'{_link(licence, licence_url)}. {html.escape(resources.FOOTER_LEGAL)}</p>'
        '<a class="fup" href="#top">Back to top <span aria-hidden="true">↑</span></a>'
        '</div>'
    )


def long_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def written(page: str) -> dict:
    """The owner's own words for a page while web/content/headlines.json has some in date, else nothing: the
    headline then comes from the data (lead.py for Global, the page's script for India and RBI Sentinel)."""
    path = WEB / "content" / "headlines.json"
    own = (json.loads(path.read_text()) if path.exists() else {}).get(page) or {}
    if own.get("headline") and (own.get("until") or "") >= date.today().isoformat():
        return {"headline": own["headline"], "standfirst": own.get("standfirst") or ""}
    return {}


def weekly_page(data: dict) -> dict:
    content = written("weekly")
    friday = date.fromisoformat(data["edition"]["week_to"])
    return dict(
        # The home page: a shared link shows the site, not the week's headline.
        title=SITE_TITLE, headline=content.get("headline") or global_headline(data), content=content, description=SITE_DESCRIPTION,
        standfirst=content.get("standfirst", ""),
        dateline=f"Week to Friday {long_date(friday)}", desk_name="Global", kicker="This week",
        motto="Automated tracking of key developments in global markets, central banks and the world economy",
        notes_title="How these figures are made",
        footnote="",
        search="Monetaria Global, a markets and world-economy research note with interactive charts of equities, Treasury and global yields, credit spreads, "
               "volatility, financial stress, commodities, currencies, central-bank policy rates, US inflation, jobs and liquidity, "
               "inflation in 45 economies, OECD leading indicators, valuations and country risk premiums. Readers hover for exact values, change time "
               "ranges, re-rank markets by horizon and compare markets on indexed lines. Set like a broadsheet, with serif "
               "headlines, numbered figures and light and dark themes.")


def india_page(data: dict) -> dict:
    month = date.fromisoformat(data["edition"]["month"] + "-01")
    edition = f"{MONTHS[month.month - 1]} {month.year}"
    content = written("india")
    return dict(
        title=f"{content.get('headline', f'India, {edition}')} | Monetaria India", headline=content.get("headline", f"The Indian economy, {edition}"), content=content,
        share_title="India | Monetaria",
        description=f"Growth, inflation, money and liquidity, the rupee, equity markets, public finances and consumer "
                    f"confidence in India: interactive charts from official RBI, MoSPI, NSE and CAG data, {edition} edition.",
        standfirst=content.get("standfirst", ""), dateline=f"{edition} edition", desk_name="India", kicker="India this month",
        motto="Independent research on India’s economy, markets and public finances",
        notes_title="Where these figures come from",
        footnote="",
        search="Monetaria India, a monthly research note on the Indian economy with interactive charts of PMI, industrial "
               "production, GVA, CPI inflation and its drivers, money-market rates and banking liquidity, forex reserves, "
               "trade, the rupee's REER, NSE equity flows and valuations, GST and fiscal accounts, and RBI household surveys. "
               "Readers hover for values, change ranges and compare series.")


def rbi_page(data: dict) -> dict:
    last = data["cycles"][-1]
    d = date.fromisoformat(last["cycle"])
    content = written("rbi")
    return dict(
        title=f"{content.get('headline', f'MPC meeting of {long_date(d)}')} | Monetaria RBI Sentinel", headline=content.get("headline", "RBI Sentinel"), content=content,
        share_title="RBI Sentinel | Monetaria",
        description="The hawkish or dovish tone of every RBI Monetary Policy Committee document since October 2016, scored "
                    "and set against each rate decision, with an archive of every meeting.",
        standfirst=content.get("standfirst", ""), dateline=f"Latest MPC meeting {long_date(d)}", desk_name="RBI Sentinel", kicker="RBI Sentinel",
        motto="The tone of every Monetary Policy Committee document since 2016",
        notes_title="How the Sentinel scores the RBI",
        footnote="RBI Sentinel scores are quantitative estimates of the language, for research.",
        search="RBI Sentinel, a tracker of the Reserve Bank of India's monetary policy tone. It scores every MPC Resolution, "
               "Minutes and Governor's Statement since 2016 on a hawkish to dovish scale, charts the tone against the repo rate, "
               "breaks it into five sub-dimensions and keeps an archive of every meeting's summary and documents.")


def about_page(data: dict) -> dict:
    return dict(
        title=f"About Monetaria | {AUTHOR}", headline="About Monetaria", content={},
        description=f"Monetaria is a global macro and cross-asset monitor researched and maintained by {AUTHOR}: "
                    "what it is, the newsletter behind it, how its figures are made and the data it draws on.",
        standfirst=f"A global macro and cross-asset monitor, researched and maintained by {AUTHOR}. It follows markets, "
                   "the world economy, India and the tone of every RBI policy meeting since 2016, and sits behind "
                   "The Economics Hub newsletter.",
        # No masthead on About: the page opens on its own title.
        masthead=False, dateline="", desk_name="About", kicker="", motto="",
        notes_title="", footnote="", inside="On this page",
        search=f"About Monetaria, a global macro and cross-asset monitor by {AUTHOR}: the project in the author's words, "
               "The Economics Hub newsletter on Substack, the methods behind each page, and a guide to the data sources used "
               "and worth knowing for global macro, markets and India.")


def main() -> None:
    from jinja2 import Environment

    viewbox, mark = wordmark()
    css = token_css() + (WEB / "src" / "css" / "monetaria.css").read_text()
    charts_js = (WEB / "src" / "js" / "charts.js").read_text()
    page_js = (WEB / "src" / "js" / "page.js").read_text()
    template = Environment(autoescape=False).from_string((WEB / "src" / "page.html").read_text())
    builders = {"about": about_page, "weekly": weekly_page, "india": india_page, "rbi": rbi_page}
    available = [d for d in DESKS if (WEB / "data" / d["data"]).exists()]
    for desk in available:
        data = json.loads((WEB / "data" / desk["data"]).read_text())
        for key, name in desk.get("extra", {}).items():
            if (WEB / "data" / name).exists():
                data[key] = json.loads((WEB / "data" / name).read_text())
        if desk["id"] == "about":
            data["portrait"] = portrait()
        meta = builders[desk["id"]](data)
        page = template.render(
            desk=desk["id"], desks=available, desk_js="\n".join((WEB / "src" / "js" / f).read_text() for f in desk["js"]),
            title=html.escape(meta["title"]), headline=html.escape(meta["headline"]),
            share_title=html.escape(meta.get("share_title", meta["title"])),
            url=SITE_URL + ("" if desk["href"] == "index.html" else desk["href"]),
            image=SITE_URL + SOCIAL_CARD.name if SOCIAL_CARD.exists() else "",
            image_alt=html.escape(f"Monetaria. {SITE_DESCRIPTION} Researched and maintained by {AUTHOR}."),
            description=html.escape(meta["description"]), standfirst=html.escape(meta["standfirst"]),
            dateline=html.escape(meta["dateline"]), desk_name=html.escape(meta["desk_name"]),
            kicker=html.escape(meta["kicker"]), motto=html.escape(meta["motto"]), masthead=meta.get("masthead", True),
            notes_title=html.escape(meta["notes_title"]), footnote=html.escape(meta.get("footnote", "")),
            search=html.escape(meta["search"]), footer=footer_html(available), inside_title=html.escape(meta.get("inside", "In this edition")),
            author=html.escape(AUTHOR), author_url=AUTHOR_URL, subscribe=resources.FOOTER_SUBSCRIBE,
            css=css, charts_js=charts_js, page_js=page_js,
            data=script_json(data), content=script_json(meta["content"]),
            wordmark=mark, wordmark_viewbox=viewbox,
        )
        out = WEB / "dist" / desk["href"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page)
        print(f"Wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1024:.0f} KB)")
    if SOCIAL_CARD.exists():
        shutil.copyfile(SOCIAL_CARD, WEB / "dist" / SOCIAL_CARD.name)


if __name__ == "__main__":
    main()
