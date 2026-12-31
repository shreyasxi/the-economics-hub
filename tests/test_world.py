"""
World tab regression tests.

  * US CPI YoY was published as 3.71% for Aug 2026 when it was 3.35%: FRED has
    no October 2025 CPI, and counting 12 rows back crossed the gap.
  * UK CPI from FRED had stopped in March 2025 but kept appearing as current.
  * The BoJ's 18 Sep 2026 hike was missing for a week: BIS runs about a week
    behind, so rates are now also read from the banks' own announcements.

No network: fetchers are exercised with canned responses.

Run:  python tests/test_world.py      (or: python -m pytest tests/test_world.py -q)
"""
from __future__ import annotations

import csv
import ast
import io
import sys
import tempfile
import warnings
import zipfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import data.processors.world_snapshot as ws
from config.macro_settings import CPI_RELATIVE_IMPORTANCE
from config.world_settings import CENTRAL_BANKS, MANUAL_FIELDS
from data.processors.world_manual_entry import HEADER, ManualDataError, load_rows, validate_row
from generate_macro import _spread_labels_centred, cpi_contributions, monotone_curve, report_problems, weekly_average, write_snapshot


def _monthly(values: dict) -> pd.Series:
    return pd.Series({pd.Timestamp(k + "-01"): v for k, v in values.items()})


def test_japan_cpi_is_automatic_and_source_failures_are_reported():
    today = date(2026, 10, 9)
    problems = []
    cell = ws._cell("JP", "cpi_yoy", _monthly({"2026-07": 1.8, "2026-08": 1.9}),
                    today, kind="month", compare="month", problems=problems)
    assert cell["period"] == "2026-08" and cell["change"] == .1
    assert cell["status"] == "ok" and not cell["manual"] and not problems
    for series, status in [(None, "unavailable"), (_monthly({"2026-01": 1.9}), "stale")]:
        problems = []
        cell = ws._cell("JP", "cpi_yoy", series, today, kind="month", problems=problems)
        assert cell["status"] == status and not cell["manual"] and problems


def test_scoreboard_cpi_reads_both_classifications_without_filling_gaps(monkeypatch):
    from data.fetchers.world_inflation import FLOWS
    calls = []
    def fetch(flow, key, start):
        calls.append(flow)
        assert key == 'GBR+CHN+JPN.M.N.CPI.PA._T.N.GY'
        if flow == FLOWS['1999']:
            return {'GBR': _monthly({'2026-07': 3.0, '2026-08': 3.1}),
                    'CHN': _monthly({'2026-08': .2})}
        return {'JPN': _monthly({'2026-06': 1.7, '2026-08': 1.9}),
                'GBR': _monthly({'2026-08': 3.2})}
    monkeypatch.setattr(ws, 'fetch_oecd', fetch)
    result = ws.fetch_oecd_cpi()
    assert calls == list(FLOWS.values())
    assert result['GBR'].tolist() == [3.0, 3.2]
    assert result['JPN'].tolist() == [1.7, 1.9]
    assert pd.Timestamp('2026-07-01') not in result['JPN'].index
    problems = []
    assert ws._cell('JP', 'cpi_yoy', result['JPN'], date(2026, 10, 12),
                    kind='month', problems=problems)['status'] == 'ok'
    assert not problems


# ── YoY across a missing month ──────────────────────────────────────────────

def test_yoy_matches_calendar_month_across_a_gap():
    """With October missing, August's YoY must still compare with last August."""
    months = pd.date_range("2025-06-01", "2026-08-01", freq="MS")
    level = pd.Series(range(100, 100 + len(months)), index=months, dtype=float)
    level = level.drop(pd.Timestamp("2025-10-01"))
    yoy = ws.yoy_by_date(level)
    expected = (level[pd.Timestamp("2026-08-01")] / level[pd.Timestamp("2025-08-01")] - 1) * 100
    assert abs(yoy[pd.Timestamp("2026-08-01")] - expected) < 1e-9
    # Positional counting would have used July 2025 instead:
    positional = level.pct_change(12).iloc[-1] * 100
    assert abs(positional - expected) > 0.1


def test_yoy_leaves_month_without_prior_year_blank():
    months = pd.date_range("2025-01-01", "2026-12-01", freq="MS")
    level = pd.Series(100.0, index=months).drop(pd.Timestamp("2025-10-01"))
    assert pd.Timestamp("2026-10-01") not in ws.yoy_by_date(level).index


def test_value_months_ago_needs_the_exact_month():
    s = _monthly({"2026-05": 1.0, "2026-07": 2.0})
    assert ws.value_months_ago(s, 1) is None
    assert ws.value_months_ago(s, 2) == 1.0


# ── Central banks, currency ─────────────────────────────────────────────────

def test_last_move_finds_latest_change_and_sign():
    s = pd.Series([4.0, 4.0, 3.75, 3.75, 3.75],
                  index=pd.to_datetime(["2025-12-08", "2025-12-09", "2025-12-11", "2026-01-02", "2026-09-14"]))
    assert ws.last_move(s) == {"date": "2025-12-11", "bps": -25}
    assert ws.last_move(pd.Series([2.0, 2.0], index=pd.to_datetime(["2026-01-01", "2026-01-02"]))) is None


