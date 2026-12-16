"""Sources that fill the gap until the RBI Bulletin, DBIE or MoSPI's data catalogue catches up."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import requests

from data.fetchers import india_short_term_funding as funding
from data.fetchers import mospi_gva as gva
from data.fetchers import rbi_external as ext
from data.fetchers import rbi_weekly_rates as rates
from web.export_india import extend_yields

RBI = "https://www.rbi.org.in/Scripts/"


def page(published, rows):
    cells = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<html><body><p>Date : {published}</p><table>{cells}</table></body></html>"


# RBI press release 64103 of 2 December 2026, shortened to the rows the collector reads.
AUCTION = [
    ["(Amount in ₹ crore)"] * 5,
    ["Auction Results", "Auction Results", "91-Day", "182-Day", "364-Day"],
    ["I.", "Notified Amount", "8,000", "8,000", "7,000"],
    ["II.", "Competitive Bids Received", "", "", ""],
    ["II.", "(i) Number", "93", "87", "135"],
    ["II.", "(ii) Amount", "31,814.000", "16,933.000", "20,026.000"],
    ["III.", "Cut-off price (₹) / Yield", "98.5000", "96.8000", "93.7000"],
    ["III.", "Cut-off price (₹) / Yield", "(YTM: 6.1081%)", "(YTM: 6.6413%)", "(YTM: 6.7450%)"],
    ["IV.", "Competitive Bids Accepted", "", "", ""],
    ["IV.", "(ii) Amount", "7,928.000", "8,000.000", "7,000.000"],
    ["VI.", "Weighted Average Price (₹)/Yield", "(WAY: 6.0900%)", "(WAY: 6.6300%)", "(WAY: 6.7300%)"],
    ["VIII.", "Non-Competitive Bids Accepted", "", "", ""],
    ["VIII.", "(ii) Amount", "29,000.000", "1,400.000", "1,500.000"],
]
CD = [
    ["Fortnight ended", "Amount Outstanding (₹ Crore)", "During the Fortnight", "During the Fortnight"],
    ["Fortnight ended", "Amount Outstanding (₹ Crore)", "Amount Issued (₹ Crore)", "Rate of Interest (Per cent)"],
    ["Fortnight ended", "1", "2", "3"],
    ["Nov. 15, 2026", "610028", "76354", "6.85 - 8.13"],
    ["Nov. 30, 2026", "636606", "76864", "5.50 - 8.09"],
]
WEEKS = [
    ["(Per cent)"] * 7,
    ["Item/Fortnight Ended#", "2025", "2025", "2026", "2026", "2026", "2026"],
    ["Item/Week Ended", "2025", "2026", "2026", "2026", "2026", "2026"],
    ["Item/Week Ended", "Dec. 5", "Nov. 6", "Nov. 13", "Nov. 20", "Nov. 27", "Dec. 4"],
    ["Item/Week Ended", "1", "2", "3", "4", "5", "6"],
    ["Policy Repo Rate", "5.25", "5.50", "5.50", "5.50", "5.50", "6.00"],
    ["91-Day Treasury Bill (Primary) Yield", "5.35", "5.90", "5.87", "5.86", "5.88", "6.11"],
    ["182-Day Treasury Bill (Primary) Yield", "5.53", "..", "6.52", "6.53", "6.53", "6.64"],
    ["364-Day Treasury Bill (Primary) Yield", "5.55", "6.65", "6.64", "6.63", "6.64", "6.75"],
    ["10-Year G-Sec Par Yield (FBIL)", "6.55", "7.21", "7.34", "7.28", "7.32", "7.34"],
]


class ShortTermFundingTests(unittest.TestCase):
    def auction(self, rows=AUCTION):
        return funding._auction_result_rows(ext.soup_for(page("Dec 02, 2026", rows)), RBI + "BS_PressReleaseDisplay.aspx?prid=64103")

    def test_total_issue_adds_competitive_and_non_competitive_bids(self):
        rows = self.auction()
        self.assertEqual([(r["tenor_days"], r["gross_issuance_cr"], r["rate_high_pct"]) for r in rows],
                         [("91", 36928.0, 6.1081), ("182", 9400.0, 6.6413), ("364", 8500.0, 6.745)])
        self.assertEqual({r["date"] for r in rows}, {"2026-12-02"})
        self.assertEqual(rows[0]["bids_received_cr"], 31814.0)

    def test_rejected_auction_is_zero_and_a_changed_table_is_refused(self):
        empty = [list(r) for r in AUCTION]
        empty[7][3], empty[9][3], empty[12][3] = "-", "-", "Nil"
        row = self.auction(empty)[1]
        self.assertEqual((row["gross_issuance_cr"], row["rate_low_pct"]), (0.0, None))
        for broken in ([r for r in AUCTION if r[0] != "VIII."], [["(Amount in ₹ billion)"] * 5] + AUCTION[1:]):
            with self.assertRaises(funding.FundingDataError):
                self.auction(broken)

    def test_supplement_gives_both_half_months(self):
        rows = funding._supplement_rows(ext.soup_for(page("Dec 11, 2026", CD)), "CD", RBI + "WSSView.aspx?Id=28902")
        self.assertEqual([(r["date"], r["gross_issuance_cr"], r["outstanding_cr"]) for r in rows],
                         [("2026-11-15", 76354.0, 610028.0), ("2026-11-30", 76864.0, 636606.0)])

    def test_bulletin_figures_stand_and_one_failed_source_spares_the_rest(self):
        bulletin = funding._supplement_rows(ext.soup_for(page("Nov 25, 2026", CD[:4])), "CD", funding.BASE + "?Id=1")
        bulletin[0]["gross_issuance_cr"] = 76353.73

        class Client:
            def archive(self, url, year, month):
                raise requests.ConnectionError("offline")

            def get(self, url):
                return {"issue": '<a href="WSSView.aspx?Id=1">Certificates of Deposit</a>' + "<p>Weekly Statistical Supplement</p>" * 20}.get(url) or page("Dec 11, 2026", CD)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "funding.csv"
            funding._write_rows(bulletin, path)
            with patch.object(funding, "discover_wss_releases", return_value=["issue"]), self.assertLogs(funding.log, "WARNING"):
                rows = funding.collect_recent(path, client=Client(), today=pd.Timestamp("2026-12-16").date())
            self.assertEqual([(r["date"], r["gross_issuance_cr"]) for r in rows], [("2026-11-15", 76353.73), ("2026-11-30", 76864.0)])


class WeeklyRatesTests(unittest.TestCase):
    URL = RBI + "WSSView.aspx?Id=28897"

    def test_reads_the_five_latest_weeks_and_keeps_gaps(self):
        rows = rates.parse_rates(page("Dec 11, 2026", WEEKS), self.URL)
        self.assertEqual([r["week_ending"] for r in rows], ["2026-11-06", "2026-11-13", "2026-11-20", "2026-11-27", "2026-12-04"])
        self.assertEqual((rows[-1]["gsec_10y"], rows[-1]["tbill_91d"], rows[-1]["repo"]), (7.34, 6.11, 6.0))
        self.assertIsNone(rows[0]["tbill_182d"])

    def test_changed_rows_or_weeks_are_refused(self):
        shifted = [list(r) for r in WEEKS]
        shifted[3][4] = "Nov. 21"
        for broken in (WEEKS[:-1], shifted):
            with self.assertRaises(rates.WeeklyRatesError):
                rates.parse_rates(page("Dec 11, 2026", broken), self.URL)

    def test_refresh_is_idempotent_and_older_issues_never_overwrite(self):
        rows = rates.parse_rates(page("Dec 11, 2026", WEEKS), self.URL)
        older = [dict(r, gsec_10y=1.0, release_date="2026-12-04") for r in rows]
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "india.db"
            for batch in (rows, rows, older):
                with patch.object(rates, "collect", return_value=batch):
                    rates.refresh(db, client=object())
            conn = sqlite3.connect(db)
            self.assertEqual(conn.execute("SELECT count(*), max(gsec_10y) FROM india_weekly_rates").fetchone(), (5, 7.34))
            conn.close()

    def test_weekly_yields_only_extend_a_history_they_agree_with(self):
        days = pd.to_datetime(["2026-11-13", "2026-11-20", "2026-11-27"])
        history = pd.Series([7.34, 7.2849], index=days[:2])
        longer, off = extend_yields(history, pd.Series([7.34, 7.28, 7.32], index=days))
        self.assertEqual((list(longer), off), ([7.34, 7.2849, 7.32], []))
        same, off = extend_yields(history, pd.Series([7.34, 7.20, 7.32], index=days))
        self.assertEqual((list(same), off), ([7.34, 7.2849], [days[1]]))


class ExternalDebtTests(unittest.TestCase):
    def collect(self, dea):
        class Client:
            def archive(self, url, year):
                return f"<a href='BS_PressReleaseDisplay.aspx?prid={year}'>Developments in India’s Balance of Payments during the Second Quarter</a>" \
                       f"<a href='BS_PressReleaseDisplay.aspx?prid=9{year}'>India’s External Debt as at the end of June</a>"

            def get(self, url):
                if "dea.gov.in" in url:
                    return dea()
                return url

        when = f"{pd.Timestamp.now().year}-06-30"
        cab = [dict(date=when, current_account_gdp_pct=-2.0, cab_release_date="2026-12-01")]
        debt = [dict(date=when, short_term_debt_reserves_pct=23.0, debt_release_date="2026-09-30")]
        with patch.object(ext, "parse_bop", return_value=cab), patch.object(ext, "parse_debt", return_value=debt), \
                patch.object(ext, "validate_rows", side_effect=lambda rows, kind: rows):
            return ext.collect_vulnerability(Client())

    def test_unreachable_dea_site_does_not_hold_back_the_rbi(self):
        def down():
            raise requests.exceptions.SSLError("certificate verify failed")
        with self.assertLogs(ext.log, "WARNING"):
            rows = self.collect(down)
        self.assertEqual((rows[-1]["current_account_gdp_pct"], rows[-1]["short_term_debt_reserves_pct"]), (-2.0, 23.0))

    def test_changed_dea_page_still_stops_the_refresh(self):
        with patch.object(ext, "discover_dea", side_effect=ext.ExternalDataError("page changed")), \
                self.assertRaises(ext.ExternalDataError):
            self.collect(lambda: "<html></html>")


# Statement 1 of MoSPI's press note of 30 November 2026: Q1 and Q2 for three years, then growth.
NOTE = [
    ("1. Primary Sector", "12,88,372 10,62,789 13,56,557 11,16,975 13,96,196 11,30,648 5.3 5.1 2.9 1.2"),
    ("1.1 Agriculture, Livestock, Forestry & Fishing", "11,46,550 9,53,722 11,97,085 9,84,300 12,40,612 10,04,899 4.4 3.2 3.6 2.1"),
    ("1.2. Mining & Quarrying", "1,41,822 1,09,067 1,59,472 1,32,674 1,55,584 1,25,749 12.4 21.6 -2.4 -5.2"),
    ("2. Secondary Sector", "16,45,107 17,96,858 17,44,684 19,52,419 18,94,802 21,39,618 6.1 8.7 8.6 9.6"),
    ("2.1. Manufacturing", "8,66,551 10,29,412 9,38,374 11,32,017 10,24,417 12,36,744 8.3 10.0 9.2 9.3"),
    ("2.2. Electricity, Gas, Water Supply & Other Utility\nServices", "1,79,685 1,72,745 1,76,451 1,79,335 1,92,138 1,98,712 -1.8 3.8 8.9 10.8"),
    ("2.3. Construction", "5,98,872 5,94,701 6,29,858 6,41,068 6,78,248 7,04,162 5.2 7.8 7.7 9.8"),
    ("3. Tertiary Sector", "34,44,129 34,80,826 37,19,880 37,97,861 40,91,454 41,32,353 8.0 9.1 10.0 8.8"),
    ("3.1 Trade, Hotels, Transport, Communication &\nServices related to Broadcasting, Storage", "9,30,225 9,34,783 10,20,965 10,33,842 11,07,521 11,05,419 9.8 10.6 8.5 6.9"),
    ("3.2 Financial, Real Estate, Ownership of dwelling, IT\n& Professional Services", "16,54,170 17,24,874 17,99,605 18,95,678 20,17,465 21,19,106 8.8 9.9 12.1 11.8"),
    ("3.3 Public Administration, Defence & Other Services", "8,59,735 8,21,169 8,99,310 8,68,342 9,66,468 9,07,828 4.6 5.7 7.5 4.5"),
    ("GVA at Basic Prices", "63,77,608 63,40,472 68,21,121 68,67,255 73,82,453 74,02,618 7.0 8.3 8.2 7.8"),
]
NOTE_URL = "https://www.mospi.gov.in/uploads/release_calendar/Press_Note_Q2_2026-27.pdf"
FIXTURES = Path(__file__).parent / "fixtures" / "mospi_gva"


class PressNoteTests(unittest.TestCase):
    def text(self, rows=NOTE):
        body = ["Q1", "Q2"] * 5 + [line for label, values in rows for line in label.split("\n") + values.split()]
        return "\n".join(body + ["2026-27", "2025-26", "2024-25", "Statement 1: Quarterly Estimates of GDP and Sectoral GVA at Basic Prices for Q2, 2026-27 (Constant Prices)", "* Values are (in ₹ Crore)"])

    def parse(self, text):
        class Book(list):
            __enter__ = lambda self: self
            __exit__ = lambda self, *a: None
        pages = Book([type("Page", (), {"get_text": lambda self: "Cover"})(), type("Page", (), {"get_text": lambda self: text})()])
        with patch("fitz.open", return_value=pages):
            return gva.parse_press_note(b"%PDF-1.7", NOTE_URL, "2026-11-30")

    def stored(self):
        return gva.parse_history((FIXTURES / "nas_2026_8.18.1.xlsx").read_bytes(), "https://www.mospi.gov.in/history.xlsx", "2026-08-31")

    def test_new_quarter_is_added_with_published_growth(self):
        rows = self.parse(self.text())
        self.assertEqual([r["quarter"] for r in rows][-2:], ["2026-06-30", "2026-09-30"])
        merged = gva.combine(self.stored(), rows)
        self.assertEqual(merged[-1]["quarter"], "2026-09-30")
        self.assertAlmostEqual(merged[-1]["headline_yoy"], 7.8, places=1)

    def test_misaligned_levels_or_a_changed_sector_are_refused(self):
        swapped = [(label, " ".join([v[1], v[0], *v[2:]])) for label, values in NOTE for v in [values.split()]]
        renamed = [("1. Primary Activities", NOTE[0][1])] + NOTE[1:]
        for rows in (swapped, renamed, NOTE[:-1]):
            with self.assertRaises(ValueError):
                self.parse(self.text(rows))

    def test_the_workbook_replaces_the_note_for_the_same_release(self):
        merged = gva.combine(self.stored(), self.parse(self.text()))
        exact = dict(merged[-1], secondary=2139618.25, primary=1130647.75, tertiary=4132352.5, gva=7402618.5,
                     source_url="https://api.mospi.gov.in/Statement_Quarterly_Constant_30.11.2026.xlsx")
        again = gva.combine([], [exact], merged)
        self.assertEqual((again[-1]["gva"], gva.from_note(again[-1])), (7402618.5, False))

    def test_only_new_or_revised_quarters_are_taken_from_the_note(self):
        calendar = {"success": True, "pagination": {"totalPages": 1}, "data": [
            {"title": "Press Note On Quarterly estimates of Gross Domestic Product for the Second quarter", "year": 2026,
             "month": 11, "day": 30, "doc_url": "uploads/release_calendar/Press_Note_Q2_2026-27.pdf", "description": ""}]}
        reply = type("Reply", (), {"json": lambda self: calendar, "content": b"%PDF-"})()
        rows = self.parse(self.text())
        first_quarter = [dict(r, release_date="2026-08-31") for r in rows if r["quarter"] == "2026-06-30"]
        records = gva.combine(self.stored(), first_quarter)
        with patch.object(gva, "parse_press_note", return_value=rows):
            self.assertEqual([r["quarter"] for r in gva.newer_press_note(lambda *a: reply, lambda *a: reply, records)], ["2026-09-30"])
            self.assertEqual(gva.newer_press_note(lambda *a: reply, lambda *a: reply, gva.combine(records, rows)), [])


if __name__ == "__main__":
    unittest.main()
