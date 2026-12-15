"""The Global web page's headline is written by rules: the words must match the data."""
from datetime import date, timedelta

from web.lead import compose

END = date(2026, 12, 11)
START = END - timedelta(7)


def market(move, multiple, since="2026-11-20"):
    return {"move": move, "multiple": multiple, "since": since}


def headline(banks=(), **markets):
    return compose(markets, list(banks), START, END)


def bank(key, bps, day="2026-12-10"):
    return {"id": key, "last_move": {"date": day, "bps": bps}}


def test_a_central_bank_move_leads_and_markets_follow():
    got = headline([bank("fed", 25)], sp500=market(-3.2, -1.5), us_10y=market(-8, -0.7), us_hy=market(25, 1.5), brent=market(-7.5, -1.3))
    assert got == "The Fed raises rates 25 bp; US equities and credit weaken while Treasuries gain"


def test_a_move_before_the_week_is_not_news():
    got = headline([bank("boe", 25, "2026-11-05")], sp500=market(1.6, 0.8))
    assert got == "US equities rise 1.6%"


def test_two_banks_moving_apart_are_not_merged():
    assert headline([bank("fed", -25), bank("boj", 25)], sp500=market(0.1, 0.1)).startswith("The Fed cuts rates and the Bank of Japan raises them")


def test_falling_bond_prices_are_rising_yields():
    assert headline(sp500=market(-2, -0.9), us_10y=market(15, 1.2)) == "US equities and Treasuries fall together"


def test_the_rarest_move_leads_and_says_since_when():
    got = headline(sp500=market(1.0, 0.5), brent=market(27.9, 5, "2022-03-04"))
    assert got == "Oil rises 27.9%, the most since March 2022; US equities rise 1.0%"


def test_a_quiet_week_and_no_data():
    assert headline(sp500=market(0.4, 0.2), gold=market(1.1, 0.4)) == "A quiet week: gold rises 1.1%"
    assert headline() == ""