def test_fomc_range_parses_hike_hold_and_ignores_dissent():
    hike = ("The Committee decided to raise the target range for the federal funds rate by 1/4 percentage "
            "point to 3-3/4 to 4 percent, in support of the Federal Reserve's dual mandate.")
    hold = ("The Committee decided to maintain the target range for the federal funds rate at 3-1/2 to 3-3/4 "
            "percent. Voting against were A and B, who preferred to raise the target range for the federal "
            "funds rate by 1/4 percentage point at this meeting.")
    assert ws.parse_fomc_range(hike) == (3.75, 4.0)
    assert ws.parse_fomc_range(hold) == (3.5, 3.75)
    assert ws.parse_fomc_range("to lower the target range for the federal funds rate to 0 to 1/4 percent") == (0.0, 0.25)


def test_fomc_decision_fills_the_gap_before_fred_posts_it():
    """16 Sep 2026: the Fed hiked at 18:00 UTC; a run at 03:20 UTC on the 17th still read 3.50-3.75 from FRED."""
    idx = pd.to_datetime(["2026-09-15", "2026-09-16"])
    lo, hi = pd.Series([3.5, 3.5], index=idx), pd.Series([3.75, 3.75], index=idx)
    decision = {"date": "2026-09-16", "lo": 3.75, "hi": 4.0}
    lo2, hi2 = ws.apply_fomc_decision(lo, hi, decision)
    assert hi2.index[-1] == pd.Timestamp("2026-09-17") and hi2.iloc[-1] == 4.0 and lo2.iloc[-1] == 3.75
    assert ws.last_move(hi2) == {"date": "2026-09-17", "bps": 25}
    # Once FRED has posted the new range the statement adds nothing ...
    lo3, hi3 = ws.apply_fomc_decision(lo2, hi2, decision)
    assert len(hi3) == len(hi2)
    # ... and a FRED value that contradicts the statement is an error, not a silent pick.
    try:
        ws.apply_fomc_decision(lo2, hi2, {"date": "2026-09-16", "lo": 3.5, "hi": 3.75})
    except ValueError:
        pass
    else:
        raise AssertionError("conflicting FRED and FOMC ranges were accepted")


def _raises(fn, *args) -> bool:
    try:
        fn(*args)
    except ValueError:
        return True
    return False


def test_decision_shows_before_it_takes_effect_and_is_checked_later():
    """BoJ, 18 Sep 2026: 1.00% -> 1.25% from 24 Sep; BIS then ended on 15 Sep."""
    bis = pd.Series([1.0, 1.0], index=pd.to_datetime(["2026-09-14", "2026-09-15"]))
    s = ws.apply_decision(bis, 1.25, date(2026, 9, 24), "BoJ statement")
    assert s.index[-1] == pd.Timestamp("2026-09-24") and s.iloc[-1] == 1.25
    assert ws.last_move(s) == {"date": "2026-09-24", "bps": 25}
    # BIS catching up with the same rate adds nothing; a different rate is an error.
    caught_up = pd.concat([bis, pd.Series([1.0, 1.25], index=pd.to_datetime(["2026-09-23", "2026-09-24"]))])
    assert len(ws.apply_decision(caught_up, 1.25, date(2026, 9, 24), "BoJ statement")) == len(caught_up)
    assert _raises(ws.apply_decision, caught_up, 1.5, date(2026, 9, 24), "BoJ statement")


BOJ_CHANGE = ("1 September 18, 2026 Bank of Japan Change in the Guideline for Money Market Operations 1. At the "
              "Monetary Policy Meeting held today, the Policy Board of the Bank of Japan decided, by a 7-2 majority "
              "vote, to set the following guideline for money market operations for the intermeeting period: [Note] "
              "The Bank will encourage the uncollateralized overnight call rate to remain at around 1.25 percent.1 "
              "... 1 The new guideline for money market operations will be effective from September 24, 2026.")
BOJ_HOLD = ("July 31, 2026 Bank of Japan Statement on Monetary Policy At the Monetary Policy Meeting held today, "
            "... [Note] The Bank will encourage the uncollateralized overnight call rate to remain at around 1.0 "
            "percent. [Note] Voting for the action: ... He proposed that the Bank set the guideline for money market "
            "operations as follows: the Bank would encourage the uncollateralized overnight call rate to remain at "
            "around 1.25 percent. The proposal was defeated by a majority vote.")


def test_boj_statement_reads_the_decision_not_the_dissent():
    assert ws.parse_boj_statement(BOJ_CHANGE) == {"date": date(2026, 9, 18), "rate": 1.25,
                                                  "effective": date(2026, 9, 24)}
    # A hold names no effective day, and the dissent's 1.25% is not the decision.
    assert ws.parse_boj_statement(BOJ_HOLD) == {"date": date(2026, 7, 31), "rate": 1.0,
                                                "effective": date(2026, 7, 31)}
    assert _raises(ws.parse_boj_statement, "The Bank decided to buy more bonds.")


