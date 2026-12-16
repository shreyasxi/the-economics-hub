"""The India web page's short-term funding: whole months only, each report once, like against like."""
import pandas as pd
import pytest

from web.export_india import CD_HALF_MONTHS, funding_by_borrower

MONTHS = pd.period_range("2024-11", "2026-04", freq="M")


def row(day, instrument, issued):
    return {"date": str(pd.Timestamp(day).date()), "instrument": instrument, "gross_issuance_cr": issued,
            "fetched_at": "2026-05-06T08:00:00+00:00"}


def halves(name, months=MONTHS, issued=lambda day: 100_000):
    days = [d for m in months for d in (m.to_timestamp() + pd.Timedelta(days=14), m.to_timestamp(how="end").normalize())]
    return [row(d, name, issued(d)) for d in days]


def bills():
    return [row(d, "T-Bill", 10_000) for d in pd.date_range("2024-11-06", "2026-04-29", freq="7D")]


def fortnights(per_day):
    """CDs as the RBI reported them: alternate Fridays to 28 November 2025, calendar half-months after."""
    old = [row(d, "CD", 14 * per_day) for d in pd.date_range("2024-11-01", "2025-11-28", freq="14D")]
    new = halves("CD", pd.period_range("2025-12", "2026-04", freq="M"), lambda d: per_day * (15 if d.day == 15 else d.day - 15))
    return old + new


def build(rows):
    return funding_by_borrower(pd.DataFrame(rows))


def test_months_are_added_up_and_compared_with_a_year_earlier():
    doubled = lambda d: 200_000 if d >= pd.Timestamp("2026-02-01") else 100_000
    got = build(halves("CP", issued=doubled) + halves("CD") + bills())["cp"]
    assert got["raised"]["d0"] == "2024-11-01"
    assert got["raised"]["v"][0] == 2.0 and got["raised"]["v"][-1] == 4.0
    assert got["yoy"]["d0"] == "2026-01-01"                       # three months, and the same three a year before
    assert got["yoy"]["v"] == pytest.approx([0, 100 / 3, 200 / 3, 100], abs=0.01)


def test_a_steady_pace_of_cds_shows_no_change_across_the_new_reporting_periods():
    got = build(halves("CP") + fortnights(5_000) + bills())["cd"]
    assert CD_HALF_MONTHS.strftime("%Y-%m") == "2025-12"
    assert got["yoy"]["v"] == pytest.approx([0] * len(got["yoy"]["v"]), abs=0.01)


def test_the_overlapping_december_2025_cd_fortnight_is_counted_once():
    base = halves("CP") + fortnights(5_000) + bills()
    assert build(base + [row("2025-12-12", "CD", 70_000)])["cd"] == build(base)["cd"]


def test_a_month_still_in_progress_is_left_out():
    base = halves("CP") + halves("CD") + bills()
    got = build(base + [row("2026-05-15", "CP", 100_000), row("2026-05-06", "T-Bill", 10_000)])
    assert len(got["cp"]["raised"]["v"]) == len(got["tb"]["raised"]["v"]) == len(MONTHS)


def test_a_missing_month_is_not_bridged():
    rows = [r for r in halves("CP") if not r["date"].startswith("2024-12")] + halves("CD") + bills()
    assert build(rows)["cp"]["raised"]["d0"] == "2025-01-01"      # starts again after the gap


def test_too_little_history_for_a_yearly_change_fails():
    with pytest.raises(ValueError, match="too little history"):
        build([r for r in halves("CP") + halves("CD") + bills() if r["date"] >= "2025-06"])
