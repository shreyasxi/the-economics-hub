"""Draw the preview card that a shared link to Monetaria shows: web/src/img/social.png.

WhatsApp, LinkedIn, X and Slack show this image with the link (og:image). It is set
like the site's masthead: the nameplate in Newsreader over the thick-over-thin double
rule, the site's description, and the byline, in the light theme's colours from
design/tokens.json. build.py copies the image into web/dist; nothing here runs in
the workflow.

Run it by hand when the words on the card change, then commit the image:

    PYTHONPATH=. .venv/bin/python web/social_card.py

Newsreader is fetched once from Google Fonts' repository (OFL) into web/.fonts/,
which git ignores; Inter comes from TeX Live if it is installed, otherwise from the
same repository.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
sys.path.insert(0, str(WEB))

from build import AUTHOR, SITE_DESCRIPTION  # noqa: E402

OUT = WEB / "src" / "img" / "social.png"
FONTS = WEB / ".fonts"
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
SOURCES = {
    "Newsreader[opsz,wght].ttf": GF + "newsreader/Newsreader%5Bopsz%2Cwght%5D.ttf",
    "Newsreader-Italic[opsz,wght].ttf": GF + "newsreader/Newsreader-Italic%5Bopsz%2Cwght%5D.ttf",
    "Inter[opsz,wght].ttf": GF + "inter/Inter%5Bopsz%2Cwght%5D.ttf",
}
TEX_INTER = Path("/usr/local/texlive/2026/texmf-dist/fonts/opentype/public/inter")

W, H = 1200, 630
MARGIN = 84


def font_file(name: str) -> Path:
    path = FONTS / name
    if not path.exists():
        FONTS.mkdir(exist_ok=True)
        print(f"Fetching {name}")
        with urllib.request.urlopen(SOURCES[name], timeout=60) as r:
            path.write_bytes(r.read())
    return path


def newsreader(size: int, weight: int, italic: bool = False) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(font_file(f"Newsreader{'-Italic' if italic else ''}[opsz,wght].ttf")), size)
    # Optical size follows the type size, within the font's range, as browsers set it.
    f.set_variation_by_axes([weight if a["name"] == b"Weight" else max(a["minimum"], min(a["maximum"], size))
                             for a in f.get_variation_axes()])
    return f


def inter(size: int, weight: str = "Regular") -> ImageFont.FreeTypeFont:
    tex = TEX_INTER / f"Inter-{weight}.otf"
    if tex.exists():
        return ImageFont.truetype(str(tex), size)
    f = ImageFont.truetype(str(font_file("Inter[opsz,wght].ttf")), size)
    wght = {"Regular": 400, "Medium": 500, "SemiBold": 600}[weight]
    f.set_variation_by_axes([wght if a["name"] == b"Weight" else max(a["minimum"], min(a["maximum"], size))
                             for a in f.get_variation_axes()])
    return f


def tracked(draw: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, font, fill: str, tracking: float) -> None:
    """Text with letter-spacing, keeping the font's own kerning: each letter sits where the
    whole string up to it ends, plus the tracking so far."""
    x, y = xy
    for i, ch in enumerate(text):
        draw.text((x + font.getlength(text[:i]) + tracking * i, y), ch, font=font, fill=fill, anchor="ls")


def wrap(text: str, font, width: float) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if font.getlength(trial) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + [line]


def main() -> None:
    c = json.loads((ROOT / "design" / "tokens.json").read_text())["color"]["light"]
    paper, ink, ink2, mut, grid = c["surface"], c["ink"], c["ink_secondary"], c["ink_muted"], c["grid"]

    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)

    # The nameplate, tracked in by 3% as on the site, over the double rule.
    name = newsreader(178, 600)
    tracked(d, (MARGIN - 4, 228), "Monetaria", name, ink, -0.03 * 178)
    d.rectangle([MARGIN, 262, W - MARGIN, 265], fill=ink)
    d.rectangle([MARGIN, 270, W - MARGIN, 271], fill=ink)

    # What the site is, in the serif.
    desc = newsreader(42, 400)
    y = 344
    for line in wrap(SITE_DESCRIPTION, desc, W - 2 * MARGIN):
        d.text((MARGIN, y), line, font=desc, fill=ink, anchor="ls")
        y += 56

    # The byline and the three desks, below a light rule.
    d.rectangle([MARGIN, 492, W - MARGIN, 492], fill=grid)
    by, who = inter(24), inter(24, "SemiBold")
    lead = "Researched and maintained by "
    d.text((MARGIN, 542), lead, font=by, fill=ink2, anchor="ls")
    d.text((MARGIN + by.getlength(lead), 542), AUTHOR, font=who, fill=ink, anchor="ls")
    desks = newsreader(27, 400, italic=True)
    d.text((W - MARGIN, 542), "Global  ·  India  ·  RBI Sentinel", font=desks, fill=ink2, anchor="rs")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, optimize=True)
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
