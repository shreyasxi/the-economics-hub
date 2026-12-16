"""Bank credit and deposits: the RBI's weekly table, and growth between matching dates."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from data.fetchers import rbi_bank_business as bank
from data.fetchers.india_fetcher import _yoy_by_date, fetch_dbie_fortnightly

RBI = "https://www.rbi.org.in/Scripts/"
# RBI Weekly Statistical Supplement of 11 December 2026, shortened to the rows the collector reads.
TABLE = [
    ["(₹ Crore)"] * 7,
    ["Item", "Outstanding as on Nov. 30, 2026"] + ["Variation over"] * 5,
    ["Item", "Outstanding as on Nov. 30, 2026", "Fortnight", "Financial year so far", "Financial year so far",
     "Year-on-Year", "Year-on-Year"],
    ["Item", "Outstanding as on Nov. 30, 2026", "Fortnight", "2025-26", "2026-27", "2025", "2026"],
    ["Item", "1", "2", "3", "4", "5", "6"],
    ["2.1 Aggregate Deposits", "28335254", "288328", "1678898", "2106467", "2242033", "4075755"],
    ["2.1a Growth (Per cent)", "", "1.0", "7.4", "8.0", "10.2", "16.8"],
    ["7 Bank Credit", "23488536", "376995", "1285471", "2128639", "2020488", "3959093"],
    ["7.1a Growth (Per cent)", "", "1.6", "7.0", "10.0", "11.5", "20.3"],
]


def page(rows=TABLE, published="Dec 11, 2026"):
    cells = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<html><body><p>Date : {published}</p><table>{cells}</table></body></html>"


def changed(label, column, value):
    return [[value if row[0] == label and i == column else cell for i, cell in enumerate(row)] for row in TABLE]


class SupplementTests(unittest.TestCase):
    def test_reads_levels_and_growth(self):
        row = bank.parse_business(page(), RBI + "x")
        self.assertEqual((row["date"], row["release_date"]), ("2026-11-30", "2026-12-11"))
        self.assertEqual((row["credit_cr"], row["deposits_cr"]), (23488536, 28335254))
        self.assertAlmostEqual(row["credit_yoy_pct"], 20.2724, 4)
        self.assertAlmostEqual(row["deposits_yoy_pct"], 16.8007, 4)

    def test_changed_tables_are_refused(self):
        for rows in (changed("7 Bank Credit", 1, "13488536"),      # level no longer fits the printed growth
                     changed("7 Bank Credit", 1, ".."), changed("(₹ Crore)", 0, "(₹ Billion)"),
                     changed("Item", 6, "Fortnight"), [r for r in TABLE if r[0] != "2.1 Aggregate Deposits"]):
            with self.subTest(rows[:2]), self.assertRaises(ValueError):
                bank.parse_business(page(rows), RBI + "x")
        with self.assertRaises(ValueError):
            bank.parse_business(page(published="Mar 12, 2027"), RBI + "x")

    def test_refresh_is_idempotent_and_older_issues_never_overwrite(self):
        row = bank.parse_business(page(), RBI + "x")
        older = dict(row, credit_cr=1.0, release_date="2026-12-04")
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "india.db"
            self.assertEqual(bank.read_rows(db), [])
            sqlite3.connect(db).close()
            self.assertEqual(bank.read_rows(db), [])
            for rows in ([row], [row], [older]):
                with patch.object(bank, "collect", return_value=rows):
                    bank.refresh(db, client=object())
            self.assertEqual([(r["date"], r["credit_cr"]) for r in bank.read_rows(db)], [("2026-11-30", 23488536)])


class MatchingDateTests(unittest.TestCase):
    def test_compares_with_the_nearest_date_a_year_earlier(self):
        levels = pd.Series({pd.Timestamp(d): v for d, v in {
            "2025-11-14": 100.0, "2025-11-28": 110.0, "2026-11-15": 120.0, "2026-11-30": 121.0}.items()})
        growth = _yoy_by_date(levels)
        self.assertEqual(growth.round(2).to_dict(),
                         {pd.Timestamp("2026-11-15"): 20.0, pd.Timestamp("2026-11-30"): 10.0})

    def test_equally_near_dates_are_not_used_twice(self):
        # 28 February 2026 is a week from both; the RBI compared it with 7 March, after using 21 February.
        levels = pd.Series({pd.Timestamp(d): v for d, v in {
            "2025-02-21": 100.0, "2025-03-07": 110.0, "2026-02-15": 120.0, "2026-02-28": 121.0}.items()})
        self.assertEqual(_yoy_by_date(levels).round(2).to_dict(),
                         {pd.Timestamp("2026-02-15"): 20.0, pd.Timestamp("2026-02-28"): 10.0})

    def test_no_growth_without_a_date_near_enough(self):
        levels = pd.Series({pd.Timestamp("2025-10-31"): 100.0, pd.Timestamp("2026-11-15"): 120.0})
        self.assertTrue(_yoy_by_date(levels).empty)


class WorkbookTests(unittest.TestCase):
    DATES = {"2025-11-14": (200.0, 100.0), "2025-11-28": (210.0, 110.0), "2026-11-15": (240.0, 120.0)}

    def parse(self, newer):
        sheet = pd.DataFrame([[None] * 13] * 4 + [
            [None, pd.Timestamp(d), None, None, dep, cred] + [None] * 5 + [dep, None]
            for d, (dep, cred) in self.DATES.items()])
        with patch("data.fetchers.india_fetcher.pd.read_excel", return_value=sheet):
            return fetch_dbie_fortnightly(Path("workbook.xlsx"), newer)["2026-11"]

    def rows(self, shared_credit=120.0):
        extra = dict(release_date="2026-12-11", source_url=RBI + "x")
        return [dict(date="2026-11-15", deposits_cr=240.0, credit_cr=shared_credit, **extra),
                dict(date="2026-11-30", deposits_cr=252.0, credit_cr=143.0, **extra)]

    def test_supplement_only_adds_dates_after_the_workbook(self):
        row = self.parse(self.rows())
        self.assertAlmostEqual(row["india_bank_credit_yoy"], 30.0)
        self.assertAlmostEqual(row["india_deposit_growth_yoy"], 20.0)
        self.assertIn("rbi_wss:as_of=2026-11-30", row["_sources"]["india_bank_credit_yoy"])
        self.assertEqual(row["_sources"]["india_m3_yoy"], "dbie_excel_fortnightly:as_of=2026-11-15")

    def test_a_supplement_that_disagrees_or_never_overlaps_is_left_out(self):
        for newer in (self.rows(shared_credit=122.0), self.rows()[1:], [], None):
            with self.subTest(newer):
                row = self.parse(newer)
                self.assertAlmostEqual(row["india_bank_credit_yoy"], 20.0)
                self.assertIn("as_of=2026-11-15", row["_sources"]["india_bank_credit_yoy"])


if __name__ == "__main__":
    unittest.main()