def test_boj_decisions_page_skips_the_reference_copy():
    page = """<table><tr><th>Date</th><th>Title</th></tr>
      <tr><td>Sept. 18, 2026</td><td><a href="/en/mopo/mpmdeci/mpr_2026/mpr260918a.pdf">Amendment to "Principal
        Terms"</a></td></tr>
      <tr><td>Sept. 18, 2026</td><td><a href="/en/mopo/mpmdeci/mpr_2026/k260918b.pdf">(Reference) Change in the
        Guideline for Money Market Operations (September 2026 MPM)</a></td></tr>
      <tr><td>Sept. 18, 2026</td><td><a href="/en/mopo/mpmdeci/mpr_2026/k260918a.pdf">Change in the Guideline for
        Money Market Operations [PDF 204KB]</a></td></tr>
      <tr><td>July 31, 2026</td><td><a href="/en/mopo/mpmdeci/mpr_2026/k260731a.pdf">Statement on Monetary
        Policy [PDF 160KB]</a></td></tr></table>"""
    assert ws.parse_boj_decisions(page) == ["/en/mopo/mpmdeci/mpr_2026/k260918a.pdf",
                                            "/en/mopo/mpmdeci/mpr_2026/k260731a.pdf"]


def test_pboc_notice_both_layouts_and_days_without_a_7_day_operation():
    new = ("2026年9月23日中国人民银行以固定利率、数量招标方式开展了80亿元7天期逆回购操作，全额满足了一级交易商需求。"
           "具体情况如下： 逆回购操作情况 期限 操作利率 投标量 中标量 7天 1<span>.</span>40% 80亿元 80亿元")
    old = "开展了1820亿元逆回购操作。具体情况如下： 逆回购操作情况 期限 操作量 操作利率 7天 1820亿元 1.50%"
    fourteen_day = "开展了2780亿元逆回购操作。具体情况如下： 逆回购操作情况 期限 操作量 操作利率 14天 2780亿元 1.65%"
    none = "人民银行不开展逆回购操作。"
    assert ws.parse_pboc_omo(ws.html_text(new)) == 1.40      # figure split across spans
    assert ws.parse_pboc_omo(old) == 1.50
    assert ws.parse_pboc_omo(fourteen_day) is None
    assert ws.parse_pboc_omo(none) is None


def _pboc_site(notices: list[tuple[str, str]]):
    """A fake PBoC list page (one page, newest first) and its notices: [(date, body)]."""
    base = "/zhengcehuobisi/125207/125213/125431/125475/"
    items = "".join(
        f'<font class="newslist_style"><a href="{base}{i}/index.html" onclick="void(0)" target="_blank" '
        f'title="公开市场业务交易公告 [2026]第{100 - i}号" istitle="true">公开市场业务交易公告</a></font>'
        f'<span class="hui12">{d}</span>' for i, (d, _) in enumerate(notices))
    pages = {ws.PBOC_OMO_LIST + "index.html": items}
    pages.update({f"https://www.pbc.gov.cn{base}{i}/index.html": body for i, (_, body) in enumerate(notices)})

    class Page:
        def __init__(self, text):
            self.content = text.encode("utf-8")

    return lambda url, *a, **k: Page(pages[url])


def _omo(rate: str | None) -> str:
    return "不开展逆回购操作" if rate is None else f"期限 操作利率 投标量 中标量 7天 {rate}% 80亿元 80亿元"


def test_pboc_new_move_is_dated_by_the_first_operation_at_the_new_rate():
    ledger = pd.Series([1.5, 1.4], index=pd.to_datetime(["2024-09-29", "2025-05-08"]))
    site = _pboc_site([("2026-09-25", _omo("1.30")), ("2026-09-24", _omo(None)), ("2026-09-23", _omo("1.30")),
                       ("2026-09-22", _omo("1.40")), ("2026-09-21", _omo("1.40"))])
    original = ws._get
    ws._get = site
    try:
        latest, moves = ws.fetch_pboc_reverse_repo(ledger)
    finally:
        ws._get = original
    assert (latest["date"], latest["rate"]) == ("2026-09-25", 1.3)
    assert [(m["date"], m["rate"]) for m in moves] == [("2026-09-23", 1.3)]


def test_pboc_unchanged_rate_reads_one_notice_and_records_nothing():
    ledger = pd.Series([1.4], index=pd.to_datetime(["2025-05-08"]))
    site = _pboc_site([("2026-09-23", _omo("1.40")), ("2026-09-22", _omo("9.99"))])  # the second is never read
    original = ws._get
    ws._get = site
    try:
        latest, moves = ws.fetch_pboc_reverse_repo(ledger)
    finally:
        ws._get = original
    assert latest["rate"] == 1.4 and moves == []


def test_committed_pboc_ledger_is_valid():
    s = ws.read_pboc_ledger()
    assert s.index[0] == pd.Timestamp("2019-10-25") and s.iloc[-1] == 1.4


