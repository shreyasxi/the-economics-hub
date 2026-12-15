"""
RBI Bulletin — State of the Economy: parser regression tests.

No network: fixtures in tests/fixtures/soe are saved RBI article editions.

Run:  python tests/test_soe.py      (or: python -m pytest tests/test_soe.py -q)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from data.processors.rbi_soe import (
    Edition, SoeError, parse_briefing, parse_conclusion, parse_summary,
    published_date,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "soe"


def fixture(month: str) -> str:
    return (FIXTURES / f"{month}.html").read_text(encoding="utf-8")


def edition(month: str) -> Edition:
    return Edition(month=month, article_id="0",
                   url=f"https://rbi.org.in/scripts/BS_ViewBulletin.aspx?Id=0#{month}")


# ── The briefing ───────────────────────────────────────────────────────────

def test_summary_is_rbis_own_opening_paragraph():
    summary = parse_summary(fixture("2026-08"))
    assert summary.startswith("The global economy is confronting a fragile geopolitical environment")
    assert summary.endswith("Foreign capital inflows rebounded, reinforcing the external sector.")
    assert len(summary.split()) == 81


def test_summary_is_quoted_not_rewritten():
    """Every sentence shown must appear in the article itself."""
    page = fixture("2026-08")
    for sentence in parse_summary(page).split(". "):
        assert sentence.strip(". ")[:60] in " ".join(page.split())


def test_published_date_and_conclusion():
    page = fixture("2026-08")
    assert published_date(page).isoformat() == "2026-08-25"
    conclusion = parse_conclusion(page)
    assert len(conclusion) == 1
    assert conclusion[0].startswith("The global economic outlook continues to be shaped by")


def test_an_edition_filed_under_the_wrong_month_is_refused():
    try:
        parse_briefing(fixture("2026-08"), edition("2026-07"))
    except SoeError as exc:
        assert "disagree" in str(exc)
    else:
        raise AssertionError("an article dated August was accepted as the July edition")


def test_a_page_that_is_not_the_article_is_refused():
    try:
        parse_summary("<html><body><p>Some other RBI page</p></body></html>")
    except SoeError as exc:
        assert "not a State of the Economy article" in str(exc)
    else:
        raise AssertionError("a page without the article was read as one")


def test_a_changed_layout_is_refused_rather_than_guessed():
    """
    A page whose summary paragraph has gone is a layout change, not a licence to
    quote the next paragraph, which belongs to a section and would read as the
    month's summary.
    """
    page = fixture("2026-08")
    page = page.replace(parse_summary(page), "Summary to follow.", 1)
    try:
        parse_summary(page)
    except SoeError as exc:
        assert "layout has changed" in str(exc)
    else:
        raise AssertionError("a truncated opening paragraph was published as the summary")


# ── What changed since last month ──────────────────────────────────────────

def test_sentences_are_not_split_inside_a_figure():
    """An early parser split on every full stop and reported CPI as "from 4."."""
    from data.processors.rbi_soe import summary_sentences

    sentences = summary_sentences(
        "Headline CPI inflation rose to 4.45 per cent in July. Exports reached US$ 44.2 billion.")
    assert len(sentences) == 2
    assert "4.45 per cent" in sentences[0]
    assert "US$ 44.2 billion" in sentences[1]


def test_each_section_gives_its_opening_verdict_with_the_figures_in_it():
    """The point of using sections rather than the summary: RBI's numbers come along."""
    from data.processors.rbi_soe import parse_topics

    topics = parse_topics(fixture("2026-08"))
    assert set(topics) == {"Inflation", "Demand", "Supply", "Money and credit", "Global"}
    assert len(set(topics.values())) == len(topics)          # no sentence shown twice
    assert "4.45 per cent" in topics["Inflation"] and "from 4.38 per cent in June" in topics["Inflation"]
    assert topics["Money and credit"].startswith("System liquidity improved")


def test_chart_pointers_are_dropped_from_a_quoted_sentence():
    """"(Chart III.5a)" sends the reader to a picture that is not on this page."""
    from data.processors.rbi_soe import parse_topics

    for topic in parse_topics(fixture("2026-07")).values():
        assert "Chart" not in topic and "(Table" not in topic


def test_a_month_is_paired_with_the_one_before_it():
    from data.processors.rbi_soe import compare_editions

    changes = compare_editions(fixture("2026-08"), "2026-08", fixture("2026-07"), "2026-07")
    assert [c["topic"] for c in changes] == [
        "Inflation", "Demand", "Supply", "Money and credit", "Global"]

    inflation = changes[0]
    assert "4.45 per cent" in inflation["now"]
    assert "4.4 per cent in June 2026" in inflation["before"]
    assert (inflation["now_month"], inflation["before_month"]) == ("2026-08", "2026-07")


def test_both_sides_of_a_comparison_are_quoted_from_their_own_edition():
    """Neither side may be reworded: each must appear in the edition it claims."""
    from data.processors.rbi_soe import compare_editions

    # The article's own words, with only the markup and footnote markers taken
    # out — the same cleanup the parser does, and nothing more.
    from data.processors.rbi_soe import _article_table, _clean, _paragraphs

    pages = {month: " ".join(_clean(p) for p in _paragraphs(_article_table(fixture(month))))
             for month in ("2026-08", "2026-07")}
    for change in compare_editions(fixture("2026-08"), "2026-08", fixture("2026-07"), "2026-07"):
        for side, month in (("now", "now_month"), ("before", "before_month")):
            # Chart pointers are removed, so the sentence is checked up to the first one.
            opening = change[side].split(" (Chart")[0][:60]
            assert opening in pages[change[month]], f"{change['topic']} {side} is not verbatim"


def test_a_section_one_month_does_not_carry_is_left_out():
    """An edition without a section is simply not paired on that topic."""
    from data.processors.rbi_soe import compare_editions, parse_topics

    without = fixture("2026-07").replace('class="head">Inflation<', 'class="head">Prices and Costs<')
    assert "Inflation" not in parse_topics(without)
    topics = [c["topic"] for c in compare_editions(fixture("2026-08"), "2026-08", without, "2026-07")]
    assert "Inflation" not in topics and "Demand" in topics


def test_an_unreadable_previous_edition_leaves_the_briefing_without_a_comparison():
    from data.processors.rbi_soe import compare_editions

    assert compare_editions(fixture("2026-08"), "2026-08", fixture("2026-08"), "2026-08") == []


def test_words_split_by_the_printed_columns_are_rejoined():
    """RBI's own hyphens stay: only a one-off split of a word the article prints whole is joined."""
    from data.processors.rbi_soe import mend_split_words

    page = ('<table><tr><td><b>State of the Economy</b></td></tr><tr><td><p>Persistent pres-sures. Price pressures '
            'eased; cost pressures did not. The southwest monsoon, a southwest wind and the west. South-west rain. '
            'Yields were range-bound, then rangebound.</p></td></tr></table>')
    assert mend_split_words("Persistent pres-sures", page) == "Persistent pressures"
    assert mend_split_words("South-west rain", page) == "South-west rain"            # "west" is a word here
    assert mend_split_words("range-bound yields", page) == "range-bound yields"      # printed whole only once


def test_one_failed_reading_does_not_remove_the_last_briefing():
    """On 28 November 2026 a single failed reading deleted the saved briefing for a week."""
    workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/india.yml").read_text()
    assert 'rm -f "assets/india/$MONTH_FOLDER/soe.json"' not in workflow
    assert 'cp "output/india/$MONTH_FOLDER/soe.json" "assets/india/$MONTH_FOLDER/"' in workflow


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
