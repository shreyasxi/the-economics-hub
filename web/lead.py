"""The Global page's headline for the week, written by rules from the page's own data.

No AI and no cost: the same data always gives the same words. A headline has up
to two parts. The first is a major central bank's move, when there was one. The
second is what US equities, Treasuries and credit did together, or the market
that moved furthest against its own typical week (the size used in the "What
moved" figure). India and RBI Sentinel write theirs in india.js and rbi.js.
"""

from __future__ import annotations

from datetime import date

SMALL, LARGE, RARE = 0.5, 1.0, 1.5        # weekly moves, as multiples of a typical week
BANKS = {"fed": "the Fed", "ecb": "the ECB", "boj": "the Bank of Japan", "boe": "the Bank of England", "pboc": "China’s central bank"}
# What each market is called, the words for a rise and a fall, and whether its move is in % or bp.
NAMES = {"sp500": ("US equities", "rise", "fall", "%"), "brent": ("oil", "rises", "falls", "%"), "gold": ("gold", "rises", "falls", "%"),
         "dxy": ("the dollar", "strengthens", "weakens", "%"), "btc": ("bitcoin", "rises", "falls", "%"),
         "us_10y": ("long Treasury yields", "rise", "fall", "bp"), "us_hy": ("US credit spreads", "widen", "narrow", "bp")}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def series(r: dict | None) -> list[tuple[date, float]]:
    """A packed series (first date plus day gaps) as (date, value) pairs."""
    if not r or not r.get("v"):
        return []
    n, out = date.fromisoformat(r["d0"]).toordinal(), []
    for gap, v in zip(r["dd"], r["v"]):
        n += gap
        if v is not None:
            out.append((date.fromordinal(n), v))
    return out


def readings(w: dict) -> dict[str, dict]:
    """Each market's week: its move, that move as a multiple of a typical week, and the last week as large."""
    if w["signals"]["week"]["to"] != w["edition"]["week_to"]:
        return {}
    out = {r["id"]: {"move": r["move"], "multiple": r["multiple"], "since": r.get("since")}
           for r in w["signals"]["rows"] if r["id"] in NAMES and r.get("multiple") is not None}
    # The signals are measured before FRED posts Friday's credit spread, so take the page's own.
    row = next((r for r in w["signals"]["rows"] if r["id"] == "us_hy"), None)
    hy = series(next((r for r in (w.get("credit") or {}).get("series", []) if r["id"] == "hy"), None))
    ends = [next((v for d, v in reversed(hy) if d <= date.fromisoformat(w["edition"][k])), None) for k in ("week_from", "week_to")]
    if row and row.get("typical") and None not in ends:
        move = ends[1] - ends[0]
        out["us_hy"] = {"move": move, "multiple": move / row["typical"], "since": None}
    return out


def policy(banks: list[dict], start: date, end: date) -> str:
    """'The Fed raises rates 25 bp', for the one or two largest central banks that moved in the week."""
    moved = []
    for key, name in BANKS.items():
        m = next((b.get("last_move") for b in banks if b["id"] == key), None)
        if m and m.get("bps") and start < date.fromisoformat(m["date"]) <= end:
            moved.append((name, m["bps"]))
    if not moved:
        return ""
    verb = lambda bps, many=False: ("raise" if bps > 0 else "cut") + ("" if many else "s")
    (a, x), rest = moved[0], moved[1:]
    if not rest:
        return f"{a} {verb(x)} rates {abs(x):g} bp"
    b, y = rest[0]
    return f"{a} and {b} {verb(x, True)} rates" if (x > 0) == (y > 0) else f"{a} {verb(x)} rates and {b} {verb(y)} them"


def size(k: str, r: dict, end: date) -> str:
    """'US equities fall 6.2%, the most since April 2025': the date only when no week in six months was as large."""
    name, up, down, unit = NAMES[k]
    text = f"{name} {up if r['move'] > 0 else down} " + (f"{abs(r['move']):.1f}%" if unit == "%" else f"{abs(r['move']):.0f} bp")
    if abs(r["multiple"]) >= RARE and r.get("since"):
        d = date.fromisoformat(r["since"])
        if (end - d).days > 182:
            text += f", the most since {MONTHS[d.month - 1]} {d.year}"
    return text


def together(m: dict[str, dict], end: date) -> str:
    """Equities, Treasuries and credit in one clause. Their directions together say more than any one of them."""
    way = lambda k: 0 if abs(m.get(k, {}).get("multiple", 0)) < SMALL else (1 if m[k]["move"] > 0 else -1)
    eq, yld, spread = way("sp500"), way("us_10y"), way("us_hy")
    if eq and abs(m["sp500"]["multiple"]) >= RARE and ", the most" in size("sp500", m["sp500"], end):
        return size("sp500", m["sp500"], end)
    if eq < 0 and yld > 0:
        return "US equities and Treasuries fall together"
    if eq > 0 and yld < 0:
        return "US equities and Treasuries rise together"
    both = eq and spread == -eq                                    # credit moved the same way as equities
    if eq and yld:
        return (f"US equities and credit {'weaken' if eq < 0 else 'strengthen'}" if both else f"US equities {'fall' if eq < 0 else 'rise'}") \
            + f" while Treasuries {'gain' if yld < 0 else 'slip'}"
    if eq:
        return size("sp500", m["sp500"], end) + (f" and credit spreads {'widen' if spread > 0 else 'narrow'}" if both else "")
    if yld:
        return size("us_10y", m["us_10y"], end)
    return size("us_hy", m["us_hy"], end) if spread else ""


def compose(m: dict[str, dict], banks: list[dict], start: date, end: date) -> str:
    """The headline, or '' when there is nothing to measure."""
    if not m:
        return ""
    cap = lambda s: s[:1].upper() + s[1:]
    bank, core = policy(banks, start, end), together(m, end)
    other = max((k for k in ("brent", "gold", "dxy", "btc") if k in m), key=lambda k: abs(m[k]["multiple"]), default=None)
    far = abs(m[other]["multiple"]) if other else 0
    extra = size(other, m[other], end) if far >= LARGE else ""
    if bank:
        return cap(f"{bank}; {core or extra}" if core or extra else f"{bank} in a quiet week for markets")
    if core and not extra and len(core) < 35 and far >= SMALL:     # one short fact is thin: add the next market
        extra = size(other, m[other], end)
    if core and extra:
        # The rarer move goes first, and only the first carries its "most since".
        lead = max(abs(m[k]["multiple"]) for k in ("sp500", "us_10y", "us_hy") if k in m)
        first, second = (extra, core) if far >= RARE and far > lead else (core, extra)
        return cap(f"{first}; {second.split(', the most since')[0]}")
    if core or extra:
        return cap(core or f"{extra}; US equities and Treasuries barely move")
    top = max(m, key=lambda k: abs(m[k]["multiple"]))
    return cap(f"a quiet week: {size(top, m[top], end)}")


def global_headline(w: dict) -> str:
    start, end = (date.fromisoformat(w["edition"][k]) for k in ("week_from", "week_to"))
    return compose(readings(w), w.get("central_banks") or [], start, end) or "The week in markets"


if __name__ == "__main__":
    import json
    from pathlib import Path
    print(global_headline(json.loads((Path(__file__).parent / "data" / "weekly.json").read_text())))