def test_ecb_table_reads_blank_years_footnotes_and_minus_signs():
    page = """<table><tr><th>Date (with effect from)</th><th>Deposit facility</th></tr>
      <tr><td>2026</td><td>16 Sep.</td><td>2.50</td><td>2.65</td><td>-</td><td>2.90</td></tr>
      <tr><td>2024</td><td>18 Sep. 5</td><td>3.50</td><td>3.65</td><td>-</td><td>3.90</td></tr>
      <tr><td>2014</td><td>10 Sep.</td><td>\u22120.20</td><td>0.05</td><td>-</td><td>0.30</td></tr>
      <tr><td></td><td>11 Jun.</td><td>\u22120.10</td><td>0.15</td><td>-</td><td>0.40</td></tr></table>"""
    s = ws.parse_ecb_key_rates(page)
    assert s[pd.Timestamp("2014-06-11")] == -0.10 and s[pd.Timestamp("2024-09-18")] == 3.50
    assert s.index[-1] == pd.Timestamp("2026-09-16") and s.iloc[-1] == 2.50


def test_boe_bank_rate_table():
    page = ("<table><tr><th>Date Changed</th><th>Rate</th></tr><tr><td> 18 Dec 25 </td><td>3.75</td></tr>"
            "<tr><td>07 Aug 25</td><td>4.00</td></tr></table>")
    s = ws.parse_boe_bank_rate(page)
    assert s.index[-1] == pd.Timestamp("2025-12-18") and s.iloc[-1] == 3.75 and len(s) == 2


def test_extend_series_carries_moves_not_levels():
    """BIS records the middle of the Fed's range (3.625); the page uses its top (4.00)."""
    bis = pd.Series([3.625], index=pd.to_datetime(["2026-09-15"]))
    fed_top = pd.Series([3.75, 3.75, 4.0], index=pd.to_datetime(["2026-09-14", "2026-09-15", "2026-09-17"]))
    s = ws.extend_series(bis, fed_top)
    assert s.index[-1] == pd.Timestamp("2026-09-17") and abs(s.iloc[-1] - 3.875) < 1e-9
    assert ws.extend_series(bis, None) is bis


def test_rate_moves_by_month_counts_banks_once_and_skips_unreported_months():
    days = pd.to_datetime(["2026-07-31", "2026-08-10", "2026-08-20", "2026-08-31", "2026-09-10"])
    series = {
        "A": pd.Series([1.0, 1.25, 1.5, 1.5, 1.5], index=days),    # hiked twice in August: one bank
        "B": pd.Series([2.0, 2.0, 1.75, 1.75, 1.75], index=days),  # cut in August
        "C": pd.Series([3.0, 3.0], index=days[:2]),                # data stop in August
    }
    m = ws.rate_moves_by_month(series, "2026-08")
    assert m.loc[pd.Period("2026-08", "M")].tolist() == [1, 1, 3]
    assert m.loc[pd.Period("2026-09", "M")].tolist() == [0, 0, 2]    # C has not reported September


def _moves(rows: dict) -> pd.DataFrame:
    """Month-end moves in percentage points: {month: {bank: move}}, NaN = not reported."""
    return pd.DataFrame.from_dict(rows, orient="index").set_axis(pd.PeriodIndex(list(rows), freq="M"))


def test_gdp_weighted_moves_weight_by_reporting_gdp_and_cap_big_moves():
    moves = _moves({"2026-01": {"A": 0.25, "B": -0.50}, "2026-02": {"A": 3.00, "B": None}})
    gdp = pd.DataFrame({"A": [300.0], "B": [100.0]}, index=pd.Index([2025], name="year"))  # 2026 uses 2025
    w = ws.gdp_weighted_moves(moves, gdp, cap_bp=200)
    jan, feb = w.loc[pd.Period("2026-01", "M")], w.loc[pd.Period("2026-02", "M")]
    assert abs(jan.hikes_bp - 25 * 0.75) < 1e-9 and abs(jan.cuts_bp - -50 * 0.25) < 1e-9
    assert abs(jan.equal_bp - -12.5) < 1e-9                  # every bank equal: (25 - 50) / 2
    assert feb.hikes_bp == 200 and feb.cuts_bp == 0          # B has not reported; A's 300bp counts as 200


def test_gdp_weighted_moves_take_separately_reported_members_out_of_the_euro_area():
    moves = _moves({"2020-01": {"XM": 0.25, "HR": 0.0, "US": 0.0}, "2023-01": {"XM": 0.25, "HR": None, "US": 0.0}})
    gdp = pd.DataFrame({"XM": [110.0] * 4, "HR": [10.0] * 4, "US": [100.0] * 4},
                       index=pd.Index(range(2020, 2024), name="year"))   # XM = today's members, Croatia included
    w = ws.gdp_weighted_moves(moves, gdp, cap_bp=200)
    assert abs(w.hikes_bp.iloc[0] - 25 * 100 / 210) < 1e-9   # Croatia on its own: out of the euro area
    assert abs(w.hikes_bp.iloc[1] - 25 * 110 / 210) < 1e-9   # Croatia in the euro: back in


def test_gdp_weighted_moves_need_gdp_for_every_bank():
    moves = _moves({"2026-01": {"A": 0.25, "NEW": 0.25}})
    gdp = pd.DataFrame({"A": [1.0]}, index=pd.Index([2025], name="year"))
    try:
        ws.gdp_weighted_moves(moves, gdp, cap_bp=200)
    except ValueError as e:
        assert "NEW" in str(e)
    else:
        raise AssertionError("a bank without GDP was weighted anyway")


def test_parse_worldbank_keeps_only_years_with_every_economy():
    payload = [{"page": 1, "pages": 1}, [
        {"countryiso3code": "USA", "date": "2025", "value": None},     # published for the euro area first
        {"countryiso3code": "USA", "date": "2024", "value": 2.0},
        {"countryiso3code": "EMU", "date": "2025", "value": 3.0},
        {"countryiso3code": "EMU", "date": "2024", "value": 1.0},
    ]]
    df = ws.parse_worldbank(payload, {"US": "USA", "XM": "EMU"})
    assert df.index.tolist() == [2024] and df.loc[2024].to_dict() == {"US": 2.0, "XM": 1.0}
    for bad in ([{"message": [{"id": "120", "value": "Invalid value"}]}], [{"page": 1, "pages": 1}, None]):
        try:
            ws.parse_worldbank(bad, {"US": "USA"})
        except ValueError:
            pass
        else:
            raise AssertionError("an error response was parsed as data")


def test_write_snapshot_keeps_number_lists_on_one_line():
    path = Path(tempfile.mkdtemp()) / "snap.json"
    write_snapshot({"rate_cycle": {"hikes": [1, 2], "weighted": {"hikes_bp": [4.98, -0.5, 3]}}}, path)
    text = path.read_text()
    assert '"hikes": [1, 2]' in text and '"hikes_bp": [4.98, -0.5, 3]' in text


def test_rates_fingerprint_ignores_observation_dates():
    snap = {"central_banks": [{"id": "boe", "status": "ok", "display": "3.75", "as_of": "2026-09-21",
                               "last_move": {"date": "2025-12-18", "bps": -25}}],
            "scoreboard": [{"country": "UK", "cells": {"policy_rate": {"value": 3.75, "period": "2026-09-21",
                                                                       "status": "ok"}}}],
            "rate_cycle": {"hikes": [5], "cuts": [0]}}
    later = ws.apply_rate_update(snap, {
        "central_banks": [{**snap["central_banks"][0], "as_of": "2026-09-23"}],
        "policy_cells": {"UK": {"value": 3.75, "period": "2026-09-23", "status": "ok"}},
        "rate_cycle": snap["rate_cycle"]}, "2026-09-23 21:04")
    assert ws.rates_fingerprint(later) == ws.rates_fingerprint(snap)
    moved = ws.apply_rate_update(snap, {
        "central_banks": [{**snap["central_banks"][0], "display": "3.50",
                           "last_move": {"date": "2026-11-05", "bps": -25}}],
        "policy_cells": {"UK": {"value": 3.5, "period": "2026-11-05", "status": "ok"}},
        "rate_cycle": snap["rate_cycle"]}, "2026-11-05 21:04")
    assert ws.rates_fingerprint(moved) != ws.rates_fingerprint(snap)


def test_fx_ytd_sign_is_local_currency_strength():
    idx = pd.to_datetime(["2025-12-31", "2026-09-15"])
    inr = pd.Series([90.0, 99.0], index=idx)          # USD/INR up = rupee weaker
    eur = pd.Series([1.10, 1.21], index=idx)          # EUR/USD up = euro stronger
    pct, _ = ws.fx_ytd_pct(inr, usd_per_local=False, today=date(2026, 9, 15))
    assert pct < 0 and abs(pct - (90 / 99 - 1) * 100) < 1e-9
    pct, _ = ws.fx_ytd_pct(eur, usd_per_local=True, today=date(2026, 9, 15))
    assert abs(pct - 10.0) < 1e-9


# ── Staleness rules ─────────────────────────────────────────────────────────

def test_stale_automatic_source_is_a_problem():
    problems = []
    old = _monthly({"2025-02": 3.0, "2025-03": 3.1})     # the dead FRED UK CPI series
    cell = ws._cell("UK", "cpi_yoy", old, date(2026, 9, 15), kind="month", compare="month", problems=problems)
    assert cell["status"] == "stale" and len(problems) == 1


def test_missing_manual_cell_awaits_entry_without_failing():
    problems = []
    cell = ws._cell("US", "mfg_pmi", None, date(2026, 9, 15), kind="month", problems=problems)
    assert cell["status"] == "awaiting" and problems == []


def test_old_hand_refreshed_cell_is_flagged_not_failed():
    problems = []
    old = _monthly({"2026-04": 5.0, "2026-05": 5.1})
    cell = ws._cell("IN", "unemployment", old, date(2026, 11, 1), kind="month", compare="month", problems=problems)
    assert cell["status"] == "stale" and problems == []


def test_pmi_keeps_latest_uploaded_month_for_all_six_economies():
    for country in ("US", "EA", "UK", "JP", "CN", "IN"):
        problems = []
        cell = ws._cell(country, "mfg_pmi", _monthly({"2026-04": 51.0, "2026-05": 52.0}),
                        date(2026, 11, 1), kind="month", compare="month", problems=problems)
        assert cell["status"] == "ok" and cell["value"] == 52.0
        assert cell["period"] == "2026-05" and cell["change"] == 1.0
        assert not problems


def test_saved_stale_pmi_remains_visible_but_cannot_support_current_card():
    # Older published editions can still contain a stale PMI status.
    import math
    from datetime import datetime
    from config import world_settings
    source = (Path(__file__).resolve().parents[1] / "app.py").read_text()
    names = {"_scoreboard_html", "_eh_world_answer", "_eh_number", "_eh_direction", "_eh_result"}
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name in names]
    namespace = dict(math=math, date=date, datetime=datetime, _world_config=lambda: world_settings)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "app.py", "exec"), namespace)
    snapshot = {"scoreboard": [
        {"country": country, "label": cfg["label"], "cells": {
            key: {"status": "stale" if key == "mfg_pmi" else "ok",
                  "value": 55.9 if key == "mfg_pmi" else 2.0,
                  "period": "2026-09" if key == "mfg_pmi" else "2026-09-01", "change": 0.1}
            for key in world_settings.SCOREBOARD_COLUMNS}}
        for country, cfg in world_settings.COUNTRIES.items()]}
    rendered = namespace["_scoreboard_html"](snapshot)
    assert "not updated" not in rendered and "wsb-stale" not in rendered
    assert "55.9" in rendered and "Sep" in rendered
    answer = namespace["_eh_world_answer"](snapshot, "mfg_pmi", "Strengthening", "Slowing")
    assert answer["state"] == "Awaiting data" and len(answer["metrics"]) == 3
    assert "older reading" in answer["evidence"]
    # Inflation still requires current observations.
    for row in snapshot["scoreboard"]:
        row["cells"]["cpi_yoy"]["status"] = "stale"
    assert "not updated" in namespace["_scoreboard_html"](snapshot)
    assert namespace["_eh_world_answer"](snapshot, "cpi_yoy", "Building", "Easing")["state"] == "Awaiting data"


def test_missing_automatic_cell_is_a_problem():
    problems = []
    ws._cell("EA", "cpi_yoy", None, date(2026, 9, 15), kind="month", problems=problems)
    assert len(problems) == 1


# ── Eurostat JSON-stat parsing ──────────────────────────────────────────────

def test_eurostat_parser_picks_geo_with_latest_data(monkeypatch=None):
    payload = {
        "id": ["freq", "geo", "time"], "size": [1, 2, 3],
        "dimension": {
            "freq": {"category": {"index": {"M": 0}}},
            "geo": {"category": {"index": {"EA20": 0, "EA21": 1}}},
            "time": {"category": {"index": {"2026-05": 0, "2026-06": 1, "2026-07": 2}}},
        },
        # EA20 stops in May; EA21 has June and July.
        "value": {"0": 6.2, "4": 6.3, "5": 6.4},
    }

    class Fake:
        def json(self):
            return payload

    original = ws._get
    ws._get = lambda *a, **k: Fake()
    try:
        s = ws.fetch_eurostat("une_rt_m", {})
    finally:
        ws._get = original
    assert list(s.index.strftime("%Y-%m")) == ["2026-06", "2026-07"]
    assert list(s.values) == [6.3, 6.4]


# ── Chart lines: smoothing and averaging never invent data ─────────────────

def test_monotone_curve_passes_through_data_and_never_overshoots():
    """The smooth line may round corners but must not add a peak, trough or level the data lacks."""
    months = pd.date_range("2025-01-01", "2026-08-01", freq="MS").drop(pd.Timestamp("2025-10-01"))  # a gap too
    values = [2.4, 2.9, 3.3, 3.3, 3.3, 4.2, 2.5, 2.6, 3.0, 2.7, 2.7, 2.4, 3.3, 3.8, 4.2, 3.5, 3.3, 3.35, 3.1]
    s = pd.Series(values, index=months)
    x, y = monotone_curve(s.index, s.values, per_segment=16)
    curve = pd.Series(y, index=x)
    for t, v in s.items():                                   # every observation is on the curve
        assert abs(curve[curve.index.get_indexer([t], method="nearest")[0]] - v) < 1e-9
    for (t0, v0), (t1, v1) in zip(s.items(), list(s.items())[1:]):
        seg = curve[(curve.index >= t0) & (curve.index <= t1)]
        assert seg.min() >= min(v0, v1) - 1e-9 and seg.max() <= max(v0, v1) + 1e-9, f"overshoot between {t0:%b %Y} and {t1:%b %Y}"
    flat = curve[(curve.index >= pd.Timestamp("2025-03-01")) & (curve.index <= pd.Timestamp("2025-05-01"))]
    assert (abs(flat - 3.3) < 1e-9).all()                    # a flat stretch stays flat


def test_weekly_average_keeps_only_complete_weeks():
    days = pd.bdate_range("2026-08-05", "2026-09-16")        # starts on a Wednesday, ends mid-week
    s = pd.Series(range(len(days)), index=days, dtype=float)
    w = weekly_average(s, today=date(2026, 9, 16))
    assert w.index[0] == pd.Timestamp("2026-08-14")         # the week cut by the start is dropped
    assert w.index[-1] == pd.Timestamp("2026-09-11")        # the week still in progress is dropped
    assert w[pd.Timestamp("2026-08-14")] == s["2026-08-10":"2026-08-14"].mean()


def test_end_labels_never_overlap_and_stay_centred():
    ys = _spread_labels_centred([3.35, 3.34, 2.31, 2.0], 0.16)
    ordered = sorted(ys)
    assert all(b - a >= 0.16 - 1e-9 for a, b in zip(ordered, ordered[1:]))
    assert abs((ys[0] + ys[1]) / 2 - 3.345) < 1e-9          # the colliding pair straddles its own average
    assert ys[2] == 2.31 and ys[3] == 2.0                    # labels with room stay beside their lines


# ── CPI by category ─────────────────────────────────────────────────────────

def _cpi_basket(weights):
    """
    Two categories priced monthly from Dec 2024 to Dec 2026, and all items
    built from them the way BLS builds it: a fixed basket within each year,
    re-weighted each January from the December relative importance.
    """
    months = pd.date_range("2024-12-01", "2026-12-01", freq="MS")
    a = pd.Series([100 * 1.004 ** i for i in range(len(months))], index=months)          # steady
    b = pd.Series([100 * (1 + 0.03 * ((i % 7) - 3) / 3) for i in range(len(months))], index=months)  # swings
    total, level = {}, 100.0
    for year in (2025, 2026):
        dec = pd.Timestamp(year - 1, 12, 1)
        w = weights[year - 1]
        for m in months[(months.year == year)]:
            total[m] = level * (w["a"] * a[m] / a[dec] + w["b"] * b[m] / b[dec]) / 100
        level = total[pd.Timestamp(year, 12, 1)]
    total[months[0]] = 100.0
    return pd.DataFrame({"all_items": pd.Series(total), "a": a, "b": b}).sort_index()


def test_cpi_contributions_add_up_across_a_weight_update():
    """Every 12-month change in 2026 crosses the January re-weighting; the parts must still add up."""
    weights = {2024: {"a": 60.0, "b": 40.0}, 2025: {"a": 45.0, "b": 55.0}}
    basket = _cpi_basket(weights)
    c = cpi_contributions(basket, weights)
    yoy = ws.yoy_by_date(basket["all_items"])
    assert list(c.index.strftime("%Y-%m")) == [f"2025-{m:02d}" for m in (12,)] + [f"2026-{m:02d}" for m in range(1, 13)]
    for month, row in c.iterrows():
        assert abs(row.sum() - yoy[month]) < 1e-9, f"{month:%b %Y}: {row.sum()} vs {yoy[month]}"
    # December to December is one weight year: the new December shares times each price change.
    dec, prior = pd.Timestamp("2026-12-01"), pd.Timestamp("2025-12-01")
    assert abs(c.loc[dec, "a"] - 45.0 * (basket.loc[dec, "a"] / basket.loc[prior, "a"] - 1)) < 1e-9


def test_cpi_contributions_leave_out_months_they_cannot_split():
    weights = {2024: {"a": 60.0, "b": 40.0}, 2025: {"a": 45.0, "b": 55.0}}
    basket = _cpi_basket(weights).drop(pd.Timestamp("2025-10-01"))          # no October 2025 CPI
    months = cpi_contributions(basket, weights).index.strftime("%Y-%m")
    assert "2026-10" not in months and "2026-09" in months
    without_2025 = cpi_contributions(basket, {2024: weights[2024]}).index      # December 2025 weights missing
    assert list(without_2025.strftime("%Y-%m")) == ["2025-12"]                  # only the month they are not needed


def test_committed_cpi_weights_cover_all_items_once():
    """Catches a mistyped BLS figure: food, energy, core goods and core services are all items."""
    for year, w in CPI_RELATIVE_IMPORTANCE.items():
        parts = w["food"] + w["energy"] + w["core_goods"] + w["core_services"]
        assert abs(parts - 100) < 0.01, f"December {year} weights add up to {parts:.3f}, not 100"
        assert 0 < w["shelter"] < w["core_services"], f"December {year}: shelter must be part of core services"
    years = sorted(CPI_RELATIVE_IMPORTANCE)
    assert years == list(range(years[0], years[-1] + 1)), "a December is missing between the first and last"


# ── Manual entry ────────────────────────────────────────────────────────────

def _row(**kw):
    base = {"month": "2026-08", "country": "US", "field": "mfg_pmi", "value": "52.4", "source": "S&P Global"}
    return {**base, **kw}


def test_manual_row_accepts_valid_pmi():
    assert validate_row(_row())["value"] == 52.4


def test_manual_row_refusals():
    for bad in (_row(value="524"), _row(country="US", field="cpi_yoy"), _row(source=""),
                _row(month="2026-8"), _row(month="2999-01"), _row(value="n/a")):
        try:
            validate_row(bad)
        except ManualDataError:
            continue
        raise AssertionError(f"accepted a bad row: {bad}")


def test_manual_file_rejects_duplicates():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "world_manual.csv"
        with path.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=HEADER)
            w.writeheader()
            w.writerow(_row())
            w.writerow(_row(value="52.9"))
        try:
            load_rows(path)
        except ManualDataError:
            return
        raise AssertionError("duplicate month/country/field accepted")


def test_committed_manual_file_is_valid():
    load_rows()


def test_india_cells_are_not_manual():
    assert not any(country == "IN" for country, _ in MANUAL_FIELDS)


# ── BIS policy rates: API, then bulk file ───────────────────────────────────

def _bis_bulk(areas) -> bytes:
    """A bulk file as the BIS ships it: monthly and daily columns side by side, a row per frequency."""
    days = ["2026-11-30", "2026-12-01", "2026-12-02"]
    lines = ["FREQ,Frequency,REF_AREA,Reference area,2026-11," + ",".join(days)]
    for area in areas:
        lines += [f"D,Daily,{area},x,,2.5,2.5,2.75", f"M,Monthly,{area},x,2.5,,,"]
    lines += ["D,Daily,AT,Austria,,3,,", "D,Daily,IL,Israel,,1,NaN,"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("WS_CBPOL_csv_col.csv", "\n".join(lines))
    return buffer.getvalue()


def test_bis_bulk_file_reads_daily_rows_from_the_start_date():
    out = ws.parse_bis_bulk(_bis_bulk(["JP"]), "2026-12-01")
    assert set(out) == {"JP"}, "a bank with nothing since the start date is left out"
    assert out["JP"].to_dict() == {pd.Timestamp("2026-12-01"): 2.5, pd.Timestamp("2026-12-02"): 2.75}


def test_bis_outage_falls_back_to_the_bulk_file(monkeypatch):
    """The API answered 503 from 23 Dec 2026 and stopped every rate refresh for a week."""
    areas = [f"A{i}" for i in range(30)]

    def get(url, params=None, attempts=3):
        if url == ws.BIS_POLICY_API:
            raise requests.HTTPError("503 Server Error")
        return SimpleNamespace(content=_bis_bulk(areas))

    monkeypatch.setattr(ws, "_get", get)
    assert set(ws.fetch_bis_policy("2026-12-01")) == set(areas)

    monkeypatch.setattr(ws, "_get", lambda *a, **k: (_ for _ in ()).throw(requests.HTTPError("503")))
    with pytest.raises(ValueError, match="API: HTTPError.*bulk file: HTTPError"):
        ws.fetch_bis_policy("2026-12-01")


def test_failures_are_public_annotations_without_keys(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    report_problems(["FRED release calendar: 500 for url: https://x.org/dates?release_id=10&api_key=secret&limit=6"])
    printed = capsys.readouterr().out
    assert "::error title=Source problem::FRED release calendar" in printed
    assert "secret" not in printed and "limit=6" in printed


# ── Meeting calendars ───────────────────────────────────────────────────────

def test_meeting_calendars_are_sorted_and_warn_when_exhausted():
    """Invalid calendars fail; annual maintenance must not block chart publication."""
    soon = date.today().isoformat()
    for bank in CENTRAL_BANKS:
        dates = bank["meetings"]
        if dates is None:
            continue
        assert dates == sorted(dates), f"{bank['id']} meetings are not in order"
        for d in dates:
            date.fromisoformat(d)
        assert dates, f"{bank['id']}: meeting calendar is empty"
        if dates[-1] < soon:
            warnings.warn(
                f"{bank['id']}: no future meeting date listed — update the calendar in config/world_settings.py",
                UserWarning,
            )


def test_expired_meeting_calendar_does_not_block_publication(monkeypatch):
    class FutureDate(date):
        @classmethod
        def today(cls):
            return cls(2099, 1, 1)

    monkeypatch.setitem(globals(), 'date', FutureDate)
    monkeypatch.setitem(globals(), 'CENTRAL_BANKS', [
        {'id': 'example', 'meetings': ['2026-01-01']},
    ])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        test_meeting_calendars_are_sorted_and_warn_when_exhausted()
    assert len(caught) == 1
    assert 'example: no future meeting date listed' in str(caught[0].message)


if __name__ == "__main__":
    passed = failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); print(f"  PASS  {name}"); passed += 1
            except AssertionError as e:
                print(f"  FAIL  {name}: {e}"); failed += 1
    print(f"\n  {passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
