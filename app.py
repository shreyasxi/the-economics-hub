"""
The Economics Hub — Streamlit Dashboard
Author: Shreyas Urgunde  |  shreyasxi.github.io

Publication dashboard of four pages of charts and an Analysis page, each with its own link:
  Weekly Markets (/)  · World (/world)  · India (/india)  · RBI Sentinel (/rbi-sentinel)
  · Analysis (/analysis)

Charts are served from assets/ (git-tracked, deployed) with a local
fallback to output/ for development. Pipeline controls are gated
behind PIPELINE_KEY — only visible to the publisher.
"""

from __future__ import annotations

import html
import importlib
import json
import math
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from charts.loader import (
    chart_key,
    get_charts,
    group_charts,
    is_pipeline_admin,
)
# The module itself, not just names from it: chart titles are read through
# _chart_title() so a change to charts/loader.py takes effect on the next run
# rather than on the next reboot. See _chart_title.
import charts.loader as _loader
# config.analysis is imported by _analysis_config(), where a slip in it stops one page.
import config.insights as _insights
import config.news_settings as _news_settings
import config.resources as _resources
import config.signals_settings as _signals_settings
import config.soe_settings as _soe_settings
import config.weekly_settings as _weekly_settings
import config.world_settings as _world_settings

import data.processors.substack as _substack
from rbi_sentinel.config import DOC_GOVERNOR, DOC_MINUTES, DOC_RESOLUTION
import rbi_sentinel.cleaners.policy_facts as _policy_facts
import rbi_sentinel.db.manager as _manager
from rbi_sentinel.db.manager import get_latest_composite
from rbi_sentinel.sentiment.score_normalizer import _DOC_WEIGHTS

from data.paths import INDIA_DB

PROJECT_ROOT = Path(__file__).resolve().parent


def get_insight(filename: str | Path) -> str | None:
    """
    Chart insight text, always from the current config/insights.py.

    Streamlit Cloud re-runs app.py after a push without re-importing modules,
    so a cached config.insights lacks any chart text added since and the
    chart's expander silently disappears. Reload when the file has changed.
    """
    mtime = Path(_insights.__file__).stat().st_mtime
    if getattr(_insights, "_loaded_mtime", None) != mtime:
        importlib.reload(_insights)
        _insights._loaded_mtime = mtime
    return _insights.get_insight(filename)

# ---------------------------------------------------------------------------
# Page configuration — must be the first Streamlit call
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="The Economics Hub",
    page_icon=str(PROJECT_ROOT / "assets" / "brand" / "econhub_logo.jpg"),
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    /* ── Google Fonts: Inter (UI) + Merriweather (body) + Playfair Display (Masthead)
       + Dancing Script (the script "The" of the wordmark, in the footer) ── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Merriweather:ital,wght@0,700;0,900;1,400&family=Playfair+Display:wght@700;900&family=Newsreader:ital,opsz,wght@0,6..72,400..700;1,6..72,400..600&family=Dancing+Script:wght@700&display=swap');

    /* ── Global base ── */
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }

    /* ── Reduce Streamlit's default top padding ── */
    .main .block-container {
        padding-top: 1.0rem;
        padding-bottom: 2rem;
    }

    /* ═══ RBI policy panel ═══════════════════════════════════════════ */

    /* ── Tab header ──────────────────────────────────────────────────────
       Replaces the italic abstract callout and the separate masthead bar:
       a title and one-line standfirst on the left, the latest meeting on
       the right, closed by a navy rule. The full method stays one click
       away in the expander below. */
    .rbi-head {
        display: flex; justify-content: space-between; align-items: flex-end;
        gap: 0.8rem 2rem; flex-wrap: wrap;
        margin: 0.4rem 0 1rem 0; padding-bottom: 0.85rem;
        border-bottom: 2px solid #0A1F3D;
    }
    .rbi-head-text { flex: 1 1 28rem; min-width: 0; }
    .rbi-head-title {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 1.45rem; font-weight: 800; letter-spacing: 0.04em;
        text-transform: uppercase; color: #0A1F3D;
        line-height: 1.15; margin: 0 0 0.35rem 0;
    }
    .rbi-head-dek {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.9rem; font-weight: 400; color: #4A5262;
        line-height: 1.5; margin: 0; max-width: 46rem;
    }
    /* Jump links under each page's standfirst */
    .tab-jump {
        display: flex; flex-wrap: wrap; gap: 0.4rem 0.45rem;
        margin: 0.75rem 0 0 0;
    }
    .tab-jump a {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.7rem; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase;
        color: #0A1F3D !important; text-decoration: none !important;
        border: 1px solid #C9D2DE; border-radius: 999px; background: #FFFFFF;
        padding: 0.28rem 0.7rem; white-space: nowrap;
        transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
    }
    .tab-jump a:hover, .tab-jump a:focus-visible {
        background: #0A1F3D; border-color: #0A1F3D; color: #FFFFFF !important;
    }
    /* Land a jumped-to section below Streamlit's fixed top bar, and glide there */
    .section-header[id], .w-eyebrow[id] { scroll-margin-top: 4.5rem; }
    html, [data-testid="stAppViewContainer"], [data-testid="stMain"] { scroll-behavior: smooth; }
    @media (prefers-reduced-motion: reduce) {
        html, [data-testid="stAppViewContainer"], [data-testid="stMain"] { scroll-behavior: auto; }
    }

    .rbi-head-note {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.82rem; font-style: italic; font-weight: 400; color: #6B7280;
        line-height: 1.5; margin: 0.45rem 0 0 0; max-width: 46rem;
    }
    .rbi-head-note a { color: #6B7280; text-decoration: underline; }
    .rbi-head-meta {
        display: flex; flex-direction: column; align-items: flex-end;
        gap: 0.2rem; white-space: nowrap;
    }
    .rbi-head-meta-label {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.62rem; font-weight: 700; letter-spacing: 0.13em;
        text-transform: uppercase; color: #7A828F;
    }
    .rbi-head-meta-value {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 1.0rem; font-weight: 700; color: #0A1F3D;
        font-variant-numeric: tabular-nums;
    }

    /* ── Methodology tables: navy header row, white text ── */
    .method-table {
        width: 100%; border-collapse: collapse; margin: 0.4rem 0 1.1rem 0;
        font-family: 'Inter', sans-serif; font-size: 0.86rem;
    }
    .method-table th {
        background: #003366; color: #FFFFFF; font-weight: 700;
        text-align: left; padding: 0.55rem 0.8rem; border: 1px solid #003366;
    }
    .method-table td {
        padding: 0.5rem 0.8rem; border: 1px solid #DDE2E9; color: #24282F;
        vertical-align: top;
    }
    .method-table tbody tr:nth-child(even) td { background: rgba(0,51,102,0.03); }

    /* ── Decision strip ──────────────────────────────────────────────────
       The cycle's facts in one row between the method note and the charts.
       Separation is carried by whitespace, not rules: no dividers between
       cells or groups, a wide column gap, and a faint outer edge only so the
       panel reads as one object on the page ground. Figures are tabular
       lining numerals; colour appears only where it carries direction. */
    .mpc-exec-head, .mpc-exec-body, .mpc-sources { --mpc-gap: 1.15rem; }
    .dx {
        display: grid; grid-template-columns: 2fr 2fr 2fr 1.1fr;
        column-gap: 2.6rem; row-gap: 1.4rem;
        background: #FCFCFD;
        border: 1px solid #E8EBF0; border-radius: 12px;
        box-shadow: 0 8px 26px -20px rgba(10,31,61,0.16);
        padding: 1.15rem 1.7rem 1.25rem 1.7rem;
        margin: 0.9rem 0 1.6rem 0;
    }
    .dx-group { min-width: 0; }
    .dx-group-label {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.66rem; font-weight: 700; letter-spacing: 0.12em;
        text-transform: uppercase; color: #0A1F3D;
        margin: 0 0 0.8rem 0; white-space: nowrap;
    }
    .dx-cells {
        display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr));
        column-gap: 1.5rem;
    }
    .dx-cell { display: flex; flex-direction: column; gap: 0.3rem; min-width: 0; }
    .dx-label {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.64rem; font-weight: 600; letter-spacing: 0.08em;
        text-transform: uppercase; color: #7A828F; white-space: nowrap;
    }
    .dx-value {
        font-family: 'Inter', 'SF Pro Display', -apple-system, 'Helvetica Neue', Arial, sans-serif;
        font-size: clamp(1.35rem, 1.6vw, 1.75rem); font-weight: 600; letter-spacing: -0.025em;
        line-height: 1.05; color: #0A1F3D; white-space: nowrap;
        font-variant-numeric: tabular-nums lining-nums;
        font-feature-settings: 'tnum' 1, 'lnum' 1;
    }
    .dx-unit {
        font-size: 0.95rem; font-weight: 500; letter-spacing: 0;
        color: #7A828F; margin-left: 0.1rem;
    }
    .dx-date { font-size: clamp(1.1rem, 1.25vw, 1.35rem); letter-spacing: -0.015em; }
    .dx-missing { color: #B4BAC3; font-weight: 400; }
    .dx-sub {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.74rem; font-weight: 500; color: #6B7380;
        line-height: 1.35; font-variant-numeric: tabular-nums;
    }
    .dx-sub b { font-weight: 700; }
    @media (max-width: 1200px) {
        .dx { grid-template-columns: 1fr 1fr; }
    }
    @media (max-width: 640px) {
        .dx { grid-template-columns: 1fr; padding: 1rem 1.1rem; }
        .dx-value { font-size: 1.5rem; }
    }
    .mpc-d-hike { color: #A61B29; }
    .mpc-d-cut  { color: #1F4E79; }
    .mpc-hawkish { color: #A61B29; }
    .mpc-dovish  { color: #1F4E79; }
    .mpc-neutral { color: #4A5262; }

    /* ── Executive summary ──────────────────────────────────────────────
       Heading sits on the page with a rule beneath it rather than in a
       tinted box; the narrative below keeps the locked body typography. */
    .tab-jump a.rbi-archive-link {
        background:#0A1F3D; border-color:#0A1F3D; color:#FFFFFF!important;
        border-radius:999px; padding:.5rem 1.1rem;
        text-decoration:underline!important; text-underline-offset:3px;
    }
    .tab-jump a.rbi-archive-link:hover {background:#16365A;border-color:#16365A;}
    .mpc-exec-head {
        padding: 0 0 0.65rem 0; margin-bottom: 1rem;
        border-bottom: 2px solid #0A1F3D;
    }
    .mpc-exec-title {
        font-family: 'Inter', sans-serif; font-size: 1.02rem; font-weight: 900;
        color: #0A1F3D; text-transform: uppercase; letter-spacing: 0.07em;
        margin: 0 0 0.25rem 0; line-height: 1.2;
    }
    .mpc-exec-sub {
        font-family: 'Inter', sans-serif; font-size: 0.8rem; font-weight: 400;
        font-style: italic; color: #4A5262; margin: 0; line-height: 1.4;
    }
    .mpc-exec-body { margin-bottom: var(--mpc-gap); padding: 0 0.1rem; }

    /* ── Key takeaways ───────────────────────────────────────────────────
       Five scannable lines ahead of the narrative. A fixed label column
       lets the eye run down the topics, then across to the one fact that
       matters; spacing, not bullets or rules, separates the rows. */
    .mpc-tk {
        list-style: none; margin: 0 0 1.35rem 0; padding: 0 0 1.1rem 0;
        border-bottom: 1px solid #E3E7EC;
    }
    .mpc-tk li {
        display: grid; grid-template-columns: 7.4rem minmax(0, 1fr);
        column-gap: 0.9rem; align-items: baseline;
        margin: 0 0 0.62rem 0; padding: 0;
    }
    .mpc-tk li:last-child { margin-bottom: 0; }
    .mpc-tk-label {
        font-family: 'Inter', sans-serif; font-size: 0.66rem; font-weight: 700;
        letter-spacing: 0.1em; text-transform: uppercase; color: #0A1F3D;
    }
    .mpc-tk-text {
        font-family: 'Inter', sans-serif; font-size: 0.9rem; color: #24282F;
        line-height: 1.5; font-variant-numeric: tabular-nums;
    }
    .mpc-tk-text b { font-weight: 700; color: #0A1F3D; }
    .mpc-tk-text b.mpc-hawkish { color: #A61B29; }
    .mpc-tk-text b.mpc-dovish { color: #1F4E79; }
    .mpc-tk-text q { font-style: italic; quotes: "\\201C" "\\201D"; }
    .mpc-tk-src { color: #6B7380; font-size: 0.8rem; white-space: nowrap; }
    .mpc-tk-fig {
        color: #4A5262; white-space: nowrap; cursor: help;
        text-decoration: underline dotted #B4BAC3; text-underline-offset: 3px;
    }
    @media (max-width: 640px) {
        .mpc-tk li { grid-template-columns: 1fr; row-gap: 0.15rem; }
    }

    /* LOCKED — approved typography for the narrative paragraphs. */
    .mpc-body {
        font-family: 'Inter', sans-serif; font-size: 0.9rem; color: #24282F;
        line-height: 1.72; text-align: left; margin: 0 0 0.85rem 0;
    }
    .mpc-body:last-of-type { margin-bottom: 0; }

    /* ── Source documents ──────────────────────────────────────────────
       Sits under the Stance Meter as a references strip rather than a
       white card: no fill, no shadow. A short navy rule and eyebrow open
       it, and the three documents run as columns divided by hairlines —
       the chart column is wide enough that a stacked list wasted it. */
    .mpc-sources { margin-top: 1.1rem; }
    .mpc-sources-label {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.7rem; font-weight: 700; letter-spacing: 0.13em;
        text-transform: uppercase; color: #7A828F;
        margin: 0 0 0.7rem 0; padding-top: 0.6rem;
        border-top: 2px solid #0A1F3D; display: inline-block;
    }
    .mpc-sources-note {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.68rem;
        color: #6B7380;
        line-height: 1.4;
        margin: 0.55rem 0 0 0;
        text-align: left;
    }
    .mpc-prov {
        list-style: none; padding: 0; margin: 0;
        display: grid; grid-template-columns: repeat(3, 1fr);
        border-top: 1px solid #D5DAE1; border-bottom: 1px solid #D5DAE1;
    }
    .mpc-prov li {
        display: flex; flex-direction: column; gap: 0.45rem;
        padding: 0.85rem 1rem 0.9rem 1rem; margin: 0;
        border-left: 1px solid #E3E7EC; min-width: 0;
    }
    /* Share row tracks across the three columns so a name that wraps to
       two lines does not push its score out of line with the others. */
    @supports (grid-template-rows: subgrid) {
        .mpc-prov li {
            display: grid; grid-row: span 4; grid-template-rows: subgrid;
            row-gap: 0.45rem; align-items: end;
        }
        .mpc-prov li > .mpc-doc-top { align-self: start; }
    }
    .mpc-prov li:first-child { border-left: none; padding-left: 0.1rem; }
    /* Row 1: document name, with its weight in the composite beneath —
       stacked rather than side by side so "Governor's Statement" never
       wraps the weight and knocks the three columns out of line. */
    .mpc-doc-top {
        display: flex; flex-direction: column; align-items: flex-start;
        gap: 0.18rem;
    }
    .mpc-prov a {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.98rem; font-weight: 600; color: #0A1F3D;
        text-decoration: none;
        border-bottom: 1px solid rgba(10,31,61,0.22);
    }
    .mpc-prov a::after { content: " \\2197"; font-size: 0.8rem; color: #7A828F; }
    .mpc-prov a:hover { border-bottom-color: #0A1F3D; }
    .mpc-doc-weight {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.7rem; font-weight: 700; letter-spacing: 0.1em;
        text-transform: uppercase; color: #7A828F; white-space: nowrap;
    }
    /* Row 2: the document's own stance score */
    .mpc-doc-score {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 1.75rem; font-weight: 600; letter-spacing: -0.02em;
        line-height: 1; font-variant-numeric: tabular-nums lining-nums;
    }
    .mpc-doc-dir {
        font-size: 0.78rem; font-weight: 700; letter-spacing: 0.04em;
        margin-left: 0.45rem; vertical-align: 0.2em;
    }
    /* Row 3: position on the bounded [-1, +1] scale, centre tick at 0 */
    .mpc-doc-track {
        position: relative; display: block; height: 10px; margin: 0.1rem 0;
    }
    .mpc-doc-track::before {
        content: ""; position: absolute; left: 0; right: 0; top: 50%;
        height: 2px; margin-top: -1px; border-radius: 1px;
        background: linear-gradient(90deg, #1F4E79 0%, #D5DAE1 50%, #A61B29 100%);
        opacity: 0.35;
    }
    .mpc-doc-track::after {
        content: ""; position: absolute; left: 50%; top: 0;
        width: 1px; height: 10px; background: #9AA2AD;
    }
    .mpc-doc-track i {
        position: absolute; top: 50%; width: 9px; height: 9px;
        margin: -4.5px 0 0 -4.5px; border-radius: 50%;
        border: 1.5px solid #F4F5F7; z-index: 1;
    }
    .mpc-dot-hawkish { background: #A61B29; }
    .mpc-dot-dovish  { background: #1F4E79; }
    .mpc-dot-neutral { background: #4A5262; }
    /* Row 4: provenance */
    .mpc-prov-meta {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.8rem; font-weight: 500; color: #6B7380;
        white-space: nowrap; font-variant-numeric: tabular-nums;
    }

    @media (max-width: 640px) {
        .mpc-prov { grid-template-columns: 1fr; }
        .mpc-prov li { display: flex; grid-row: auto; }
        .mpc-prov li { border-left: none; border-top: 1px solid #E3E7EC; padding-left: 0.1rem; }
        .mpc-prov li:first-child { border-top: none; }
    }

    /* ═══ World page ═══════════════════════════════════════════════════ */

    /* ── Panel eyebrow: small caps label over each HTML panel ── */
    .w-eyebrow {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.68rem; font-weight: 700; letter-spacing: 0.12em;
        text-transform: uppercase; color: #0A1F3D; margin: 0 0 0.6rem 0;
    }
    .w-foot {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.72rem; color: #6B7380; line-height: 1.5; margin: 0.55rem 0 0 0;
    }
    /* Eyebrow with the page header's heavy navy rule beneath it */
    .w-eyebrow.is-ruled { padding-bottom: 0.55rem; border-bottom: 2px solid #0A1F3D; }

    /* ── Central bank strip: same card and figures as the RBI decision
       strip, one column per bank; colour only on hike/cut. ── */
    .wcb {
        display: grid; grid-template-columns: repeat(6, minmax(0, 1fr));
        column-gap: 1.6rem; row-gap: 1.3rem;
        background: #FCFCFD; border: 1px solid #E8EBF0; border-radius: 12px;
        box-shadow: 0 8px 26px -20px rgba(10,31,61,0.16);
        padding: 1.1rem 1.5rem 1.2rem 1.5rem; margin: 0.3rem 0 1.8rem 0;
    }
    .wcb-tile { display: flex; flex-direction: column; gap: 0.28rem; min-width: 0; }
    .wcb-tile.is-india { border-left: 3px solid #FF9933; padding-left: 0.8rem; }
    .wcb-bank {
        line-height: 1.2;
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 1.05rem; font-weight: 800; letter-spacing: 0.01em;
        color: #0A1F3D; margin: 0 0 0.1rem 0;
    }
    .wcb-rate {
        font-family: 'Inter', 'SF Pro Display', -apple-system, sans-serif;
        font-size: clamp(1.25rem, 1.45vw, 1.6rem); font-weight: 600; letter-spacing: -0.025em;
        line-height: 1.1; color: #0A1F3D; white-space: nowrap; margin: 0.1rem 0 0 0;
        font-variant-numeric: tabular-nums lining-nums;
    }
    .wcb-label, .wcb-sub, .wcb-next {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.73rem; line-height: 1.35; margin: 0; color: #6B7380;
        font-variant-numeric: tabular-nums;
    }
    .wcb-label { font-size: 0.64rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: #7A828F; }
    .wcb-next { color: #24282F; font-weight: 600; }
    @media (max-width: 1200px) { .wcb { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
    @media (max-width: 640px)  { .wcb { grid-template-columns: repeat(2, minmax(0, 1fr)); padding: 1rem; } }

    /* ── Calendar: date column + event, spacing not rules ── */
    .wcal { list-style: none; margin: 0; padding: 0; }
    .wcal li {
        display: grid; grid-template-columns: 5.6rem minmax(0, 1fr);
        column-gap: 0.8rem; align-items: baseline;
        padding: 0.42rem 0; border-bottom: 1px solid #ECEFF3;
    }
    .wcal li:last-child { border-bottom: none; }
    .wcal-date {
        font-family: 'Inter', sans-serif; font-size: 0.78rem; font-weight: 700;
        color: #0A1F3D; font-variant-numeric: tabular-nums; white-space: nowrap;
    }
    .wcal-what { font-family: 'Inter', sans-serif; font-size: 0.86rem; color: #24282F; }
    .wcal-what small { color: #7A828F; font-size: 0.74rem; margin-left: 0.35rem; }
    .wcal-cb .wcal-what { font-weight: 600; color: #0A1F3D; }
    .wcal-in .wcal-what { color: #B35C00; }

    /* ═══ News strip: The week in headlines ══════════════════════════════
       Drawn only when the weekly edition folder has a news.json (generate_news.py).
       Editorial, not a card: it sits on the page background and is built from
       type, hairline rules and spacing. Headlines are set in Newsreader, a serif
       drawn for news; everything around them stays in the site's Inter.
       World leads (lead story over a two-by-two grid); India runs as a narrower
       column. Plain p, a and heading elements are avoided or scoped, because
       Streamlit's markdown styles those elements with higher specificity. */
    .nh {
        --nh-ink: #0A1F3D;          /* headlines */
        --nh-text: #2B3340;
        --nh-muted: #6A7280;        /* meta */
        --nh-faint: #A2AAB5;        /* separators, icons */
        --nh-rule: #D7DDE4;         /* hairlines on the page background */
        --nh-world: #1F4E79;
        --nh-india: #A85600;
        --nh-india-mark: #EE8A1F;
        margin: 2.2rem 0 3.2rem 0;
        font-family: 'Inter', -apple-system, sans-serif;
    }

    /* ── Header: title and week on the left, method on the right ── */
    .nh-head {
        position: relative;
        display: flex; align-items: flex-end; justify-content: space-between;
        gap: 0.6rem 2rem; flex-wrap: wrap;
        padding-bottom: 0.85rem; border-bottom: 1px solid var(--nh-ink);
    }
    .nh-head-l { display: flex; align-items: baseline; flex-wrap: wrap; gap: 0.2rem 0; min-width: 0; }
    .nh-title {
        font-family: 'Newsreader', Georgia, 'Times New Roman', serif; font-optical-sizing: auto;
        font-size: 1.46rem; font-weight: 600; line-height: 1.1; letter-spacing: -0.01em;
        color: var(--nh-ink);
    }
    .nh #nh-title { scroll-margin-top: 96px; }
    .nh-week {
        font-size: 0.8rem; font-weight: 500; color: var(--nh-muted); white-space: nowrap;
        font-variant-numeric: tabular-nums lining-nums;
        margin-left: 1rem; padding-left: 1rem; border-left: 1px solid var(--nh-rule);
    }
    .nh-how { position: static; }
    .nh-how > summary {
        list-style: none; cursor: pointer; user-select: none;
        display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.2rem 0;
        font-size: 0.76rem; font-weight: 600; color: var(--nh-text);
        transition: color 0.15s ease;
    }
    .nh-how > summary::-webkit-details-marker { display: none; }
    .nh-how > summary::marker { content: ""; }
    .nh-how > summary svg { width: 15px; height: 15px; color: var(--nh-muted); transition: color 0.15s ease; }
    .nh-how > summary:hover, .nh-how[open] > summary { color: var(--nh-world); }
    .nh-how > summary:hover svg, .nh-how[open] > summary svg { color: var(--nh-world); }
    .nh-how > summary:focus-visible { outline: 2px solid var(--nh-world); outline-offset: 3px; border-radius: 3px; }
    .nh-how-panel {
        position: absolute; right: 0; top: calc(100% + 0.65rem); z-index: 30;
        width: min(27rem, 100%); box-sizing: border-box;
        background: #FFFFFF; border: 1px solid #E2E7ED; border-radius: 10px;
        box-shadow: 0 22px 48px -22px rgba(10,31,61,0.30), 0 2px 6px -2px rgba(10,31,61,0.06);
        padding: 0.95rem 1.1rem 1rem 1.1rem;
        font-size: 0.8rem; line-height: 1.55; color: var(--nh-text);
    }
    .nh-how-panel span { display: block; }
    .nh-how-panel span + span { margin-top: 0.55rem; }
    .nh-how-panel b { font-weight: 600; color: var(--nh-ink); }
    .nh-how-panel .nh-how-foot { color: var(--nh-muted); font-size: 0.74rem; text-wrap: balance; }

    /* ── Columns: World wide, India narrow, a hairline centred in the gap ── */
    .nh-grid {
        display: grid; grid-template-columns: minmax(0, 1.62fr) minmax(0, 1fr);
        column-gap: 3.5rem; margin-top: 1.6rem;
    }
    .nh-grid.is-single { grid-template-columns: minmax(0, 1fr); }
    .nh-col { position: relative; min-width: 0; }
    .nh-col + .nh-col::before {
        content: ""; position: absolute; left: -1.75rem; top: 0.25rem; bottom: 0.4rem;
        width: 1px; background: var(--nh-rule);
    }
    .nh-region {
        display: flex; align-items: center; gap: 0.6rem; margin: 0 0 1.15rem 0;
        font-size: 0.8rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase;
        color: var(--nh-ink);
    }
    .nh-region::before { content: ""; flex: none; width: 9px; height: 9px; border-radius: 1px; background: var(--nh-world); }
    .nh-region::after { content: ""; flex: 1; height: 1px; background: var(--nh-rule); }
    .nh-col.is-india .nh-region { color: var(--nh-india); }
    .nh-col.is-india .nh-region::before { background: var(--nh-india-mark); }

    /* ── A story: kicker, headline, meta. The whole block is the link. ── */
    .nh-story { position: relative; min-width: 0; }
    .nh-kicker {
        display: flex; align-items: center; gap: 0.55rem; margin: 0 0 0.45rem 0;
        font-size: 0.64rem; font-weight: 700; letter-spacing: 0.13em; text-transform: uppercase;
        color: var(--nh-world);
    }
    .nh-col.is-india .nh-kicker { color: var(--nh-india); }
    .nh-rank {
        font-weight: 600; letter-spacing: 0.04em; color: var(--nh-ink);
        font-variant-numeric: tabular-nums lining-nums;
    }
    .nh-rank::after {
        content: ""; display: inline-block; width: 16px; height: 1px; margin-left: 0.55rem;
        vertical-align: middle; background: var(--nh-faint);
    }
    .nh a.nh-link { color: inherit !important; text-decoration: none !important; }
    .nh a.nh-link::after { content: ""; position: absolute; inset: 0; z-index: 1; }
    .nh a.nh-link:focus-visible { outline: none; }
    .nh-story:focus-within { outline: 2px solid var(--nh-world); outline-offset: 5px; border-radius: 2px; }
    .nh-hl {
        display: block;
        font-family: 'Newsreader', Georgia, 'Times New Roman', serif; font-optical-sizing: auto;
        font-weight: 560; color: var(--nh-ink); text-wrap: balance;
        transition: color 0.15s ease;
    }
    .nh-lead .nh-hl { font-size: 1.78rem; line-height: 1.14; letter-spacing: -0.017em; }
    .nh-col.is-india .nh-lead .nh-hl { font-size: 1.36rem; line-height: 1.2; letter-spacing: -0.012em; }
    .nh-item .nh-hl { font-size: 1.12rem; line-height: 1.3; letter-spacing: -0.006em; }
    .nh-hl-text {
        text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 0.17em;
        text-decoration-color: transparent; transition: text-decoration-color 0.15s ease;
    }
    .nh-story:hover .nh-hl { color: #0F3563; }
    .nh-story:hover .nh-hl-text { text-decoration-color: rgba(15,53,99,0.4); }
    .nh-nowrap { white-space: nowrap; }
    .nh-ext {
        display: inline-block; width: 0.46em; height: 0.46em; margin-left: 0.28em; vertical-align: 0.3em;
        color: var(--nh-faint); transition: transform 0.18s ease, color 0.18s ease;
    }
    .nh-story:hover .nh-ext { color: var(--nh-world); transform: translate(1.5px, -1.5px); }
    .nh-col.is-india .nh-story:hover .nh-ext { color: var(--nh-india); }

    .nh-meta {
        display: flex; align-items: center; flex-wrap: wrap; gap: 0.3rem 0.6rem; margin: 0.6rem 0 0 0;
        font-size: 0.74rem; line-height: 1.3; color: var(--nh-muted);
        font-variant-numeric: tabular-nums lining-nums;
    }
    .nh-pub { display: inline-flex; align-items: center; gap: 0.3rem; font-weight: 600; color: var(--nh-text); }
    .nh-lock { width: 9px; height: 10px; color: var(--nh-faint); flex: none; }
    .nh-sep { flex: none; width: 3px; height: 3px; border-radius: 50%; background: var(--nh-faint); }
    .nh-cov { position: relative; z-index: 2; display: inline-flex; align-items: center; gap: 0.45rem; cursor: help; }
    .nh-pips { display: inline-flex; gap: 2px; }
    .nh-pips i { display: block; width: 9px; height: 3px; border-radius: 1px; background: var(--nh-rule); }
    .nh-pips i.on { background: var(--nh-world); }
    .nh-col.is-india .nh-pips i.on { background: var(--nh-india-mark); }
    .nh-sr {
        position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0; overflow: hidden;
        clip: rect(0 0 0 0); white-space: nowrap; border: 0;
    }

    .nh-lead { padding: 0 0 1.4rem 0; }
    .nh-rest { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 2.4rem; }
    .nh-col.is-india .nh-rest { grid-template-columns: minmax(0, 1fr); }
    .nh-item { border-top: 1px solid var(--nh-rule); padding: 1.05rem 0 1.2rem 0; }

    @media (prefers-reduced-motion: reduce) {
        .soe-more > summary svg { transition: none; }
        .nh-hl, .nh-hl-text, .nh-ext, .nh-how > summary { transition: none; }
        .nh-story:hover .nh-ext { transform: none; }
    }
    @media (max-width: 1180px) {
        .nh-grid { grid-template-columns: minmax(0, 1fr); row-gap: 2.3rem; }
        .nh-col + .nh-col::before { display: none; }
        .nh-col.is-india .nh-rest { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .nh-col.is-india .nh-lead .nh-hl { font-size: 1.55rem; }
    }
    @media (max-width: 680px) {
        .nh { margin: 1.1rem 0 2.4rem 0; }
        .nh-title { font-size: 1.3rem; }
        .nh-week { margin-left: 0; padding-left: 0; border-left: none; flex-basis: 100%; margin-top: 0.3rem; }
        .nh-how { width: 100%; }
        .nh-how-panel { width: 100%; }
        .nh-lead .nh-hl, .nh-col.is-india .nh-lead .nh-hl { font-size: 1.38rem; line-height: 1.2; }
        .nh-item .nh-hl { font-size: 1.06rem; }
        .nh-rest, .nh-col.is-india .nh-rest { grid-template-columns: minmax(0, 1fr); }
    }
    /* ═══ end news strip ═══════════════════════════════════════════════ */

    /* ═══ State of the Economy: the RBI's monthly read, top of the India tab ══
       Drawn only when the India edition folder has a soe.json (generate_soe.py).
       Editorial like the headlines strip: no card, hairline rules, the RBI's own
       opening summary set in Newsreader. Every word inside is RBI's, so nothing
       here styles an interpretation — only the quote, its date and its source. */
    /* The palette is declared on both blocks, not only on the section: the
       month-on-month comparison is drawn in its own Streamlit column, beside the
       snapshot table, so it inherits nothing from the briefing above it. */
    .soe, .soe-changes {
        --soe-ink: #0A1F3D;
        --soe-text: #2B3340;
        --soe-muted: #6A7280;
        --soe-faint: #A2AAB5;
        --soe-rule: #D7DDE4;
        --soe-mark: #A85600;        /* the India tab's accent, as used by the headlines column */
        font-family: 'Inter', -apple-system, sans-serif;
    }
    .soe { margin: 1.6rem 0 2.6rem 0; }
    /* Inline-flex, so the rule under the title runs to the end of the edition
       date and stops there rather than across the whole column. */
    .soe-head {
        position: relative;
        display: inline-flex; align-items: flex-end;
        gap: 0.6rem 2rem; flex-wrap: wrap; max-width: 100%;
        padding-bottom: 0.7rem; border-bottom: 1px solid var(--soe-ink);
    }
    .soe-head-l { display: flex; align-items: baseline; flex-wrap: wrap; gap: 0.2rem 0; min-width: 0; }
    .soe-title {
        font-family: 'Newsreader', Georgia, 'Times New Roman', serif; font-optical-sizing: auto;
        font-size: 1.46rem; font-weight: 600; line-height: 1.1; letter-spacing: -0.01em;
        color: var(--soe-ink);
    }
    .soe-edition {
        font-size: 0.8rem; font-weight: 500; color: var(--soe-muted); white-space: nowrap;
        font-variant-numeric: tabular-nums lining-nums;
        margin-left: 1rem; padding-left: 1rem; border-left: 1px solid var(--soe-rule);
    }
    /* RBI's opening summary, set exactly as the Sentinel's executive-summary
       paragraphs (.mpc-body): same face, size, colour and leading. The two are
       the only long passages of prose on the site and they now read as one. */
    .soe-lede {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.9rem; font-weight: 400; line-height: 1.72; color: #24282F;
        margin: 1.1rem 0 0 0; max-width: 62rem;
    }
    /* What changed since last month: RBI's sentence on a topic above the one it
       wrote a month earlier, one topic to a row, each quote dated. It sits in
       the column beside the snapshot table, so it is set narrow: the month's
       numbers on the left, the month's words on the right. */
    .soe-changes { max-width: 62rem; }
    /* Set like the article's own title, a size down: the two are a pair, the
       briefing above and the month-on-month read beside the table. */
    .soe-chg-head {
        font-family: 'Newsreader', Georgia, 'Times New Roman', serif; font-optical-sizing: auto;
        font-size: 1.15rem; font-weight: 600; line-height: 1.15; letter-spacing: -0.01em;
        color: var(--soe-ink);
        padding-bottom: 0.6rem; border-bottom: 1px solid var(--soe-ink);
    }
    .soe-chg {
        display: grid; gap: 0.4rem 0;
        padding: 0.9rem 0 0.95rem 0; border-bottom: 1px solid var(--soe-rule);
    }
    .soe-chg-topic {
        font-size: 0.7rem; font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase;
        color: var(--soe-mark);
    }
    .soe-chg-lines { display: grid; gap: 0.55rem; }
    /* The date sits in its own column so a wrapped line does not run back under
       it: each quote keeps one straight left edge. */
    .soe-chg-now, .soe-chg-was {
        display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 0 0.55rem;
        align-items: start;
    }
    /* Both quotes are set in the body face rather than the title serif: five
       bold serif sentences stacked in a narrow column read as a slab. This
       month's is the same Inter as the summary above, a step heavier and in the
       darker ink, which separates it from last month's without the weight. */
    .soe-chg-now {
        font-family: 'Inter', -apple-system, sans-serif;
        font-size: 0.9rem; font-weight: 600; line-height: 1.6; color: var(--soe-ink);
    }
    .soe-chg-was { font-size: 0.83rem; line-height: 1.55; color: var(--soe-muted); }
    .soe-chg-when {
        padding: 0.06rem 0.34rem; border: 1px solid var(--soe-rule); border-radius: 3px;
        font-size: 0.64rem; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase;
        color: var(--soe-faint); white-space: nowrap;
    }
    .soe-chg-now .soe-chg-when { margin-top: 0.22rem; }
    .soe-chg-was .soe-chg-when { margin-top: 0.1rem; }
    /* This month's date is filled in the accent and last month's stays a faint
       outline, so which quote is current is read at a glance, not by comparing
       two months set in nearly the same weight. */
    .soe-chg-when.is-now {
        background: var(--soe-mark); border-color: var(--soe-mark);
        color: #FFFFFF; font-weight: 800;
    }

    .soe-more { margin-top: 0.9rem; }
    .soe-more > summary {
        list-style: none; cursor: pointer; user-select: none;
        display: inline-flex; align-items: center; gap: 0.4rem;
        font-size: 0.78rem; font-weight: 600; color: var(--soe-mark);
    }
    .soe-more > summary svg { width: 10px; height: 10px; transition: transform 0.15s ease; }
    .soe-more[open] > summary svg { transform: rotate(90deg); }
    .soe-more > summary:hover { text-decoration: underline; }
    .soe-more > summary::-webkit-details-marker { display: none; }
    .soe-more > summary::marker { content: ""; }
    .soe-more > summary:focus-visible { outline: 2px solid var(--soe-mark); outline-offset: 3px; border-radius: 3px; }
    .soe-concl {
        border-left: 2px solid var(--soe-rule); padding: 0.1rem 0 0.1rem 1rem; margin-top: 0.7rem;
        display: grid; gap: 0.7rem; max-width: 62rem;
        font-size: 0.9rem; line-height: 1.72; color: #24282F;
    }
    .soe-meta {
        display: flex; align-items: center; flex-wrap: wrap; gap: 0.45rem;
        margin-top: 1rem; padding-top: 0.7rem; border-top: 1px solid var(--soe-rule);
        font-size: 0.74rem; line-height: 1.3; color: var(--soe-muted);
        font-variant-numeric: tabular-nums lining-nums;
    }
    .soe-src { font-weight: 600; color: var(--soe-text); }
    .soe-dot { flex: none; width: 3px; height: 3px; border-radius: 50%; background: var(--soe-faint); }
    .soe-stale { color: var(--soe-mark); font-weight: 600; }
    .soe-link {
        display: inline-flex; align-items: center; gap: 0.28rem;
        color: var(--soe-mark) !important; font-weight: 600; text-decoration: none !important;
    }
    .soe-link:hover { text-decoration: underline !important; }
    .soe-link svg { width: 10px; height: 10px; }
    @media (max-width: 680px) {
        .soe { margin: 1rem 0 2rem 0; }
        .soe-title { font-size: 1.3rem; }
        .soe-edition { margin-left: 0; padding-left: 0; border-left: none; flex-basis: 100%; margin-top: 0.3rem; }
        .soe-changes { margin-top: 0.4rem; }
        /* The meta line wraps on a phone, which left a separator dot stranded
           at the end of a line; spacing carries the separation instead. */
        .soe-dot { display: none; }
        .soe-meta { column-gap: 0.9rem; }
    }
    /* ═══ end State of the Economy ═════════════════════════════════════ */

    /* ── Scoreboard ── */
    .wsb-wrap { overflow-x: auto; margin: 0.2rem 0 0 0; }
    .wsb {
        width: 100%; min-width: 760px; border-collapse: collapse;
        font-family: 'Inter', -apple-system, sans-serif; background: #FFFFFF;
        border-top: 2px solid #0A1F3D; border-bottom: 1px solid #D5DAE1;
    }
    /* Column titles: white on navy, as large as the economy names beside them */
    .wsb thead th {
        font-size: 0.9rem; font-weight: 700; letter-spacing: 0.01em;
        color: #FFFFFF; background: #0A1F3D; text-align: right;
        padding: 0.7rem 0.8rem; white-space: nowrap;
    }
    .wsb th:first-child, .wsb tbody th { text-align: left; }
    .wsb tbody th {
        font-size: 0.9rem; font-weight: 700; letter-spacing: 0;
        color: #0A1F3D; padding: 0.55rem 0.8rem; border-bottom: 1px solid #ECEFF3;
        white-space: nowrap;
    }
    .wsb tr.is-india th, .wsb tr.is-india td { background: rgba(255,153,51,0.06); }
    .wsb td {
        text-align: right; padding: 0.55rem 0.8rem; border-bottom: 1px solid #ECEFF3;
        vertical-align: top; white-space: nowrap;
    }
    .wsb-v {
        display: block; font-size: 1.02rem; font-weight: 600; color: #0A1F3D;
        font-variant-numeric: tabular-nums lining-nums; letter-spacing: -0.01em;
    }
    .wsb-m { display: block; font-size: 0.7rem; color: #7A828F; font-variant-numeric: tabular-nums; margin-top: 0.1rem; }
    .wsb-good { color: #1E7B45; font-weight: 600; }
    .wsb-bad  { color: #A61B29; font-weight: 600; }
    .wsb-flat { color: #7A828F; }
    .wsb-na { color: #B4BAC3; font-size: 0.78rem; font-style: italic; }
    .wsb-stale .wsb-v { color: #9AA2AD; }
    .wsb-flag { color: #B35C00; font-weight: 600; }

    /* ── Centered Section Divider ── */
    .section-divider {
        height: 2px; /* This controls the thickness */
        background-color: #003366; /* Your signature navy blue */
        width: 60%; /* 60% of the page width */
        margin: 2.0rem auto 2.0rem auto; /* The 'auto' on left/right perfectly centers it */
        border-radius: 2px; /* Gives the ends a slightly polished, rounded look */
    }

    /* ── Institutional masthead ──────────────────────────────────────────────
       Three levels, deliberately unalike, so a first-time reader takes them in
       order: the nameplate, then what the publication is, then who writes it.
       The descriptor is the one a stranger needs, so it is navy and banded
       between rules; the byline is grey sentence case and recedes.          */
    /* Streamlit styles h1 and p inside its markdown container, and those rules
       beat a bare class selector: every declaration it sets is forced here. */
    .insti-masthead {
        font-family: 'Playfair Display', Georgia, serif !important;
        font-size: 2.55rem !important;
        font-weight: 900 !important;
        letter-spacing: -0.005em !important;
        color: #0A1128 !important;
        text-align: center;
        text-transform: uppercase;
        margin: 0 !important;
        padding: 0 !important;
        line-height: 1.04 !important;
    }

    /* The band hugs its text (fit-content), so the rules read as a deliberate
       device rather than as a stray divider the width of the column. */
    .insti-descriptor {
        width: fit-content;
        max-width: 92%;
        margin: 1.15rem auto 0 auto !important;
        padding: 0.5rem 1.8rem 0.55rem 1.8rem !important;
        border-top: 1px solid rgba(0, 51, 102, 0.3);
        border-bottom: 1px solid rgba(0, 51, 102, 0.3);
        font-family: 'Inter', sans-serif !important;
        font-size: 0.84rem !important;
        font-weight: 700 !important;
        color: #003366 !important;
        text-align: center;
        letter-spacing: 0.2em !important;
        text-transform: uppercase;
        line-height: 1.45 !important;
    }

    /* The author's name is the one thing in the masthead a reader may want to
       follow, so it is a link — but it must not out-shout the strip it sits in,
       hence the same colour and a rule that only appears on hover. */
    a.insti-author, a.insti-author:visited {
        color: inherit !important;
        text-decoration: none !important;
        border-bottom: 1px solid rgba(0, 51, 102, 0.35);
        padding-bottom: 1px;
        transition: border-color 0.15s ease-in-out;
    }
    a.insti-author:hover {
        border-bottom-color: #003366;
    }

    /* A phone cannot hold 0.2em of tracking across that descriptor without
       breaking it into three ragged lines. */
    @media (max-width: 680px) {
        .insti-masthead { font-size: 1.62rem !important; }
        .insti-descriptor {
            font-size: 0.68rem !important;
            letter-spacing: 0.1em !important;
            padding: 0.45rem 0.9rem 0.5rem 0.9rem !important;
            margin-top: 0.9rem !important;
        }
    }

    /* The top margin replaces the "Updated every Saturday" line that used to
       hold the button off the descriptor band. */
    .substack-center-container {
        text-align: center;
        margin-top: 1.1rem;
        margin-bottom: 1.5rem;
    }

    .insti-rule {
        height: 2px;
        width: 100%;
        background: linear-gradient(90deg, rgba(0,51,102,0) 0%, rgba(0,51,102,1) 15%, rgba(0,51,102,1) 85%, rgba(0,51,102,0) 100%);
        margin-top: 0.5rem;
        margin-bottom: 2.5rem;
    }
    /* ── Substack call-to-action: navy button, external-link arrow ── */
    a.substack-cta {
        display: inline-flex;
        align-items: center;
        gap: 0.55rem;
        margin-top: 0.4rem;
        margin-bottom: 0.8rem;
        padding: 0.62rem 1.1rem 0.62rem 1.25rem;
        background: #003366;
        border: 1px solid #003366;
        border-radius: 6px;
        box-shadow: 0 1px 2px rgba(0, 31, 63, 0.12), 0 4px 12px rgba(0, 31, 63, 0.10);
        color: #FFFFFF !important;
        font-family: 'Inter', sans-serif;
        text-decoration: none !important;
        transition: background-color 0.2s ease, box-shadow 0.2s ease, transform 0.2s ease;
    }
    a.substack-cta:hover {
        background: #00264D;
        box-shadow: 0 2px 4px rgba(0, 31, 63, 0.16), 0 10px 24px rgba(0, 31, 63, 0.18);
        transform: translateY(-1px);
        color: #FFFFFF !important;
    }
    a.substack-cta:focus-visible {
        outline: 2px solid #FF6719;
        outline-offset: 3px;
    }
    .substack-cta__label {
        font-size: 0.86rem;
        font-weight: 700;
        letter-spacing: 0.01em;
        line-height: 1;
        color: #FFFFFF;
    }
    .substack-cta__arrow {
        display: block;
        width: 0.9rem;
        height: 0.9rem;
        flex-shrink: 0;
        transition: transform 0.2s ease;
    }
    a.substack-cta:hover .substack-cta__arrow { transform: translate(2px, -2px); }

    /* ── About link ──
       A quiet second line under the Substack button. It is deliberately not a
       tab: the four tabs are the work, this is the note about the work. */
    /* The row is a flex column, and Streamlit shrink-wraps a page link, so the
       link is centred by the column rather than by the anchor's own alignment. */
    .st-key-ehabout {
        margin: -1.1rem 0 0.1rem 0 !important;
        align-items: center !important;
    }
    .st-key-ehabout [data-testid="stPageLink"] a {
        background: transparent !important;
        justify-content: center !important;
        padding: 0 !important;
        margin: 0 !important;
        border: none !important;
    }
    .st-key-ehabout [data-testid="stPageLink"] a p,
    .st-key-ehabout [data-testid="stPageLink"] a span,
    .st-key-ehabout [data-testid="stPageLink"] a div {
        font-family: 'Inter', sans-serif !important;
        font-size: 0.68rem !important;
        font-weight: 600 !important;
        letter-spacing: 0.1em !important;
        text-transform: uppercase !important;
        color: #4B5563 !important;
    }
    .st-key-ehabout [data-testid="stPageLink"] a:hover p,
    .st-key-ehabout [data-testid="stPageLink"] a:hover span,
    .st-key-ehabout [data-testid="stPageLink"] a:hover div {
        color: #003366 !important;
        text-decoration: underline !important;
        text-underline-offset: 3px !important;
    }

    /* ── About page ──
       Everything a reader reads here is set in Inter, the face the rest of the
       site uses for prose: the serif was lighter and smaller on the stem than
       the body text elsewhere and read as thin. Sizes are a step above the
       site's 0.9rem body because this page is read straight through rather
       than glanced at beside a chart. No cards, no rules beyond the
       hairlines. */
    .about-prose p {
        font-family: 'Inter', -apple-system, sans-serif !important;
        font-size: 1rem !important;
        font-weight: 400 !important;
        line-height: 1.72 !important;
        color: #24282F !important;
        max-width: 44rem;
        margin: 0 0 1.05rem 0 !important;
    }
    .about-build { list-style: none; padding: 0; margin: 0.2rem 0 0 0; max-width: 44rem; }
    .about-build li {
        font-family: 'Inter', -apple-system, sans-serif !important;
        font-size: 0.95rem !important;
        font-weight: 400 !important;
        line-height: 1.68 !important;
        color: #24282F !important;
        padding: 0.55rem 0 0.55rem 1.05rem;
        border-bottom: 1px solid rgba(10, 31, 61, 0.09);
        position: relative;
    }
    .about-build li::before {
        content: ""; position: absolute; left: 0; top: 1.05rem;
        width: 5px; height: 5px; background: #003366; border-radius: 50%;
    }
    /* A line of explanation under a section header, where the header alone
       does not say what the list below it is for. */
    .about-lede {
        font-family: 'Inter', -apple-system, sans-serif !important;
        font-size: 0.92rem !important;
        line-height: 1.6 !important;
        color: #4A5262 !important;
        max-width: 46rem;
        margin: -0.2rem 0 1rem 0 !important;
    }
    .about-lede .about-tag { margin-left: 0.15rem; margin-right: 0.15rem; }

    .research-methods {
        display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 1.5rem 2rem; margin: 1.4rem 0;
    }
    .research-method {
        border-top: 3px solid #0A1F3D;
        padding: 1.1rem 1.3rem 0.6rem;
        background: rgba(10, 31, 61, 0.025);
    }
    .research-method h3 {
        font-family: 'Lora', Georgia, serif !important;
        font-size: 1.35rem !important; color: #0A1F3D !important;
        margin: 0 0 0.35rem !important; padding: 0 !important;
    }
    .research-method p {
        font-family: 'Inter', -apple-system, sans-serif !important;
        font-size: 1rem !important; line-height: 1.7 !important;
        color: #24282F !important; margin: 0 0 1rem !important;
    }
    .research-method p strong { display: block; color: #0A1F3D; }
    .research-method p.research-method-cadence {
        font-size: 0.85rem !important; color: #596579 !important;
        margin-bottom: 1.2rem !important;
    }
    @media (max-width: 760px) {
        .research-methods { grid-template-columns: minmax(0, 1fr); }
    }
    /* Four groups across on a wide screen, so none is left alone on a row of
       its own; it reflows to three, two and one as the column narrows. */
    .about-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
        gap: 1.6rem 2rem;
        margin-top: 0.3rem;
    }
    .about-group-title {
        font-family: 'Inter', sans-serif !important;
        font-size: 0.68rem !important;
        font-weight: 800 !important;
        letter-spacing: 0.09em !important;
        text-transform: uppercase !important;
        color: #4B5563 !important;
        border-bottom: 1px solid rgba(10, 31, 61, 0.18);
        padding-bottom: 0.3rem;
        margin: 0 0 0.25rem 0 !important;
    }
    ul.about-list { list-style: none; padding: 0; margin: 0; }
    .about-item { padding: 0.52rem 0; border-bottom: 1px dotted rgba(10, 31, 61, 0.16); }
    a.about-name {
        font-family: 'Inter', sans-serif !important;
        font-size: 0.9rem !important;
        font-weight: 700 !important;
        color: #003366 !important;
        text-decoration: none !important;
    }
    a.about-name:hover { text-decoration: underline !important; text-underline-offset: 2px; }
    .about-note {
        display: block;
        font-family: 'Inter', -apple-system, sans-serif !important;
        font-size: 0.88rem !important;
        line-height: 1.55 !important;
        color: #4A5262 !important;
        margin-top: 0.15rem;
    }
    .about-tag {
        font-family: 'Inter', sans-serif !important;
        font-size: 0.56rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #0B8F82;
        border: 1px solid rgba(11, 143, 130, 0.35);
        border-radius: 3px;
        padding: 0.06rem 0.3rem;
        margin-left: 0.45rem;
        white-space: nowrap;
        vertical-align: 0.1rem;
    }
    .about-tag-lock { color: #9B1C31; border-color: rgba(155, 28, 49, 0.32); }
    /* The schedule table drops under the bullets before the text gets narrow
       enough to break the bullets themselves. */
    @media (max-width: 900px) {
    }
    @media (max-width: 640px) {
        .about-prose p { font-size: 0.96rem !important; }
        .about-grid { gap: 1.1rem; }
    }

    /* ── Section headers — Inter 800, all-caps, navy ── */
    .section-header {
        font-family: 'Inter', sans-serif;
        font-size: 0.75rem;
        font-weight: 800;
        letter-spacing: 0.06em; /* Tighter letter spacing for better readability */
        text-transform: uppercase;
        color: #003366;
        margin-top: 3.5rem;
        margin-bottom: 0.6rem;
    }



    /* ── Section navigation ──
       Each section is a page of its own (see the foot of this file), so these
       are links with their own URLs, not tabs. They keep the tab bar's look:
       uppercase Inter, a navy underline under the page being read and a
       hairline across the row. The row scrolls sideways on a phone rather
       than wrapping, as the tabs did. */
    .st-key-ehnav {
        gap: 0 !important;
        flex-wrap: nowrap !important;
        overflow-x: auto;
        scrollbar-width: none;
        border-bottom: 1px solid rgba(10, 31, 61, 0.18);
        margin: 0.2rem 0 0 0;
    }
    .st-key-ehnav::-webkit-scrollbar { display: none; }
    /* Streamlit pulls elements together with a negative margin; inside this row
       it would clip the underline, because a sideways-scrolling row also clips
       what overflows it vertically. */
    .st-key-ehnav [data-testid="stLayoutWrapper"],
    .st-key-ehnav [data-testid="stVerticalBlock"],
    .st-key-ehnav [data-testid="stElementContainer"] {
        width: auto !important; flex: 0 0 auto !important; gap: 0 !important; margin: 0 !important;
    }
    .st-key-ehnav [data-testid="stPageLink"] { width: auto !important; }
    .st-key-ehnav [data-testid="stPageLink"] a {
        background: transparent !important;
        border-radius: 0;
        gap: 0;
        padding: 0.1rem 0 0.5rem 0;
        margin: 0 1rem 0 0;
        border-bottom: 3px solid transparent !important;
        transition: color 0.15s ease, border-color 0.15s ease;
    }
    .st-key-ehnav [data-testid="stPageLink"] a p,
    .st-key-ehnav [data-testid="stPageLink"] a span,
    .st-key-ehnav [data-testid="stPageLink"] a div {
        font-family: 'Inter', sans-serif !important;
        font-weight: 700 !important;
        font-size: 0.80rem !important;
        letter-spacing: 0.06em !important;
        text-transform: uppercase !important;
        color: #0A0A0A;
        white-space: nowrap;
    }
    .st-key-ehnav [data-testid="stPageLink"] a:hover p,
    .st-key-ehnav [data-testid="stPageLink"] a:hover span,
    .st-key-ehnav [data-testid="stPageLink"] a:hover div { color: #003366; }
    .st-key-ehnav [data-testid="stPageLink"] a:hover { border-bottom-color: rgba(0, 51, 102, 0.35) !important; }
    .st-key-ehnav [class*="-current"] [data-testid="stPageLink"] a { border-bottom-color: #003366 !important; }
    .st-key-ehnav [class*="-current"] [data-testid="stPageLink"] a p,
    .st-key-ehnav [class*="-current"] [data-testid="stPageLink"] a span,
    .st-key-ehnav [class*="-current"] [data-testid="stPageLink"] a div { color: #003366; }
    /* Analysis is not a fifth page of charts but the page that reads across
       the four, so a hairline sets it apart. The rule is drawn inside the
       link's own box, level with the capitals: the row scrolls sideways on a
       phone and would clip anything drawn outside it. */
    .st-key-ehnav [class*="st-key-ehnav-research"] {
        position: relative;
        padding-left: 1.05rem !important;
    }
    .st-key-ehnav [class*="st-key-ehnav-research"]::before {
        content: "";
        position: absolute;
        left: 0;
        top: 0.5rem;
        height: 0.8rem;
        width: 1px;
        background: rgba(10, 31, 61, 0.32);
    }

    /* ── Chart search ──
       One field under the page links, the width of a column of results. The
       field itself is drawn inside a component frame (see _search_box_html):
       suggestions have to appear as the reader types, and Streamlit's own text
       input only reports back on Enter. All that is styled here is the space
       the frame sits in; the box and its list carry their own styles. */
    .st-key-ehsearch { max-width: 560px; margin: 0.9rem auto 0.55rem auto; }
    .st-key-ehsearch iframe { background: transparent; display: block; }
    /* Where a result lands: an empty target above the chart, held clear of the
       top of the window so the chart's title is not tucked under it. */
    .chart-anchor { display: block; height: 0; scroll-margin-top: 4.5rem; }

    /* ── App Background Color (The Seamless Canvas) ── */
    .stApp, [data-testid="stHeader"] {
        background-color: #FFFFF0; /* Keeps the main chart area crisp cream */
    }

    /* ── Editorial Print Sidebar (FT Salmon Pink) ── */
    [data-testid="stSidebar"] {
        background-color: #FFFFF0; /* BANGER: The subtle tinted pink! */
        border-right: 2px solid #111111; /* A complementary darker salmon border */
    }

    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        padding-top: 1.5rem;
    }

    /* Force default Streamlit text to deep charcoal, not harsh black */
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] .stMarkdown {
        color: #222222 !important;
    }

    /* 1. Header Block & Logo */
    .sb-logo-wrap {
        text-align: center;
        padding: 0 1rem 1rem 1rem;
    }
    .sb-logo-wrap img {
        mix-blend-mode: multiply; /* MAGICAL: Dissolves the white background of the image! */
        width: 65%; /* Shrinks it to a tasteful, premium size */
        margin: 0 auto;
    }


    /* ── The High-Finance Masthead Title (Sidebar) ── */
    .sb-pub-name {
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 1.65rem !important; /* Scaled up for dominance */
        font-weight: 900 !important;
        color: #0A1128; /* Deep navy/black to match the main header */
        text-align: center;
        letter-spacing: -0.04em; /* Aggressively tight tracking, just like the main header */
        text-transform: uppercase;
        margin: 0.5rem 0 0 0;
        line-height: 1.1;
    }
    .sb-pub-tagline {
        font-family: 'Inter', sans-serif;
        font-size: 0.60rem;
        font-weight: 700;
        color: #666666;
        text-align: center;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        margin: 0.3rem 0 1rem 0;
    }

    /* Rules */
    .sb-rule-thick {
        border: none;
        border-top: 2px solid #111111;
        margin: 1.2rem 0;
    }

    /* 2. The Byline Block */
    .sb-byline-label {
        font-family: 'Merriweather', Georgia, serif;
        font-size: 0.85rem;
        font-style: italic;
        color: #444444;
        margin: 0 0 0.1rem 0;
        text-align: center;
    }
    .sb-byline-name {
        font-family: 'Inter', sans-serif;
        font-size: 0.75rem;
        font-weight: 800;
        color: #111111;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin: 0 0 0.5rem 0;
        text-align: center;
    }
    .sb-coverage {
        font-family: 'Inter', sans-serif;
        font-size: 0.85rem;
        font-weight: 500;
        color: #666666;
        text-align: center;
        line-height: 1.4;
        margin-bottom: 1.5rem;
    }

    /* 3. Action Buttons (Editorial Style) */
    .sb-btn {
        display: block;
        width: 100%;
        text-align: center;
        font-family: 'Inter', sans-serif;
        font-size: 0.65rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #111111 !important;
        background-color: transparent;
        border: 1px solid #111111;
        padding: 0.6rem 0;
        margin-bottom: 0.5rem;
        text-decoration: none !important;
        transition: all 0.2s ease;
    }
    .sb-btn:hover {
        background-color: #111111;
        color: #FFFFF0 !important;
    }

    /* 4. Data Matrix (Institutional Upgrade) */
    .sb-section-label {
        font-family: 'Inter', sans-serif;
        font-size: 0.65rem;
        font-weight: 800;
        color: #111111;
        letter-spacing: 0.15em;
        text-transform: uppercase;
        margin: 0 0 0.8rem 0;
        border-bottom: 2px solid #111111; /* BANGER: A heavy structural underline */
        padding-bottom: 0.4rem;
    }
    /* Pipeline Buttons (Light mode adjustments) */
    [data-testid="stSidebar"] .stButton > button {
        background-color: #F5F3EC;
        color: #111111;
        border: 1px solid #D1CDC4;
        border-radius: 0px;
        font-family: 'Inter', sans-serif;
        font-size: 0.70rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        border-color: #111111;
    }

    /* ── Chart cards: white cards elevated over the grey background ── */
    .main [data-testid="stImage"] img,
    .main img {
        background: #FFFFFF;
        border-radius: 3px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.06), 0 1px 3px rgba(0, 0, 0, 0.04);
    }

    /* ── Chart reading widths ────────────────────────────────────────────
       use_container_width fits a chart to the page, and on a wide layout the
       page is as wide as the window: a 1,500px desktop drew the RBI charts
       1,339px across and 800 tall, and the Weekly snapshot table 882 × 1,456,
       every label scaled up with them. A chart is read, not projected, so
       each shape gets a width to be read at and is centred in the page.
       The insights toggle sits inside the same container, so it keeps the
       width of the chart it belongs to.

       width: 100% is needed as well as max-width: with auto margins and an
       auto width a Streamlit block is a flex item that shrink-wraps its
       content instead of filling the cap. The image rule is !important
       because Streamlit measures the container and writes the result into
       the image's own style attribute, which a stylesheet cannot outrank. */
    [class*="st-key-ehcap-"] {
        width: 100%;
        margin-left: auto !important;
        margin-right: auto !important;
    }
    [class*="st-key-ehcap-wide-"]   { max-width: 940px; }   /* 2:1 time series */
    [class*="st-key-ehcap-square-"] { max-width: 540px; }   /* radar, 1:1      */
    [class*="st-key-ehcap-table-"]  { max-width: 660px; }   /* tall tables     */
    /* The chart beside a column of text at the top of India (the snapshot
       table) and RBI Sentinel (the stance meter): held a little under its
       half of the row and kept to the page's left edge, so it no longer
       out-sizes the text beside it. */
    [class*="st-key-ehcap-hero-"] {
        max-width: 600px;
        margin-left: 0 !important;
        margin-right: auto !important;
    }
    [class*="st-key-ehcap-"] [data-testid="stImage"] img {
        width: 100% !important;
        max-width: 100% !important;
        height: auto !important;
    }
    /* India and Weekly snapshot images retain their original white artwork. */
    [class*="st-key-ehcap-"][class*="snapshot-card"] [data-testid="stImage"] {
        background:#fff;border:2px solid #28251f;border-radius:0;
        box-shadow:4px 4px 0 #28251f;padding:0;box-sizing:border-box;
        width:calc(100% - 5px);margin-bottom:5px;
    }
    [class*="st-key-ehcap-"][class*="snapshot-card"] [data-testid="stImage"] img {
        mix-blend-mode:normal;border-radius:0;
    }
    /* No phone rule is needed: width: 100% is the smaller of the two on any
       screen narrower than the cap, so a chart still fills a phone. */

    /* RBI analytical charts: frame the image itself, leaving captions and
       insights outside. Border-box keeps all four edges inside the column. */
    [class*="st-key-ehcap-"][class*="-rbi-framed-"] [data-testid="stImage"] img {
        border: 1.5px solid #292929;
        box-sizing: border-box;
        border-radius: 0;
        box-shadow: none;
    }

    /* ── Chart insight expanders ─────────────────────────────────────────
       A quiet toggle under each chart, never a card: the chart is the point
       and the note is one click away. No box and no fill — a hairline rule
       and a small navy label, legible but recessive, opening onto body text
       set for reading. (The 1px transparent border stays: Streamlit measures
       it when it animates the panel open.) */
    [data-testid="stMain"] [data-testid="stExpander"] {
        background: transparent;
        border: 1px solid transparent;
        border-top: 1px solid #DCE2E9;
        border-radius: 0;
        box-shadow: none;
        margin-top: 0.35rem;
    }
    [data-testid="stMain"] [data-testid="stExpander"] details,
    [data-testid="stMain"] [data-testid="stExpander"] summary,
    [data-testid="stMain"] [data-testid="stExpander"] summary:hover {
        background: transparent;
        border: none;
        border-radius: 0;
        box-shadow: none;
    }
    [data-testid="stMain"] [data-testid="stExpander"] summary {
        padding: 0.42rem 0 0.42rem 0.1rem;
    }
    [data-testid="stMain"] [data-testid="stExpander"] summary p {
        font-family: 'Inter', sans-serif;
        font-size: 0.73rem !important;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #33415A !important;
        margin: 0;
    }
    [data-testid="stMain"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"] {
        font-size: 1.1rem !important;
        width: 1.1rem; height: 1.1rem;
        color: #5E6B7E;
        margin-right: 0.3rem !important;
    }
    [data-testid="stMain"] [data-testid="stExpander"] summary:hover p,
    [data-testid="stMain"] [data-testid="stExpander"] summary:hover [data-testid="stIconMaterial"] {
        color: #0A1F3D !important;
    }
    [data-testid="stMain"] [data-testid="stExpanderDetails"] {
        padding: 0.2rem 0.5rem 0.4rem 1rem;
        margin: 0 0 0.5rem 0.25rem;
        border-left: 3px solid #C3CEDB;
    }
    [data-testid="stMain"] [data-testid="stExpanderDetails"] p {
        font-family: 'Inter', sans-serif;
        font-size: 0.9rem;
        line-height: 1.68;
        color: #26303F;
        margin-bottom: 0.65rem;
    }
    [data-testid="stMain"] [data-testid="stExpanderDetails"] strong {
        color: #0A1F3D;
        font-weight: 700;
    }

    /* ── Image captions ──
       The hook is stImageCaption: Streamlit's caption testid used to be
       "caption", and when it was renamed this block stopped matching and every
       chart caption fell back to the default 14px near-black serif — as loud
       as the chart's own title.
       Deliberately not upper-cased. The names carry acronyms (GDP, BTC, NIFTY,
       MVRV) and capitals only read as acronyms when the words around them are
       not also capitals. */
    [data-testid="stImageCaption"],
    [data-testid="stImageCaption"] p {
        font-family: 'Inter', -apple-system, sans-serif !important;
        font-size: 0.73rem !important;
        font-weight: 600 !important;
        color: #6B7280 !important;
        text-align: center;
        letter-spacing: 0.04em;
        line-height: 1.4;
    }

    /* ═══ Analysis page ═══════════════════════════════════════════════════
       Three blocks, each set like the headlines strip: a Newsreader title over
       a navy rule, then type and hairlines on the page background, no cards.
       The board's bars are the page's only colour: blue for a rise, orange for
       a fall, because here up is not good and down is not bad (the pair clears
       the colour-blind and contrast checks against the ivory page). Figures
       stay in ink; the side of the bar and the sign carry the direction.
       Plain p elements are avoided, as in the headlines strip: Streamlit's
       markdown styles them with higher specificity than a class. */
    .stApp {
        --an-ink: #0A1F3D;
        --an-text: #2B3340;
        --an-muted: #6A7280;
        --an-faint: #A2AAB5;
        --an-rule: #D7DDE4;
        --an-link: #1F4E79;
        --an-up: #23609E;
        --an-down: #C95F18;
    }
    .an-block { font-family: 'Inter', -apple-system, sans-serif; scroll-margin-top: 4.5rem; }
    .an-head {
        position: relative;
        display: flex; align-items: flex-end; justify-content: space-between;
        gap: 0.6rem 2rem; flex-wrap: wrap;
        padding-bottom: 0.85rem; border-bottom: 1px solid var(--an-ink);
    }
    .an-head-l { display: flex; align-items: baseline; flex-wrap: wrap; gap: 0.2rem 0; min-width: 0; }
    .an-title {
        font-family: 'Newsreader', Georgia, 'Times New Roman', serif; font-optical-sizing: auto;
        font-size: 1.46rem; font-weight: 600; line-height: 1.1; letter-spacing: -0.01em;
        color: var(--an-ink);
    }
    .an-meta {
        font-size: 0.8rem; font-weight: 500; color: var(--an-muted); white-space: nowrap;
        font-variant-numeric: tabular-nums lining-nums;
        margin-left: 1rem; padding-left: 1rem; border-left: 1px solid var(--an-rule);
    }
    a.an-headlink {
        display: inline-flex; align-items: center; gap: 0.1rem; padding: 0.2rem 0;
        font-size: 0.78rem; font-weight: 600; color: var(--an-text) !important;
        text-decoration: none !important; transition: color 0.15s ease;
    }
    a.an-headlink:hover { color: var(--an-link) !important; }
    .an-dot { flex: none; width: 3px; height: 3px; border-radius: 50%; background: var(--an-faint); }
    .an-empty { font-size: 0.86rem; line-height: 1.6; color: var(--an-muted); margin: 1rem 0 0 0; }
    .an-empty a { color: var(--an-link) !important; font-weight: 600; }
    .an-foot { font-size: 0.72rem; line-height: 1.55; color: var(--an-muted); margin: 0.9rem 0 0 0; }
    .an-block .nh-ext {
        display: inline-block; width: 0.5em; height: 0.5em; margin-left: 0.3em; vertical-align: 0.28em;
        color: var(--an-faint); transition: transform 0.18s ease, color 0.18s ease;
    }

    /* The method, in a popover like the headlines strip's */
    .an-how { position: static; }
    .an-how > summary {
        list-style: none; cursor: pointer; user-select: none;
        display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.2rem 0;
        font-size: 0.76rem; font-weight: 600; color: var(--an-text);
        transition: color 0.15s ease;
    }
    .an-how > summary::-webkit-details-marker { display: none; }
    .an-how > summary::marker { content: ""; }
    .an-how > summary svg { width: 15px; height: 15px; color: var(--an-muted); transition: color 0.15s ease; }
    .an-how > summary:hover, .an-how[open] > summary,
    .an-how > summary:hover svg, .an-how[open] > summary svg { color: var(--an-link); }
    .an-how > summary:focus-visible { outline: 2px solid var(--an-link); outline-offset: 3px; border-radius: 3px; }
    .an-how-panel {
        position: absolute; right: 0; top: calc(100% + 0.65rem); z-index: 30;
        width: min(29rem, 100%); box-sizing: border-box;
        background: #FFFFFF; border: 1px solid #E2E7ED; border-radius: 10px;
        box-shadow: 0 22px 48px -22px rgba(10,31,61,0.30), 0 2px 6px -2px rgba(10,31,61,0.06);
        padding: 0.95rem 1.1rem 1rem 1.1rem;
        font-size: 0.8rem; line-height: 1.55; color: var(--an-text);
    }
    .an-how-panel span { display: block; }
    .an-how-panel span + span { margin-top: 0.55rem; }
    .an-how-panel b { font-weight: 600; color: var(--an-ink); }
    .an-how-panel .an-how-foot { color: var(--an-muted); font-size: 0.74rem; }

    /* A disclosure under a block: all series, ranked */
    .an-more { margin-top: 0.85rem; }
    .an-more > summary {
        list-style: none; cursor: pointer; user-select: none;
        display: inline-flex; align-items: center; gap: 0.4rem;
        font-size: 0.78rem; font-weight: 600; color: var(--an-link);
    }
    .an-more > summary svg { width: 10px; height: 10px; transition: transform 0.15s ease; }
    .an-more[open] > summary svg { transform: rotate(90deg); }
    .an-more > summary:hover { text-decoration: underline; }
    .an-more > summary::-webkit-details-marker { display: none; }
    .an-more > summary::marker { content: ""; }
    .an-more > summary:focus-visible { outline: 2px solid var(--an-link); outline-offset: 3px; border-radius: 3px; }

    /* ── Signal or noise: the board ── */
    .sig { margin: 1.6rem 0 0 0; }
    .sig-lede {
        font-size: 0.92rem; line-height: 1.65; color: #24282F;
        margin: 1rem 0 0.2rem 0; max-width: 62rem;
    }
    .sig-lede b { font-weight: 700; color: var(--an-ink); }
    /* Rank · series · this week · bar · multiple · largest since */
    .sig-cols, .sig-row {
        display: grid;
        grid-template-columns: 1.6rem minmax(0, 1.4fr) 8rem minmax(11rem, 1.3fr) 4.4rem minmax(0, 1.05fr);
        column-gap: 1.2rem; align-items: center;
    }
    .sig-cols {
        padding: 1rem 0 0.5rem 0; border-bottom: 1px solid var(--an-rule);
        font-size: 0.62rem; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase;
        color: var(--an-muted); white-space: nowrap;
    }
    .sig-x-h { text-align: right; }
    .sig-scale { position: relative; height: 0.9rem; }
    .sig-scale i {
        position: absolute; top: 0; transform: translateX(-50%);
        font-style: normal; letter-spacing: 0.02em; font-variant-numeric: tabular-nums;
    }
    .sig-scale .sig-dir { transform: none; color: var(--an-faint); }
    .sig-list { list-style: none; margin: 0 !important; padding: 0 !important; }
    .sig-row {
        margin: 0 !important; padding: 0.62rem 0.35rem 0.62rem 0;
        border-bottom: 1px solid var(--an-rule);
        transition: background-color 0.15s ease;
    }
    .sig-row:hover { background: rgba(10, 31, 61, 0.03); }
    .sig-rank { font-size: 0.8rem; font-weight: 600; color: var(--an-muted); font-variant-numeric: tabular-nums; padding-left: 0.2rem; }
    .sig-name { min-width: 0; }
    .sig-name b { display: block; font-size: 0.92rem; font-weight: 700; line-height: 1.25; color: var(--an-ink); }
    .sig-name small, .sig-move small {
        display: block; margin-top: 0.14rem;
        font-size: 0.7rem; line-height: 1.3; color: var(--an-muted); font-variant-numeric: tabular-nums;
    }
    .sig-move b { display: block; font-size: 0.98rem; font-weight: 700; color: var(--an-ink); font-variant-numeric: tabular-nums; }
    /* The bar grows from a centre baseline: left for a fall, right for a rise.
       Faint ticks mark one and two typical weeks either side. */
    .sig-bar { position: relative; display: block; height: 22px; }
    .sig-bar::before {
        content: ""; position: absolute; left: 50%; top: 1px; bottom: 1px; width: 1px;
        background: var(--an-ink); opacity: 0.6;
    }
    .sig-tick { position: absolute; top: 6px; bottom: 6px; width: 1px; background: var(--an-rule); }
    .sig-fill {
        position: absolute; top: 7px; height: 8px; left: 50%;
        border-radius: 0 4px 4px 0; background: var(--an-up);
    }
    .sig-row.is-down .sig-fill { left: auto; right: 50%; border-radius: 4px 0 0 4px; background: var(--an-down); }
    .sig-x { font-size: 0.92rem; font-weight: 700; color: var(--an-ink); text-align: right; font-variant-numeric: tabular-nums; }
    .sig-since { font-size: 0.78rem; line-height: 1.35; color: var(--an-text); }
    .sig-table-wrap { overflow-x: auto; margin-top: 0.7rem; }
    .sig-table {
        width: 100%; min-width: 720px; border-collapse: collapse;
        font-size: 0.8rem; color: var(--an-text); font-variant-numeric: tabular-nums lining-nums;
    }
    .sig-table th {
        text-align: left; white-space: nowrap; padding: 0.45rem 0.6rem;
        font-size: 0.62rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
        color: var(--an-muted); border-bottom: 1px solid var(--an-ink);
    }
    .sig-table td { padding: 0.36rem 0.6rem; border-bottom: 1px solid #ECEFF3; white-space: nowrap; }
    .sig-table td:nth-child(2) { color: var(--an-ink); font-weight: 600; }
    .sig-table .num { text-align: right; }

    /* ── From the newsletter: the essay shelf ── */
    .es { margin: 3.8rem 0 0 0; }
    .es-grid {
        display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 1.8rem; margin-top: 1.4rem;
    }
    a.es-card {
        position: relative; display: flex; flex-direction: column; min-width: 0;
        color: inherit !important; text-decoration: none !important;
    }
    a.es-card:focus-visible { outline: 2px solid var(--an-link); outline-offset: 4px; border-radius: 3px; }
    .es-cover {
        display: block; aspect-ratio: 16 / 9; overflow: hidden; border-radius: 3px;
        background: #E6E9EE;
    }
    .es-cover img {
        display: block; width: 100%; height: 100%; object-fit: cover;
        box-shadow: none !important; border-radius: 0 !important;
        transition: transform 0.35s ease;
    }
    a.es-card:hover .es-cover img { transform: scale(1.03); }
    .es-meta {
        display: flex; align-items: center; flex-wrap: wrap; gap: 0.3rem 0.5rem; margin-top: 0.75rem;
        font-size: 0.71rem; line-height: 1.3; color: var(--an-muted); font-variant-numeric: tabular-nums;
    }
    .es-new {
        padding: 0.1rem 0.38rem; border-radius: 3px; background: var(--an-ink);
        font-size: 0.58rem; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: #FFFFFF;
    }
    .es-title {
        display: block; margin-top: 0.4rem;
        font-family: 'Newsreader', Georgia, 'Times New Roman', serif; font-optical-sizing: auto;
        font-size: 1.16rem; font-weight: 600; line-height: 1.24; letter-spacing: -0.008em;
        color: var(--an-ink); text-wrap: balance; transition: color 0.15s ease;
    }
    .es-sub {
        display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
        margin-top: 0.35rem; font-size: 0.8rem; line-height: 1.5; color: var(--an-text);
    }
    a.es-card:hover .es-title { color: #0F3563; text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 0.17em; }

    @media (prefers-reduced-motion: reduce) {
        .an-more > summary svg, .es-cover img, .sig-row, .an-block .nh-ext { transition: none; }
        a.es-card:hover .es-cover img { transform: none; }
    }
    @media (max-width: 1180px) {
        .es-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .sig-cols, .sig-row { grid-template-columns: 1.6rem minmax(0, 1.4fr) 7.4rem minmax(8rem, 1fr) 4rem minmax(0, 1fr); column-gap: 0.9rem; }
        .sig-scale .sig-dir { display: none; }
    }
    @media (max-width: 680px) {
        .an-title { font-size: 1.3rem; }
        .an-meta { margin-left: 0; padding-left: 0; border-left: none; flex-basis: 100%; margin-top: 0.3rem; }
        .an-how { width: 100%; }
        .an-how-panel { width: 100%; }
        /* A row becomes three lines: name and multiple, the move and its
           history, then the bar across the full width. */
        .sig-cols { display: none; }
        .sig-row {
            grid-template-columns: 1.3rem minmax(0, 1fr) auto;
            grid-template-areas: "rank name x" "rank move since" ". bar bar";
            row-gap: 0.35rem; column-gap: 0.6rem; padding: 0.75rem 0;
        }
        .sig-rank { grid-area: rank; align-self: start; padding: 0.1rem 0 0 0; }
        .sig-name { grid-area: name; }
        .sig-x { grid-area: x; align-self: start; }
        .sig-move { grid-area: move; }
        .sig-since { grid-area: since; text-align: right; align-self: end; font-size: 0.74rem; }
        .sig-bar { grid-area: bar; }
        .es-grid { grid-template-columns: minmax(0, 1fr); gap: 1.2rem; }
        a.es-card { display: grid; grid-template-columns: 7.2rem minmax(0, 1fr); column-gap: 0.9rem; align-items: start; }
        .es-cover { grid-row: 1 / span 3; aspect-ratio: 4 / 3; }
        .es-meta { margin-top: 0; }
        .es-title { font-size: 1.04rem; margin-top: 0.3rem; }
        .es-sub { -webkit-line-clamp: 2; }
    }
    /* ═══ end Analysis page ═════════════════════════════════════════════ */

    /* ═══ Site footer ══════════════════════════════════════════════════════
       A black strip at the end of every page, so a page reads as finished
       rather than as charts that stop. It runs edge to edge: Streamlit pads
       the main column 5rem each side once the window is at least 864px wide
       (46rem of content plus twice the 4rem difference) and 1rem below that,
       and the strip cancels the same amount. Streamlit also leaves 10rem of
       empty page under the last element, which is what made pages feel cut
       off; the strip now sits at the very end instead. */
    .stApp { --eh-gutter: 1rem; }
    @media (min-width: 864px) { .stApp { --eh-gutter: 5rem; } }
    [data-testid="stMainBlockContainer"] { padding-bottom: 0 !important; }
    /* A collapsed sidebar slides off the screen but its 2px border stayed in
       the row, so every page sat 2px right of centre and the strip stopped
       short of the left edge. The border is only needed while it is open. */
    [data-testid="stSidebar"][aria-expanded="false"] { border-right-width: 0 !important; }
    /* "Back to top" lands on #ehtop, above the masthead; the margin keeps the
       nameplate clear of Streamlit's fixed top bar, so the page shows from its
       very top. */
    #ehtop { scroll-margin-top: 8rem; }
    .st-key-ehfoot {
        margin: 5.5rem calc(-1 * var(--eh-gutter)) 0 calc(-1 * var(--eh-gutter)) !important;
        width: auto !important; max-width: none !important;
    }
    .ehf {
        background: #0B0D12; color: #BCC3CD;
        font-family: 'Inter', -apple-system, sans-serif;
        padding: 3.4rem var(--eh-gutter) 1.7rem var(--eh-gutter);
    }
    .ehf-top {
        display: grid; grid-template-columns: minmax(0, 1.55fr) repeat(3, minmax(0, 1fr));
        gap: 2.4rem 3rem;
    }
    /* The rule beneath is part of the mark, as in the chart credit
       (charts/style.py, WATERMARK_RULE = "under"): the full width of the
       words, a little below them. The caps' last letter-space is taken back
       so the rule ends at the B. */
    a.ehf-mark {
        position: relative; display: inline-flex; align-items: baseline; gap: 0.5rem;
        padding-bottom: 0.4rem; line-height: 1;
        color: #FFFFFF !important; text-decoration: none !important;
    }
    a.ehf-mark::after {
        content: ""; position: absolute; left: 0; right: 0; bottom: 0;
        height: 1.5px; background: currentColor;
    }
    .ehf-the { font-family: 'Dancing Script', 'Snell Roundhand', cursive; font-weight: 700; font-size: 1.85rem; line-height: 1; }
    .ehf-name {
        font-family: 'Playfair Display', Georgia, serif; font-weight: 700;
        font-size: 1.16rem; line-height: 1; letter-spacing: 0.22em; text-transform: uppercase;
        margin-right: -0.22em;
    }
    .ehf-tag { font-size: 0.86rem; line-height: 1.6; color: #A3ABB7; margin-top: 0.95rem; max-width: 23rem; }
    a.ehf-cta {
        display: inline-flex; align-items: center; gap: 0.1rem; margin-top: 1.3rem;
        padding: 0.5rem 0.9rem; border: 1px solid rgba(255, 255, 255, 0.34); border-radius: 6px;
        font-size: 0.8rem; font-weight: 700; color: #FFFFFF !important; text-decoration: none !important;
        transition: background-color 0.15s ease, border-color 0.15s ease;
    }
    a.ehf-cta:hover { background: rgba(255, 255, 255, 0.08); border-color: #FFFFFF; }
    a.ehf-cta:focus-visible { outline: 2px solid #FFFFFF; outline-offset: 3px; }
    .ehf-cta .nh-ext { display: inline-block; width: 0.55em; height: 0.55em; margin-left: 0.35em; color: #FFFFFF; }
    .ehf-h {
        font-size: 0.66rem; font-weight: 700; letter-spacing: 0.15em; text-transform: uppercase;
        color: #FFFFFF; margin-bottom: 1rem;
    }
    .ehf-list { list-style: none; margin: 0 !important; padding: 0 !important; display: grid; gap: 0.6rem; }
    .ehf-list li { margin: 0 !important; padding: 0 !important; font-size: 0.87rem; line-height: 1.35; }
    .ehf-list li::marker { content: ""; }
    .ehf a:not(.ehf-mark):not(.ehf-cta) { color: #C9CFD8 !important; text-decoration: none !important; transition: color 0.15s ease; }
    .ehf a:not(.ehf-mark):not(.ehf-cta):hover { color: #FFFFFF !important; text-decoration: underline !important; text-underline-offset: 3px; }
    .ehf a:focus-visible { outline: 2px solid #FFFFFF; outline-offset: 2px; border-radius: 2px; }
    .ehf-bottom {
        display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap;
        gap: 0.7rem 2.5rem; margin-top: 2.8rem; padding-top: 1.25rem;
        border-top: 1px solid rgba(255, 255, 255, 0.13);
        font-size: 0.75rem; line-height: 1.6; color: #8C94A1;
    }
    .ehf-legal { max-width: 58rem; }
    .ehf-up { white-space: nowrap; font-weight: 600; }
    @media (max-width: 1000px) {
        .ehf-top { grid-template-columns: repeat(3, minmax(0, 1fr)); }
        .ehf-brand { grid-column: 1 / -1; }
    }
    @media (max-width: 560px) {
        .ehf { padding-top: 2.6rem; }
        .ehf-top { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2rem 1.5rem; }
    }
    /* ═══ end site footer ════════════════════════════════════════════════ */
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    # ── 1. Logo & Masthead ─────────────────────────────────────────────────────
    # (Once you make your logo transparent, save it as a PNG and update the filename here if needed!)
    logo_path = PROJECT_ROOT / "assets" / "brand" / "econhub_logo.jpg"
    if logo_path.exists():
        st.markdown('<div class="sb-logo-wrap">', unsafe_allow_html=True)
        st.image(str(logo_path), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # REMOVED: The Global Macro tagline is gone.
    st.markdown(
        '<p class="sb-pub-name">The Economics Hub</p>'
        '<hr class="sb-rule-thick">',
        unsafe_allow_html=True,
    )

    # ── 2. The Byline ──────────────────────────────────────────────────────────
    st.markdown(
        '<p class="sb-byline-label">Research by</p>'
        '<p class="sb-byline-name">Shreyas Urgunde</p>'
        '<p class="sb-coverage">Automated weekly analysis of global markets, the world and Indian '
        'economy. Also contains sentiment analysis of RBI policy.</p>',
        unsafe_allow_html=True,
    )

    # ── 3. Premium Action Buttons ──────────────────────────────────────────────
    st.markdown(
        '<a class="sb-btn" href="https://economicshub.substack.com/" target="_blank">Subscribe on Substack ↗</a>'
        '<a class="sb-btn" href="https://shreyasxi.github.io/economics-hub/" target="_blank">System Architecture ↗</a>'
        '<a class="sb-btn" href="https://shreyasxi.github.io/" target="_blank">Academic Website ↗</a>',
        unsafe_allow_html=True,
    )

    # ── 4. Data Architecture ───────────────────────────────────────────────────
    # Moved to the About page (config/resources.py::METHODS), where the
    # column is wide enough to read it. The sidebar keeps the byline and the
    # links only.

    # The licence and "not investment advice" line moved to the site footer
    # (config/resources.py::FOOTER_LICENCE, FOOTER_LEGAL), with the rules that
    # set it apart here.

    # ── Pipeline control ────────────────────────────────────────────────────────
    if is_pipeline_admin():
        st.markdown('<hr class="sb-rule-thick">', unsafe_allow_html=True)
        st.markdown('<p class="sb-section-label" style="color:#CC0000;">Pipeline Control</p>', unsafe_allow_html=True)

        with st.expander("Run Generators", expanded=False):
            _GENERATORS = {
                "Weekly Markets":  ("generate_weekly.py",       True),
                "World":           ("generate_macro.py",        True),
                "India":           ("generate_india.py",        False),
                "RBI Sentinel":    ("generate_rbi_sentinel.py", False),
            }
            for label, (script, has_mode) in _GENERATORS.items():
                if st.button(f"▶ {label}", key=f"btn_{script}", use_container_width=True):
                    cmd = [sys.executable, script]
                    if has_mode:
                        cmd += ["--mode", "dashboard"]
                    with st.spinner(f"Running {label} generator…"):
                        result = subprocess.run(
                            cmd,
                            capture_output=True,
                            text=True,
                            cwd=str(PROJECT_ROOT),
                        )
                    if result.returncode == 0:
                        st.success(f"{label} charts generated.")
                        st.rerun()
                    else:
                        st.error(
                            f"Generator failed (exit {result.returncode}):\n\n"
                            + result.stderr[-600:]
                        )


# ── Helpers ────────────────────────────────────────────────────────────────

def _chart_anchor(chart_path: Path) -> None:
    """An empty target above a chart, so a search result can link straight to it."""
    st.markdown(f'<div class="chart-anchor" id="{_chart_anchor_id(chart_path.name)}"></div>',
                unsafe_allow_html=True)


def _chart_title(filename: str) -> str:
    """
    A chart's name, from a charts.loader that is current with the file on disk.

    Streamlit Cloud re-runs app.py after a push but does not re-import the
    modules app.py imported, so a renamed chart kept its old caption until
    somebody rebooted the app — the same trap get_insight() works around for
    config.insights. Going through the module object rather than the name
    imported above is what makes the reload take effect.
    """
    return _fresh_config(_loader).clean_title(filename)


def _chart_source_reference(chart_path: Path) -> str | None:
    """A clickable link to the latest official release behind four RBI charts."""
    key = chart_key(chart_path.name)
    if key not in {
        "india_money_market_corridor", "india_treps_repo_spread",
        "india_system_liquidity", "india_liquidity_operations",
    }:
        return None
    snapshot = _eh_monetary_market_snapshot()
    if key in {"india_money_market_corridor", "india_treps_repo_spread"}:
        reading = snapshot.get("wacr" if key == "india_money_market_corridor" else "treps")
        if reading:
            observed = datetime.strptime(reading["date"], "%Y-%m-%d").strftime("%d %b %Y")
            label = f"RBI Money Market Operations · latest observation {observed}"
            source_url = reading.get("source_url")
        else:
            return None
    elif key == "india_system_liquidity":
        reading = snapshot.get("system_liquidity")
        if reading:
            observed = datetime.strptime(reading["date"], "%Y-%m-%d").strftime("%d %b %Y")
            label = f"RBI Money Market Operations · latest observation {observed}"
            source_url = reading.get("source_url")
        else:
            return None
    elif key == "india_liquidity_operations":
        reading = snapshot.get("liquidity_operations")
        if reading:
            observed = datetime.strptime(reading["date"], "%Y-%m-%d").strftime("%d %b %Y")
            released = datetime.strptime(reading["release_date"], "%Y-%m-%d").strftime("%d %b %Y")
            label = f"RBI WSS Table 8 · observations through {observed}, release {released}"
            source_url = reading.get("source_url")
        else:
            return None
    else:
        return None
    if not source_url:
        return None
    return (
        '<div class="eh-chart-source">Source: '
        f'<a href="{html.escape(source_url, quote=True)}" target="_blank" '
        f'rel="noopener noreferrer">{html.escape(label)}</a></div>'
    )


def _chart_slug(filename: str) -> str:
    """'14_india_credit_deposit.png' -> 'india-credit-deposit'."""
    return chart_key(filename).replace("_", "-")


def _chart_anchor_id(filename: str) -> str:
    """The id a search result scrolls to."""
    return f"chart-{_chart_slug(filename)}"


# Widths a chart is read at, set in the CSS above against the container key's
# prefix. A chart rendered through _render_capped fills its own cap instead of
# the whole page, so how big it comes out no longer depends on how wide the
# reader's monitor is.
CAP_WIDE   = "ehcap-wide"      # a landscape time series: the RBI page's charts
CAP_SQUARE = "ehcap-square"    # a chart about as tall as it is wide: the radar
CAP_TABLE  = "ehcap-table"     # a tall table: the Weekly market snapshot
CAP_HERO   = "ehcap-hero"      # the chart beside a column of text: India's snapshot, RBI's stance meter


def _render_capped(chart_path: Path, cap: str, insight_label: str = "Chart insights") -> None:
    """A chart and its insights held to a reading width rather than the page's."""
    with st.container(key=f"{cap}-{_chart_slug(chart_path.name)}"):
        _chart_anchor(chart_path)
        st.image(str(chart_path), use_container_width=True)
        insight = get_insight(chart_path)
        if insight:
            with st.expander(insight_label):
                st.markdown(insight)


def _render_rbi_chart(
    chart_path: Path,
    cap: str,
    insight_label: str = "Chart insights",
    *,
    show_caption: bool = True,
) -> None:
    """RBI-only image frame, external caption and existing chart insights."""
    with st.container(key=f"{cap}-rbi-framed-{_chart_slug(chart_path.name)}"):
        _chart_anchor(chart_path)
        st.image(
            str(chart_path),
            caption=_chart_title(chart_path.name) if show_caption else None,
            use_container_width=True,
        )
        insight = get_insight(chart_path)
        if insight:
            with st.expander(insight_label):
                st.markdown(insight)


def _render_chart(chart_path: Path, image_source=None) -> None:
    _chart_anchor(chart_path)
    st.image(
        str(chart_path if image_source is None else image_source),
        caption=_chart_title(chart_path.name),
        use_container_width=True,
    )
    insight = get_insight(chart_path)
    if insight:
        with st.expander("Chart insights"):
            st.markdown(insight)
            source_reference = _chart_source_reference(chart_path)
            if source_reference:
                st.markdown(source_reference, unsafe_allow_html=True)


def _render_global_inflation(chart_path: Path, snapshot: dict) -> None:
    """Render monthly country panels directly from this edition's CPI data."""
    from charts.world_charts.world_inflation_dashboard import (
        BLUE, SORT_OPTIONS, panel, panel_notes, region_options, select_countries,
    )
    import pandas as pd

    audit_path = chart_path.with_suffix(".json")
    report = json.loads(audit_path.read_text()) if audit_path.exists() else snapshot.get("inflation_breadth")
    if not report or not report.get("countries"):
        # Older published editions may have only the export image.
        _render_chart(chart_path)
        return
    _chart_anchor(chart_path)
    countries, breadth = report["countries"], report["breadth"]
    st.subheader("Global Inflation Breadth")
    st.caption(f"Monthly CPI · % year-on-year · {breadth['total_countries']} countries"
               + (" and the euro area" if any(c["aggregate"] for c in countries) else "")
               + " · Last three years")
    region_column, sort_column = st.columns(2)
    with region_column:
        region = st.selectbox(
            "Region", region_options(countries, report["as_of"]),
            key="global-inflation-region",
            help="Europe includes the euro area. Euro area shows member countries and the aggregate. "
                 "Türkiye appears in both Asia and Europe. Only available country panels are shown.",
        )
    with sort_column:
        sort = st.selectbox(
            "Sort charts", SORT_OPTIONS, key="global-inflation-sort",
            help="Inflation sorting uses each country's latest headline CPI observation; dates may differ.",
        )
    countries = select_countries(countries, region, sort, report["as_of"])
    st.caption(f"Showing {len(countries)} panels · {region}")
    month = pd.Period(breadth["month"], freq="M").strftime("%B %Y")
    st.markdown('<div style="display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 24px">'
                f'<strong>Global · {month}: {breadth["easing"]} easing · {breadth["rising"]} rising · '
                f'{breadth["little_changed"]} little changed</strong>'
                '<span style="color:#1F5596;font-weight:600">━ Headline CPI</span>'
                '<span style="color:#C8620A;font-weight:600">┄ Excluding food &amp; energy</span>'
                '</div>', unsafe_allow_html=True)
    with st.container(key="global-inflation-panels"):
        for start in range(0, len(countries), 5):
            for column, country in zip(st.columns(5, gap="medium"), countries[start:start + 5]):
                with column:
                    headline = country["series"]["headline"]
                    latest = headline[-1]
                    values = {r["month"]: r["value"] for r in headline}
                    previous = str(pd.Period(latest["month"], freq="M") - 3)
                    delta = (f" · Δ3m {latest['value'] - values[previous]:+.1f} pp"
                             if previous in values else " · Δ3m unavailable")
                    st.markdown('<div style="display:flex;align-items:baseline;justify-content:space-between;'
                                'gap:12px;margin-top:22px;font-size:17px;font-weight:650">'
                                f'<span>{html.escape(country["label"])}</span>'
                                f'<span style="color:{BLUE};white-space:nowrap;font-size:22px">'
                                f'{latest["value"]:.1f}%</span></div>', unsafe_allow_html=True)
                    st.caption(pd.Period(latest["month"], freq="M").strftime("%b %Y") + delta)
                    st.altair_chart(panel(country, report["start_month"], report["end_month"]),
                                    use_container_width=True, theme=None)
                    notes = panel_notes(country)
                    if notes:
                        st.caption(notes)
    st.caption("Source: OECD national CPI · COICOP 1999 / 2018 · As of " + report["as_of"]
               + ". National CPI baskets differ. Missing months remain gaps. "
               "Breadth excludes the euro area; little changed means within ±0.05 pp over three months.")
    insight = get_insight(chart_path)
    if insight:
        with st.expander("Chart insights"):
            st.markdown(insight)


def _render_global_yields(chart_path: Path, snapshot: dict) -> None:
    """One series per country with national-first data and dated OECD fallback."""
    from charts.world_charts.global_yields import BLUE, panel, select_countries, history_percentile, ytd_change
    import pandas as pd

    report = snapshot.get("global_yields")
    if not report:
        _render_chart(chart_path)
        return
    _chart_anchor(chart_path)
    st.subheader("Bond Yields")
    st.caption("20 countries · Nominal local-currency yields · Five-year history where available")
    left, right = st.columns(2)
    with left:
        region = st.selectbox("Region", ["All regions"] + list(dict.fromkeys(c["region"] for c in report["countries"])),
                              key="global-yields-region")
    with right:
        sort = st.selectbox("Sort by", ["Highest yield", "Lowest yield", "Highest versus own history", "Largest YTD rise (bp)", "Alphabetical"],
                            key="global-yields-sort")
    countries = select_countries(report, region, sort)
    st.caption(f"Showing {len(countries)} countries · {region} · Refreshed {report['as_of']}")
    if sort == "Highest versus own history":
        st.caption("Ranked by the latest yield’s percentile within available five-year history, using one observation per month. "
                   "Countries with fewer than 12 months appear last.")
    if sort == "Largest YTD rise (bp)":
        st.caption("Yield change in basis points versus the last available observation before 1 January. "
                   "OECD baselines are December monthly averages, not year-end closes. Missing baselines appear last.")
    if report.get("issues"):
        st.caption("Some sources could not refresh; original observation dates are retained. See source details below.")
    for start in range(0, len(countries), 4):
        for column, country in zip(st.columns(4, gap="medium"), countries[start:start + 4]):
            with column:
                latest = country["latest"]
                frequency = country["latest_frequency"]
                ytd_label = ""
                if sort == "Largest YTD rise (bp)":
                    change = ytd_change(country, report["as_of"])
                    change_text = f"{change:+.0f} bp YTD" if change is not None else "YTD baseline unavailable"
                    ytd_label = f'<span style="font-size:0.78rem;font-weight:500;color:#4B5563">{change_text}</span>'
                st.markdown('<div style="display:flex;justify-content:space-between;gap:10px;margin-top:22px;font-weight:650">'
                            f'<span>{html.escape(country["label"])}</span>'
                            '<span style="display:flex;flex-direction:column;align-items:flex-end;text-align:right;gap:2px">'
                            f'<span style="color:{BLUE}">{latest["value"]:.2f}%</span>{ytd_label}</span></div>', unsafe_allow_html=True)
                when = pd.Timestamp(latest["date"]).strftime("%d %b %Y" if frequency.startswith("National") else "%b %Y")
                st.caption(when + (" · Stale" if country["stale"] and country["code"] != "IND" else ""))
                st.altair_chart(panel(country, report["start_date"], report["as_of"]),
                                use_container_width=True, theme=None)
                if sort == "Highest versus own history":
                    percentile = history_percentile(country)
                    st.caption(f"{percentile:.0f}th percentile in available history" if percentile is not None else "Insufficient history to rank")
    st.caption("Latest observation dates differ by country. Panels have individual scales. Saturday refresh · Monday retry.")
    with st.expander("Sources and observation dates"):
        st.dataframe([{"Country": c["label"], "Latest observation": c["latest"]["date"][:7]
                       if c["latest_frequency"] == "OECD monthly average" else c["latest"]["date"],
                       "Latest source": c["national"].get("source", "National source") if c["latest_frequency"].startswith("National") else "OECD",
                       "OECD through": c["monthly"][-1]["date"][:7] if c["monthly"] else "Unavailable",
                       "National definition": c["national"].get("yield_type", "Not enabled"),
                       "National source": c["national"].get("url", ""),
                       "National retrieved": c["national"].get("retrieved_at", ""),
                       "Collection": c["national"].get("collection_mode", "Automated official feed" if c["national"] else "OECD only"),
                       "Refresh issue": c["national_issue"] or ""} for c in report["countries"]],
                     hide_index=True, use_container_width=True)
        st.caption("OECD retrieved: " + str(report.get("monthly_retrieved_at", "Unavailable")))
        for issue in report.get("issues", []):
            st.write(issue)
    insight = get_insight(chart_path)
    if insight:
        with st.expander("Chart insights"):
            st.markdown(insight)


def _render_grid(charts: list[Path], cols: int = 2, center_odd: bool = False) -> None:
    """Charts in a grid; with center_odd, a last chart that would sit alone is centred instead of left in half a row."""
    lone = charts[-1] if center_odd and cols == 2 and len(charts) % 2 == 1 else None
    grid = charts[:-1] if lone else charts
    # One st.columns per row rather than one per section. Streamlit stacks each
    # column independently, so a section built from a single st.columns let a
    # tall chart (or a long insight) push everything below it in that column
    # down, and the charts drifted out of line with their neighbours. A row at a
    # time keeps every pair of tops level; the cost is whitespace under the
    # shorter chart in a row, which is the lesser of the two.
    for row_start in range(0, len(grid), cols):
        columns = st.columns(cols)
        for column, chart_path in zip(columns, grid[row_start:row_start + cols]):
            with column:
                _render_chart(chart_path)
    if lone:
        _, col_mid, _ = st.columns([1, 2, 1])
        with col_mid:
            _render_chart(lone)


def _render_wide(chart_path: Path) -> None:
    """A multi-panel chart drawn wider than a grid cell so its panels stay legible."""
    _, col_mid, _ = st.columns([1, 5, 1])
    with col_mid:
        _render_chart(chart_path)

# Fields the RBI page reads from the cycle brief beyond the original set.
_BRIEF_KEYS = frozenset({
    "previous_cycle", "facts", "previous_facts", "last_rate_move",
    "decision_streak", "signals", "previous_signals",
})


def _load_cycle_brief() -> dict | None:
    """
    The latest cycle brief, guaranteed to come from the current code.

    Streamlit Cloud applies a push by re-running app.py inside the same
    Python process, so modules imported earlier stay in memory at their old
    version. A new app.py then calls an old get_latest_cycle_brief() and the
    fields added since are silently absent. If any expected field is missing,
    reload the modules that build the brief and fetch it again.
    """
    brief = _manager.get_latest_cycle_brief()
    if brief is not None and not _BRIEF_KEYS <= brief.keys():
        importlib.reload(_policy_facts)
        importlib.reload(_manager)
        brief = _manager.get_latest_cycle_brief()
    return brief


def _stance_dir(score: float) -> str:
    return "hawkish" if score > 0.05 else ("dovish" if score < -0.05 else "neutral")


def _decision_strip_html(brief: dict) -> str:
    """
    The RBI page's decision strip: rate and decision, the Sentinel reading
    and its change, the MPC's own projections and their revision, and the
    next meeting — four labelled groups in one row.

    Every figure comes from the database or the Resolution text; anything
    missing renders as a dash rather than being inferred.
    """
    dash = '<span class="dx-missing">&mdash;</span>'
    facts = brief.get("facts") or {}
    prev_facts = brief.get("previous_facts") or {}
    prev_label = (
        datetime.strptime(brief["previous_cycle"], "%Y-%m-%d").strftime("%b %Y")
        if brief.get("previous_cycle") else "previous meeting"
    )

    def cell(label: str, value: str, sub: str = "") -> str:
        return (
            '<div class="dx-cell">'
            f'<span class="dx-label">{label}</span>'
            f'<span class="dx-value">{value}</span>'
            f'<span class="dx-sub">{sub or "&nbsp;"}</span>'
            '</div>'
        )

    def group(label: str, cells: list[str]) -> str:
        return (
            '<div class="dx-group">'
            f'<p class="dx-group-label">{label}</p>'
            f'<div class="dx-cells" style="--n:{len(cells)}">{"".join(cells)}</div>'
            '</div>'
        )

    def arrow(delta: float) -> str:
        return "&uarr;" if delta > 0 else ("&darr;" if delta < 0 else "&rarr;")

    # ── Policy decision ──
    rate = brief.get("repo_rate_pct")
    rate_value = f'{rate:.2f}<span class="dx-unit">%</span>' if rate is not None else dash
    action = (brief.get("rate_action") or "").lower()
    bps = brief.get("rate_change_bps")
    move = brief.get("last_rate_move")
    if action == "hold":
        status_value = "Unchanged"
        if move:
            _md = datetime.strptime(move["policy_cycle"], "%Y-%m-%d")
            status_sub = (
                f'Last move: {move["rate_action"]} {abs(int(move["rate_change_bps"] or 0))} bps, '
                f'{_md:%b %Y}'
            )
        else:
            status_sub = "No change on record"
    elif action in ("hike", "cut") and bps:
        status_value = (
            f'<span class="mpc-d-{action}">{"Raised" if action == "hike" else "Cut"} '
            f'{abs(int(bps))}<span class="dx-unit">bps</span></span>'
        )
        status_sub = f"From {rate - bps / 100:.2f}%" if rate is not None else ""
    else:
        status_value, status_sub = dash, ""
    stated = facts.get("stated_stance")
    rate_sub = f"Stated stance: {stated.capitalize()}" if stated else ""

    # ── Sentinel reading ──
    score = brief.get("composite_overall_score")
    prev_score = brief.get("previous_score")
    if score is not None:
        sdir = _stance_dir(score)
        score_value = f'<span class="mpc-{sdir}">{score:+.2f}</span>'
        score_sub = f'<b class="mpc-{sdir}">{sdir.title()}</b> on a &minus;1 to +1 scale'
    else:
        score_value, score_sub = dash, ""
    if score is not None and prev_score is not None:
        chg = score - prev_score
        cdir = _stance_dir(chg * 20)  # colour any visible move, not only |0.05|+
        chg_value = f'<span class="mpc-{cdir}">{arrow(chg)} {abs(chg):.2f}</span>'
        chg_sub = f"vs {prev_label} ({prev_score:+.2f})"
    else:
        chg_value, chg_sub = dash, "First scored cycle"

    # ── RBI projections ──
    def projection(key: str) -> tuple[str, str, str]:
        cur, old = facts.get(key), prev_facts.get(key)
        if not cur:
            return "", dash, ""
        fy = f'FY{cur["fy"][-2:]}'
        value = f'{cur["value"]:.1f}<span class="dx-unit">%</span>'
        if old and old["fy"] == cur["fy"]:
            d = round(cur["value"] - old["value"], 1)
            sub = (
                f'{arrow(d)} {abs(d):.1f} pp vs {prev_label}' if d
                else f"Unchanged vs {prev_label}"
            )
        else:
            sub = f"First projection for {fy}"
        return fy, value, sub

    cpi_fy, cpi_value, cpi_sub = projection("cpi")
    gdp_fy, gdp_value, gdp_sub = projection("gdp")
    proj_fy = cpi_fy or gdp_fy

    # ── Next meeting ──
    nxt = facts.get("next_meeting")
    if nxt:
        s, e = nxt["start"], nxt["end"]
        if s == e:
            when = f"{e.day} {e:%b %Y}"
        elif s.month == e.month:
            when = f"{s.day}&ndash;{e.day} {e:%b %Y}"
        else:
            when = f"{s.day} {s:%b} &ndash; {e.day} {e:%b %Y}"
        days = (e - date.today()).days
        if s > date.today():
            next_sub = f"Decision in {days} day{'s' if days != 1 else ''}"
        elif days >= 0:
            next_sub = "Meeting in session"
        else:
            next_sub = "Decision awaited in data"
        next_value = f'<span class="dx-date">{when}</span>'
    else:
        next_value, next_sub = dash, ""

    return (
        '<div class="dx">'
        + group("Policy decision", [
            cell("Repo rate", rate_value, rate_sub),
            cell("Status", status_value, status_sub),
        ])
        + group("Sentiment", [
            cell("Stance score", score_value, score_sub),
            cell("Change", chg_value, chg_sub),
        ])
        + group(f"RBI projections{' &middot; ' + proj_fy if proj_fy else ''}", [
            cell("CPI inflation", cpi_value, cpi_sub),
            cell("Real GDP growth", gdp_value, gdp_sub),
        ])
        + group("Next meeting", [
            cell("MPC dates", next_value, next_sub),
        ])
        + '</div>'
    )


_DIMENSIONS = {
    # key: (label, what -1 / +1 mean, reading when the score rises, when it falls)
    "inflation_stance":   ("Inflation concern", "−1 unconcerned · +1 alarmed",
                           "more alarmed", "less concerned"),
    "growth_stance":      ("Growth assessment", "−1 worried about growth · +1 confident",
                           "more confident", "more concerned"),
    "liquidity_stance":   ("Liquidity stance", "−1 easy liquidity · +1 tight",
                           "tighter", "easier"),
    "rate_guidance":      ("Rate guidance", "−1 cuts ahead · +1 hikes ahead",
                           "tilting toward hikes", "tilting toward cuts"),
    "fx_external_stance": ("External stance", "−1 tolerant of rupee weakness · +1 defensive",
                           "more defensive", "more tolerant"),
}
_ORDINAL = {1: "1st", 2: "2nd", 3: "3rd"}


def _signed(x: float) -> str:
    """+0.42 / −0.02 with a true minus sign."""
    return f"{x:+.2f}".replace("-", "&minus;")


def _weighted_dimensions(signals: dict) -> dict:
    """Sub-dimension scores combined with the composite's document weights."""
    out = {}
    for dim in _DIMENSIONS:
        parts = [
            (_DOC_WEIGHTS[t], sig[dim]) for t, sig in signals.items()
            if t in _DOC_WEIGHTS and sig.get(dim) is not None
        ]
        if parts:
            total = sum(w for w, _ in parts)
            out[dim] = sum(w * v for w, v in parts) / total
    return out


def _takeaways_html(brief: dict) -> str:
    """
    Key takeaways for the cycle, built only from stored data so every
    meeting gets the same six lines without another model call:
    the decision, the tone against it, what moved, the MPC's projections,
    the analyst's bottom line, and one verbatim line from the most
    emphatic document.
    """
    facts = brief.get("facts") or {}
    prev_facts = brief.get("previous_facts") or {}
    if brief.get("previous_cycle"):
        _month = datetime.strptime(brief["previous_cycle"], "%Y-%m-%d").strftime("%B")
        prev_in, prev_since = f"in {_month}", f"since {_month}"
    else:
        prev_in, prev_since = "at the previous meeting", "since the previous meeting"
    rows = []

    # Decision
    rate, action = brief.get("repo_rate_pct"), (brief.get("rate_action") or "").lower()
    streak = brief.get("decision_streak") or 0
    stated = facts.get("stated_stance")
    if rate is not None and action:
        if action == "hold":
            lead = f"Repo rate held at <b>{rate:.2f}%</b>"
            if streak > 1:
                lead += f" for a {_ORDINAL.get(streak, f'{streak}th')} straight meeting"
        else:
            bps = abs(int(brief.get("rate_change_bps") or 0))
            lead = f'Repo rate {"raised" if action == "hike" else "cut"} {bps} bps to <b>{rate:.2f}%</b>'
        if stated:
            lead += f"; {stated} stance retained" if action == "hold" else f"; stance: {stated}"
        rows.append(("Decision", lead + "."))

    # Tone
    score, prev = brief.get("composite_overall_score"), brief.get("previous_score")
    if score is not None:
        sdir = _stance_dir(score)
        text = f'Language reads <b class="mpc-{sdir}">{sdir} ({score:+.2f})</b>'
        if stated and stated != sdir:
            text += f", firmer than the stated {stated} stance" if sdir == "hawkish" and stated in ("neutral", "accommodative") \
                else f", at odds with the stated {stated} stance"
        if prev is not None:
            verb = "up" if score > prev else ("down" if score < prev else "unchanged")
            text += f"; {verb} from {prev:+.2f} {prev_in}" if verb != "unchanged" else f"; unchanged {prev_since}"
        rows.append(("Tone", text + "."))

    # What moved
    cur_dims = _weighted_dimensions(brief.get("signals") or {})
    old_dims = _weighted_dimensions(brief.get("previous_signals") or {})
    moves = sorted(
        ((d, old_dims[d], cur_dims[d]) for d in cur_dims if d in old_dims),
        key=lambda m: -abs(m[2] - m[1]),
    )
    moves = [m for m in moves if abs(m[2] - m[1]) >= 0.10][:2]
    if moves:
        parts = []
        for d, old, new in moves:
            label, scale, up, down = _DIMENSIONS[d]
            # The figures carry a hover note giving the sub-dimension's scale.
            parts.append(
                f'<b>{label if not parts else label.lower()}</b> '
                f'<span class="mpc-tk-fig" title="{label}: {scale}">{_signed(old)} &rarr; {_signed(new)}</span> '
                f'({up if new > old else down})'
            )
        rows.append(("Shift", " and ".join(parts) + f" {prev_since}."))
    elif old_dims:
        rows.append(("Shift", "No sub-dimension moved by more than 0.10 since the previous meeting."))

    # Projections
    proj = []
    for key, name in (("cpi", "CPI"), ("gdp", "GDP growth")):
        cur, old = facts.get(key), prev_facts.get(key)
        if not cur:
            continue
        fy = f'FY{cur["fy"][-2:]}'
        if old and old["fy"] == cur["fy"] and round(cur["value"] - old["value"], 1):
            verb = "raised" if cur["value"] > old["value"] else "trimmed"
            proj.append(f'{fy} {name} {verb} to <b>{cur["value"]:.1f}%</b> from {old["value"]:.1f}%')
        elif old and old["fy"] == cur["fy"]:
            proj.append(f'{fy} {name} kept at <b>{cur["value"]:.1f}%</b>')
        else:
            proj.append(f'{fy} {name} projected at <b>{cur["value"]:.1f}%</b>')
    if proj:
        text = "; ".join(proj)
        rows.append(("Outlook", text[0].upper() + text[1:] + "."))

    # Implication: the opening sentence of the narrative's "Practical
    # takeaway" paragraph, which the scoring prompt requires on every
    # document and which states the analyst's bottom line first.
    narrative = brief.get("composite_narrative") or ""
    m = re.search(r"Practical takeaway:\*{0,2}\s*(.+)", narrative, re.S)
    if m:
        body = " ".join(m.group(1).replace("**", "").split())
        # Split at a sentence end followed by a capital, so "5.25 per cent" and
        # "Q3:2026-27" do not break the sentence early.
        first = re.split(r"(?<=[.!?])\s+(?=[A-Z])", body, maxsplit=1)[0]
        if first:
            rows.append(("Implication", first))

    # In their words: first key phrase of the document leaning furthest
    # in the composite's direction
    signals = brief.get("signals") or {}
    if signals and score is not None:
        doc_type, sig = max(
            signals.items(),
            key=lambda kv: (kv[1].get("overall_score") or 0) * (1 if score >= 0 else -1),
        )
        phrases = sig.get("key_phrases") or []
        if phrases:
            names = {DOC_MINUTES: "Minutes", DOC_RESOLUTION: "Resolution", DOC_GOVERNOR: "Governor&rsquo;s Statement"}
            quote = phrases[0].strip().rstrip(".")
            rows.append((
                "In their words",
                f'<q>{quote}</q> <span class="mpc-tk-src">&mdash; {names.get(doc_type, doc_type)}</span>',
            ))

    if not rows:
        return ""
    return (
        '<ul class="mpc-tk">'
        + "".join(
            f'<li><span class="mpc-tk-label">{label}</span><span class="mpc-tk-text">{text}</span></li>'
            for label, text in rows
        )
        + "</ul>"
    )


def _section(title: str, anchor: str | None = None) -> None:
    anchor_attr = f' id="{anchor}"' if anchor else ""
    st.markdown(
        f'<div class="section-divider"></div>'
        f'<p class="section-header"{anchor_attr}>{title}</p>',
        unsafe_allow_html=True,
    )


def _anchor(prefix: str, title: str) -> str:
    """'Rates, Inflation & Credit' -> 'weekly-rates-inflation-credit'. Ids carry the page, so links
    shared before the pages were split still find their section."""
    return f"{prefix}-" + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")

def _render_summary(chart_path: Path) -> None:
    """The snapshot table at a table's width, not a share of the page's."""
    _render_capped(chart_path, CAP_TABLE)


def _pop_summary(charts: list[Path], keywords: list[str]) -> tuple[Path | None, list[Path]]:
    for kw in keywords:
        for c in charts:
            if kw in c.name:
                remaining = [x for x in charts if x != c]
                return c, remaining
    return None, charts


def _group(charts: list[Path], keyword: str) -> tuple[list[Path], list[Path]]:
    matched = [c for c in charts if keyword in c.name]
    rest = [c for c in charts if keyword not in c.name]
    return matched, rest


# ── World page helpers ──────────────────────────────────────────────────────

def _fresh_config(module):
    """
    A config module, reloaded when its file changes: Streamlit Cloud re-runs
    app.py after a push without re-importing modules, so a yearly
    meeting-calendar update would otherwise not show until a reboot.
    """
    mtime = Path(module.__file__).stat().st_mtime
    if getattr(module, "_loaded_mtime", None) != mtime:
        module = importlib.reload(module)
        module._loaded_mtime = mtime
    return module


def _world_config():
    return _fresh_config(_world_settings)


def _load_world_snapshot(charts: list[Path]) -> dict | None:
    """world_snapshot.json from the same folder as the World charts."""
    if not charts:
        return None
    path = charts[0].parent / "world_snapshot.json"
    if not path.exists():
        return None
    import json
    with path.open() as fh:
        return json.load(fh)


def _fmt_day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _next_meeting(meetings: list[str] | None) -> date | None:
    today = date.today()
    for m in meetings or []:
        d = date.fromisoformat(m)
        if d >= today:
            return d
    return None


def _move_phrase(bps: int, when: date) -> str:
    """'Last move: hike 25 bps, Sep 2026'. A move announced but not yet in force says when it takes effect."""
    verb, cls = ("hike", "mpc-d-hike") if bps > 0 else ("cut", "mpc-d-cut")
    timing = f"from {when.day} {when:%b}" if when > date.today() else f"{when:%b %Y}"
    return f'Last move: <b class="{cls}">{verb} {abs(bps)} bps</b>, {timing}'


def _central_bank_strip_html(snapshot: dict, brief: dict | None) -> str:
    """Six tiles: rate, last move and next decision for each bank. Missing data renders as a dash."""
    cfg = _world_config()
    dash = '<span class="dx-missing">&mdash;</span>'
    fetched = {b["id"]: b for b in snapshot.get("central_banks", [])}
    tiles = []
    for bank in cfg.CENTRAL_BANKS:
        rate, move, nxt = dash, "", ""
        if bank["id"] == "rbi":
            if brief and brief.get("repo_rate_pct") is not None:
                rate = f'{brief["repo_rate_pct"]:.2f}<span class="dx-unit">%</span>'
                lm = brief.get("last_rate_move")
                if lm and lm.get("rate_change_bps"):
                    bps = int(lm["rate_change_bps"])
                    bps = abs(bps) if lm.get("rate_action") == "hike" else -abs(bps)
                    move = _move_phrase(bps, date.fromisoformat(lm["policy_cycle"]))
                facts = brief.get("facts") or {}
                nm = facts.get("next_meeting")
                if nm and nm["end"] >= date.today():
                    nxt = f'Next: {_fmt_day(nm["end"])}'
        else:
            b = fetched.get(bank["id"], {})
            if b.get("status") == "ok":
                rate = f'{b["display"]}<span class="dx-unit">%</span>'
                if b.get("last_move"):
                    move = _move_phrase(b["last_move"]["bps"], date.fromisoformat(b["last_move"]["date"]))
            if bank["id"] == "pboc":
                nxt = "No fixed meeting dates"   # the overnight reverse repo rate is set in daily operations
            else:
                d = _next_meeting(bank["meetings"])
                nxt = f"Next: {_fmt_day(d)}" if d else "Next date not yet published"
        tiles.append(
            f'<div class="wcb-tile{" is-india" if bank["id"] == "rbi" else ""}">'
            f'<div class="wcb-bank" title="{bank["name"]}">{bank["short"]}</div>'
            f'<div class="wcb-rate">{rate}</div>'
            f'<div class="wcb-label">{bank["rate_label"]}</div>'
            f'<div class="wcb-sub">{move or "&nbsp;"}</div>'
            f'<div class="wcb-next">{nxt or "&nbsp;"}</div>'
            '</div>'
        )
    return '<div class="wcb">' + "".join(tiles) + "</div>"


def _calendar_html(snapshot: dict, brief: dict | None, days: int = 35) -> str:
    """Central bank decisions and US data releases in the next `days` days."""
    cfg = _world_config()
    today, horizon = date.today(), date.today() + timedelta(days=days)
    events: list[tuple[date, str, str, str]] = []
    for bank in cfg.CENTRAL_BANKS:
        for m in bank["meetings"] or []:
            d = date.fromisoformat(m)
            if today <= d <= horizon:
                events.append((d, bank["meeting_label"], "", "wcal-cb"))
    if brief:
        nm = (brief.get("facts") or {}).get("next_meeting")
        if nm and today <= nm["end"] <= horizon:
            events.append((nm["end"], "RBI MPC decision", "", "wcal-cb wcal-in"))
    for e in snapshot.get("calendar", []):
        d = date.fromisoformat(e["date"])
        if today <= d <= horizon:
            events.append((d, e["label"], "", ""))
    if not events:
        return '<p class="w-foot">No scheduled decisions or US releases in the next five weeks.</p>'
    events.sort(key=lambda e: (e[0], "wcal-cb" not in e[3]))
    items = "".join(
        f'<li class="{cls}"><span class="wcal-date">{d:%a %d %b}</span>'
        f'<span class="wcal-what">{label}{f"<small>{note}</small>" if note else ""}</span></li>'
        for d, label, note, cls in events
    )
    return f'<ul class="wcal">{items}</ul>'


def _scoreboard_html(snapshot: dict) -> str:
    """Six economies by six indicators; each cell shows its own period and change."""
    cfg = _world_config()
    cols = cfg.SCOREBOARD_COLUMNS

    def fmt_period(period: str, column: str, country: str) -> str:
        if column == "fx_ytd":
            return "DXY, year to date" if country == "US" else "year to date"
        if column == "policy_rate" and country == "IN":
            return f"{datetime.strptime(period, '%Y-%m-%d'):%b} MPC"
        if len(period) == 7:
            return datetime.strptime(period, "%Y-%m").strftime("%b")
        day = datetime.strptime(period, "%Y-%m-%d")
        # A rate announced but not yet in force is dated by the day it takes effect.
        label = f"{day.day} {day:%b}"
        return f"from {label}" if day.date() > date.today() else label

    def cell_html(country: str, column: str, cell: dict) -> str:
        title = f' title="{cell.get("source", "")}"'
        status = cell.get("status")
        if status == "awaiting":
            return f'<td{title}><span class="wsb-na">awaiting entry</span></td>'
        if status == "unavailable" or cell.get("value") is None:
            return f'<td{title}><span class="wsb-na">source failed</span></td>'
        v = cell["value"]
        if column == "fx_ytd":
            text = f"{v:+.1f}%"
        elif column == "policy_rate":
            text = f'{cell.get("display") or f"{v:.2f}"}%'
        elif column == "ten_year":
            text = f"{v:.2f}%"
        elif column == "mfg_pmi":
            text = f"{v:.1f}"
        else:
            text = f"{v:.1f}%"

        meta = [fmt_period(cell["period"], column, country)]
        ch = cell.get("change")
        if ch is not None:
            if column == "ten_year":
                bps = round(ch * 100)
                meta.append(f'<span class="wsb-flat">{bps:+d} bps / 1m</span>' if bps else '<span class="wsb-flat">unch 1m</span>')
            else:
                good = cols[column]["good"]
                if abs(ch) < 0.05:
                    meta.append('<span class="wsb-flat">unch</span>')
                else:
                    cls = "wsb-flat" if good is None else ("wsb-good" if (ch > 0) == (good == "up") else "wsb-bad")
                    meta.append(f'<span class="{cls}">{"&#9650;" if ch > 0 else "&#9660;"} {abs(ch):.1f}</span>')
        if column == "fx_ytd" and country != "US":
            cls = "wsb-good" if v > 0 else "wsb-bad"
            text = f'<span class="{cls}">{text}</span>'
        stale = status == "stale" and column != "mfg_pmi"
        if stale:
            meta.append('<span class="wsb-flag">not updated</span>')
        return (f'<td class="{"wsb-stale" if stale else ""}"{title}>'
                f'<span class="wsb-v">{text}</span><span class="wsb-m">{" &middot; ".join(meta)}</span></td>')

    head = "<th>Economy</th>" + "".join(f"<th>{c['label']}</th>" for c in cols.values())
    body = ""
    for row in snapshot.get("scoreboard", []):
        cells = "".join(cell_html(row["country"], k, row["cells"][k]) for k in cols)
        body += (f'<tr class="{"is-india" if row["country"] == "IN" else ""}">'
                 f'<th scope="row">{row["label"]}</th>{cells}</tr>')
    return f'<div class="wsb-wrap"><table class="wsb"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


# ── News strip ─────────────────────────────────────────────────────────────
# The week in headlines, on the Weekly Markets page, from the news.json that
# generate_news.py writes into each weekly edition folder. An edition without
# one (an older edition, or a run where every feed failed) shows no strip.
# Feed text is untrusted: every title is escaped and only http(s) links are kept.

_NH_ARROW = ('<svg class="nh-ext" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.7" '
             'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
             '<path d="M2.6 7.4 7.3 2.7"/><path d="M3.6 2.6h3.8v3.8"/></svg>')
_NH_LOCK = ('<svg class="nh-lock" viewBox="0 0 9 10" aria-hidden="true">'
            '<path d="M2.75 4.4V3.1a1.75 1.75 0 0 1 3.5 0v1.3" fill="none" stroke="currentColor" stroke-width="1.2"/>'
            '<rect x="1" y="4.3" width="7" height="5.2" rx="1.1" fill="currentColor"/></svg>')
_NH_INFO = ('<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.35" aria-hidden="true">'
            '<circle cx="8" cy="8" r="6.4"/><path d="M8 7.3v3.7" stroke-linecap="round"/>'
            '<circle cx="8" cy="5.05" r="0.2" fill="currentColor" stroke-width="1.1"/></svg>')


def _load_news(charts: list[Path]) -> dict | None:
    """news.json from the same edition folder as the Weekly charts, so headlines and charts always match."""
    path = charts[0].parent / "news.json" if charts else None
    if path is None or not path.exists():
        return None
    try:
        with path.open() as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _esc(text: str | None) -> str:
    """Feed text for st.markdown's HTML: escaped, with '$' kept from opening a maths span."""
    return html.escape(text or "").replace("$", "&#36;")


def _safe_url(url: str | None) -> str | None:
    return html.escape(url, quote=True) if re.match(r"https?://", url or "") else None


def _fmt_week(start: str, end: str) -> str:
    """'2026-09-10', '2026-09-17' -> '10–17 September 2026'."""
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if a.year != b.year:
        return f"{a.day} {a:%B %Y} &ndash; {b.day} {b:%B %Y}"
    if a.month != b.month:
        return f"{a.day} {a:%B} &ndash; {b.day} {b:%B %Y}"
    return f"{a.day}&ndash;{b.day} {b:%B %Y}"


def _and_list(names: list[str]) -> str:
    return names[0] if len(names) < 2 else ", ".join(names[:-1]) + " and " + names[-1]


def _nh_story_html(it: dict, rank: int, outlets_read: int, paywalled: set[str], lead: bool) -> str:
    """One headline: rank and theme, the linked headline, then outlet, date and how widely it was covered."""
    url = _safe_url(it.get("url"))
    first, _, last = _esc(it.get("title")).rpartition(" ")
    # The last word travels with the link arrow, so the arrow never sits alone on a line.
    text = ((f'<span class="nh-hl-text">{first} </span>' if first else "")
            + f'<span class="nh-nowrap"><span class="nh-hl-text">{last}</span>{_NH_ARROW if url else ""}</span>')
    headline = f'<span class="nh-hl">{text}</span>'
    if url:
        headline = (f'<a class="nh-link" href="{url}" target="_blank" rel="noopener noreferrer">'
                    f'{headline}<span class="nh-sr"> (opens in a new tab)</span></a>')

    also = it.get("also") or []
    covered = 1 + len(also)
    total = max(outlets_read, covered)
    pips = "".join('<i class="on"></i>' if k < covered else "<i></i>" for k in range(total))
    tip = f"Also covered by {_and_list(also)}" if also else "No other outlet read carried this story"
    if (it.get("days") or 0) > 1:
        tip += f"; in the news on {it['days']} days"
    tip = _esc(tip)
    lock = (f'{_NH_LOCK}<span class="nh-sr"> (may require a subscription)</span>'
            if it.get("publisher") in paywalled else "")
    day = date.fromisoformat(it["date"])
    return (
        f'<article class="nh-story {"nh-lead" if lead else "nh-item"}">'
        f'<div class="nh-kicker"><span class="nh-rank">{rank:02d}</span><span>{_esc(it.get("theme"))}</span></div>'
        f'{headline}'
        '<div class="nh-meta">'
        f'<span class="nh-pub">{_esc(it.get("publisher"))}{lock}</span><span class="nh-sep"></span>'
        f'<span>{day.day} {day:%b}</span><span class="nh-sep"></span>'
        f'<span class="nh-cov" title="{tip}"><span class="nh-pips" aria-hidden="true">{pips}</span>'
        f'{covered} of {total} outlets<span class="nh-sr">. {tip}.</span></span>'
        '</div></article>'
    )


def _headlines_html(news: dict) -> str | None:
    """
    The week in headlines: World (a lead story over a two-by-two grid) beside a
    narrower India column. A column with no headlines is left out.
    """
    h = news.get("headlines") or {}
    cfg = _fresh_config(_news_settings)
    paywalled = set(cfg.PAYWALLED_PUBLISHERS)
    cols, read = [], []
    for region, label in (("world", "World"), ("india", "India")):
        block = h.get(region) or {}
        items = block.get("items") or []
        if not items:
            continue
        outlets = block.get("publishers") or []
        read.append(f"<b>{label}:</b> {_esc(_and_list(outlets))}." if outlets else "")
        stories = [_nh_story_html(it, i + 1, len(outlets), paywalled, lead=i == 0) for i, it in enumerate(items)]
        rest = f'<div class="nh-rest">{"".join(stories[1:])}</div>' if len(stories) > 1 else ""
        cols.append(f'<div class="nh-col is-{region}"><div class="nh-region">{label}</div>{stories[0]}{rest}</div>')
    if not cols:
        return None

    themes = _and_list([name.lower() for name, _ in cfg.HEADLINE_THEMES])
    method = "".join(f"<span>{line.format(themes=themes)}</span>" for line in cfg.HEADLINE_METHOD)
    updated = ""
    try:
        stamp = datetime.strptime(news.get("generated_at", ""), "%Y-%m-%d %H:%M UTC")
        last = f"{_fmt_day(stamp.date())}, {stamp:%H:%M}&nbsp;UTC"
        reads = news.get("reads") or {}
        if (reads.get("count") or 0) > 1:
            first = datetime.strptime(reads["first"], "%Y-%m-%d %H:%M UTC")
            updated = f"Collected {reads['count']} times since {_fmt_day(first.date())}; last read {last}"
        else:
            updated = f"Read {last}"
        updated = f'<span class="nh-how-foot">{updated}</span>'
    except (ValueError, KeyError, TypeError):
        pass
    return (
        '<section class="nh" aria-labelledby="nh-title">'
        '<div class="nh-head">'
        '<div class="nh-head-l">'
        '<div class="nh-title" id="nh-title" role="heading" aria-level="2">The Week in Headlines</div>'
        f'<span class="nh-week">{_fmt_week(h["from"], h["to"])}</span>'
        '</div>'
        f'<details class="nh-how"><summary>{_NH_INFO}How these are chosen</summary>'
        f'<div class="nh-how-panel">{method}<span>{" ".join(r for r in read if r)}</span>{updated}</div></details>'
        '</div>'
        f'<div class="nh-grid{" is-single" if len(cols) == 1 else ""}">{"".join(cols)}</div>'
        '</section>'
    )


# ── State of the Economy, at the top of the India tab ──────────────────────
# The RBI's monthly article, from the soe.json that generate_soe.py writes into
# each India edition folder. An edition without one shows no briefing. Every
# sentence is RBI's own, quoted verbatim and dated: nothing here is summarised.

_SOE_CHEVRON = ('<svg class="soe-chev" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.8" '
                'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.4 1.8 6.9 5 3.4 8.2"/></svg>')


def _load_soe(charts: list[Path]) -> dict | None:
    """soe.json from the same edition folder as the India charts, so text and charts match."""
    path = charts[0].parent / "soe.json" if charts else None
    if path is None or not path.exists():
        return None
    try:
        with path.open(encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _soe_changes_html(changes: list[dict], compared_with: str | None,
                      edition: datetime) -> str:
    """
    What changed since last month: RBI's sentence on each topic above the one it
    wrote a month earlier. Both sides are quoted and both are dated, so the
    reader compares the Bank's own wording rather than a verdict formed here.
    """
    if not changes or not compared_with:
        return ""
    try:
        before_month = datetime.strptime(compared_with, "%Y-%m")
    except (TypeError, ValueError):
        return ""

    rows = []
    for change in changes:
        now, before = _esc(change.get("now")), _esc(change.get("before"))
        if not now or not before:
            continue
        rows.append(
            '<div class="soe-chg">'
            f'<div class="soe-chg-topic">{_esc(change.get("topic"))}</div>'
            '<div class="soe-chg-lines">'
            f'<div class="soe-chg-now">'
            f'<span class="soe-chg-when is-now">{edition:%b}</span>{now}</div>'
            f'<div class="soe-chg-was">'
            f'<span class="soe-chg-when">{before_month:%b}</span>{before}</div>'
            '</div></div>'
        )
    if not rows:
        return ""
    return ('<div class="soe-changes">'
            f'<div class="soe-chg-head">What changed since {before_month:%B}</div>'
            f'<div>{"".join(rows)}</div></div>')


def _soe_changes_block(soe: dict) -> str:
    """The month-on-month comparison alone, for the column beside the snapshot table."""
    try:
        edition = datetime.strptime(soe["month"], "%Y-%m")
    except (KeyError, TypeError, ValueError):
        return ""
    return _soe_changes_html(soe.get("changes") or [], soe.get("compared_with"), edition)


def _soe_html(soe: dict) -> str | None:
    """
    RBI's opening summary, its concluding assessment behind a disclosure, and
    where it came from. The month-on-month comparison is drawn separately, in the
    column beside the snapshot table (`_soe_changes_block`). Returns None when
    the file is not what it should be, so a bad read leaves the tab without a
    briefing rather than with a fragment.

    The publication date is read but not printed: the edition month is already
    beside the title, and the date is only needed to tell a stale edition.
    """
    cfg = _fresh_config(_soe_settings)
    try:
        published = date.fromisoformat(soe["published"])
        edition = datetime.strptime(soe["month"], "%Y-%m")
        summary = _esc(soe["summary"]).strip()
    except (KeyError, TypeError, ValueError):
        return None
    if not summary:
        return None

    conclusion = [_esc(p) for p in (soe.get("conclusion") or []) if str(p).strip()]
    more = ""
    if conclusion:
        paragraphs = "".join(f"<span>{p}</span>" for p in conclusion)
        more = ('<details class="soe-more">'
                f'<summary>{_SOE_CHEVRON}RBI&rsquo;s concluding assessment</summary>'
                f'<div class="soe-concl">{paragraphs}</div></details>')

    url = _safe_url(soe.get("url"))
    link = (f'<a class="soe-link" href="{url}" target="_blank" rel="noopener noreferrer">'
            f'Read the full article{_NH_ARROW}<span class="nh-sr"> (opens in a new tab)</span></a>'
            if url else "")

    # The article is monthly; past the limit, say so rather than let a dated
    # quote read as this month's view.
    stale = ""
    if (date.today() - published).days > cfg.MAX_EDITION_AGE_DAYS:
        stale = ('<span class="soe-dot"></span>'
                 '<span class="soe-stale">Latest edition published; no newer one yet</span>')

    return (
        '<section class="soe" aria-labelledby="soe-title">'
        '<div class="soe-head">'
        '<div class="soe-head-l">'
        '<div class="soe-title" id="soe-title" role="heading" aria-level="2">State of the Economy</div>'
        f'<span class="soe-edition">{edition:%B %Y}</span>'
        '</div>'
        '</div>'
        f'<div class="soe-lede">{summary}</div>'
        f'{more}'
        '<div class="soe-meta">'
        f'<span class="soe-src">{cfg.ATTRIBUTION}</span>'
        f'{stale}'
        f'{"<span class=" + chr(34) + "soe-dot" + chr(34) + "></span>" + link if link else ""}'
        '</div>'
        '</section>'
    )


# ── Chart search ───────────────────────────────────────────────────────────
# Every chart on the site, findable by name from any page. The index is built
# from the chart files themselves, so a chart a generator adds is searchable as
# soon as it is published and one that is dropped disappears with it: no list of
# charts is kept by hand here. A result links to the chart's own anchor.

_SEARCH_PAGES: list[tuple[str, str, str]] = [
    # (chart folder, page name, url path)
    ("weekly",       "Weekly Markets", "weekly"),
    ("macro",        "World",          "world"),
    ("india",        "India",          "india"),
    ("rbi_sentinel", "RBI Sentinel",   "rbi-sentinel"),
]

# What a reader types, against what the chart files are called. Every term on the
# right appears in a filename; nothing here renames a chart or invents a subject
# the site does not cover.
_SEARCH_ALIASES: dict[str, tuple[str, ...]] = {
    "cpi": ("inflation",), "wpi": ("inflation",), "prices": ("inflation",),
    "jobs": ("labour",), "employment": ("labour",), "unemployment": ("labour",),
    "stocks": ("equities", "sector", "nifty", "breadth"), "shares": ("equities", "nifty"),
    "bonds": ("yield", "bond", "spreads"), "gsec": ("yield", "bond"), "gilts": ("yield", "bond"),
    "rates": ("rate", "yield", "stance"), "repo": ("rate", "stance"),
    "policy": ("rbi", "stance", "rate"), "mpc": ("rbi", "stance", "sentiment"),
    "borrowers": ("credit",),
    "currency": ("fx", "forex", "dollar"), "rupee": ("fx", "forex"), "dollar": ("fx", "dollar"),
    "growth": ("pmi", "iip", "cli"), "activity": ("pmi", "iip"), "industrial": ("iip",),
    "budget": ("fiscal", "expenditure", "capex", "gst"), "tax": ("gst",),
    "liquidity": ("money", "credit"), "loans": ("credit",),
    "lending": ("credit",), "deposits": ("credit",),
    "foreign": ("fpi", "forex", "em"), "fii": ("fpi",), "flows": ("fpi",),
    "crude": ("oil",), "energy": ("oil", "commodities"),
    "crypto": ("btc", "eth"), "bitcoin": ("btc",),
    "valuation": ("cape", "erp", "premium"), "valuations": ("cape", "erp", "premium"),
    "volatility": ("vix", "move"), "emerging": ("em",),
}

_SEARCH_MIN_CHARS = 2
_SEARCH_MAX_HITS = 7


# A chart is named once, by clean_title in charts/loader.py, and the caption
# under the image and the suggestion in this box are the same string. The
# acronym map that used to live here moved there, so the two cannot drift.


@st.cache_data(ttl=600, show_spinner=False)
def _search_index() -> list[dict]:
    """Every published chart: what it is called, which page it is on, where it sits."""
    index = []
    for folder, page, url_path in _SEARCH_PAGES:
        charts, _ = get_charts(folder)
        for chart in charts:
            title = _chart_title(chart.name)
            index.append({
                "title": title,
                "page": page,
                "path": url_path,
                "slug": _chart_slug(chart.name),
                "terms": f"{title} {chart_key(chart.name)} {page}".lower().replace("_", " "),
            })
    return index


# Section links appear before their destinations during a streamed page build.
# Install one parent-document listener before rendering: remember the latest
# click, wait for its target, and follow image layout changes until settled.
# Manual input, page navigation, or chart search releases the pending jump.
_SECTION_JUMP_JS = r"""
(() => {
  const outer = window.parent, doc = outer.document;
  if (outer.__ehSectionJumpCleanup) outer.__ehSectionJumpCleanup();
  let timer = null, pending = null;
  const cancel = () => {
    if (timer !== null) outer.clearInterval(timer);
    timer = null;
    if (pending) pending.link.removeAttribute("aria-busy");
    pending = null;
  };
  const tick = () => {
    if (!pending) return;
    const now = outer.Date.now();
    if (outer.location.pathname !== pending.path || now - pending.started > 120000) {
      cancel(); return;
    }
    const target = doc.getElementById(pending.id);
    const main = doc.querySelector('[data-testid="stMain"]');
    if (!target || !main) return;
    const position = target.getBoundingClientRect().top - main.getBoundingClientRect().top
                     + main.scrollTop - 72;
    // Reserve room for the fixed header; clamp near the bottom of a short page.
    const top = Math.max(0, Math.min(position, main.scrollHeight - main.clientHeight));
    if (pending.top === null || Math.abs(top - pending.top) > 1) {
      pending.top = top;
      pending.settled = now;
    }
    // Explicit instant scrolling also overrides the page's smooth-scroll CSS.
    if (Math.abs(main.scrollTop - top) > 1) main.scrollTo({top, behavior: "instant"});
    const loadingAbove = Array.from(main.querySelectorAll("img")).some((img) =>
      !img.complete && Boolean(img.compareDocumentPosition(target) & 4));
    if (!loadingAbove && now - pending.settled >= 1500) cancel();
  };
  const start = (link, updateURL) => {
    const href = link.getAttribute("href");
    if (!href || !/^#[a-z0-9-]+$/.test(href)) return;
    cancel();
    pending = {id: href.slice(1), link, path: outer.location.pathname,
               started: outer.Date.now(), settled: outer.Date.now(), top: null};
    link.setAttribute("aria-busy", "true");
    if (updateURL && outer.location.hash !== href) {
      const url = new URL(outer.location.href);
      url.hash = href;
      outer.history.pushState(null, "", url);
    }
    timer = outer.setInterval(tick, 100);
    tick();
  };
  const onClick = (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey
        || event.shiftKey || event.altKey) return;
    const link = event.target.closest && event.target.closest('.tab-jump a[href^="#"]');
    if (!link) return;
    event.preventDefault();
    start(link, true);
  };
  const onKey = (event) => {
    if (["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", " ", "Escape"].includes(event.key)) cancel();
  };
  const onPointer = (event) => {
    if (!event.target.closest || !event.target.closest('.tab-jump a[href^="#"]')) cancel();
  };
  doc.addEventListener("click", onClick, true);
  doc.addEventListener("wheel", cancel, {passive: true, capture: true});
  doc.addEventListener("touchstart", cancel, {passive: true, capture: true});
  doc.addEventListener("keydown", onKey, true);
  doc.addEventListener("pointerdown", onPointer, true);
  // Cancel immediately when another page is chosen, including before its URL updates.
  const onPageClick = (event) => {
    if (event.target.closest && event.target.closest('[class*="st-key-ehnav-"] a')) cancel();
  };
  doc.addEventListener("click", onPageClick, true);
  outer.__ehSectionJumpCancel = cancel;
  outer.__ehSectionJumpCleanup = () => {
    cancel();
    doc.removeEventListener("click", onClick, true);
    doc.removeEventListener("click", onPageClick, true);
    doc.removeEventListener("wheel", cancel, true);
    doc.removeEventListener("touchstart", cancel, true);
    doc.removeEventListener("keydown", onKey, true);
    doc.removeEventListener("pointerdown", onPointer, true);
  };
})();
"""


# Chart-search scrolling also waits for its anchor and subsequent image layout.
# Streamlit scrolls its own container, so offsets are relative to stMain.
_SCROLL_JS = r"""
function ehScrollToChart(outer, slug) {
  if (outer.__ehSectionJumpCancel) outer.__ehSectionJumpCancel();
  const doc = outer.document, id = "chart-" + slug;
  const box = () => doc.querySelector('[data-testid="stMain"]');
  const place = () => {
    const target = doc.getElementById(id) || doc.getElementById(slug);
    if (!target) return false;
    const main = box();
    if (main) {
      const top = target.getBoundingClientRect().top - main.getBoundingClientRect().top
                  + main.scrollTop - 24;
      main.scrollTo({top: Math.max(top, 0), behavior: "auto"});
    } else {
      target.scrollIntoView({block: "start"});
    }
    return true;
  };
  if (outer.__ehScrollTimer) clearInterval(outer.__ehScrollTimer);
  let tries = 0;
  outer.__ehScrollTimer = setInterval(() => {
    if (place()) {
      clearInterval(outer.__ehScrollTimer);
      const holds = [300, 900, 1800, 3000].map((ms) => setTimeout(place, ms));
      const release = () => holds.forEach(clearTimeout);
      const main = box() || outer;
      ["wheel", "touchstart", "keydown"].forEach(
        (e) => main.addEventListener(e, release, {once: true, passive: true}));
      const url = new URL(outer.location.href);
      url.searchParams.delete("chart");
      outer.history.replaceState(null, "", url);
    } else if (++tries > 150) {
      clearInterval(outer.__ehScrollTimer);
    }
  }, 100);
}
"""


def _scroll_to_chart_html(slug: str) -> str:
    """The scroll on its own, for ?chart=<slug> arriving in the URL."""
    return ("<script>" + _SCROLL_JS
            + f"ehScrollToChart(window.parent, {json.dumps(slug)});</script>")


# ── The search box ─────────────────────────────────────────────────────────
# Streamlit's own text input only reports what was typed once Enter is pressed,
# which is not how a search box behaves anywhere else, so the field is drawn in
# a component frame with the whole chart index inside it and matches the reader
# as they type. Two things follow from that frame:
#
#   * the list of suggestions is drawn in the page rather than in the frame —
#     an iframe cannot paint outside itself, and the list has to lie over the
#     page instead of pushing it down;
#   * choosing a chart on another page clicks that page's own link, so the app
#     moves as it does when the reader clicks it, and the scroll above waits
#     for the chart to arrive. A full page load is the fallback if that link
#     is not there.
_SEARCH_TEMPLATE = r"""
<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body { margin: 0; padding: 0; background: transparent; overflow: hidden; }
.ehs-box {
  display: flex; align-items: center; gap: 0.5rem;
  background: #FFFFFF; border: 1px solid rgba(10, 31, 61, 0.22); border-radius: 2px;
  padding: 0.4rem 0.6rem; transition: border-color 0.15s ease;
}
.ehs-box:focus-within { border-color: #0A1F3D; }
.ehs-icon { flex: none; width: 15px; height: 15px; display: block; }
#ehs-q {
  flex: 1 1 auto; min-width: 0; border: 0; outline: 0; background: transparent;
  font-family: 'Inter', -apple-system, sans-serif; font-size: 0.85rem;
  color: #0A1F3D; line-height: 1.45; padding: 0;
}
#ehs-q::placeholder { color: #8A929E; }
#ehs-q::-webkit-search-cancel-button { display: none; }
.ehs-clear {
  flex: none; display: none; border: 0; background: transparent; cursor: pointer;
  padding: 0 0 0 0.2rem; line-height: 1; color: #8A929E;
  font-family: 'Inter', -apple-system, sans-serif; font-size: 1rem; font-weight: 600;
}
.ehs-clear:hover { color: #0A1F3D; }
.ehs-box.has-text .ehs-clear { display: block; }
</style></head><body>
<div class="ehs-box" id="ehs-box">
  <svg class="ehs-icon" viewBox="0 0 24 24" fill="none" stroke="#000000" stroke-width="2.4"
       stroke-linecap="round" aria-hidden="true">
    <circle cx="10.4" cy="10.4" r="7.1"/><path d="M15.6 15.6 L21 21"/>
  </svg>
  <input id="ehs-q" type="text" autocomplete="off" spellcheck="false"
         placeholder="__PLACEHOLDER__" aria-label="Search charts"
         role="combobox" aria-expanded="false" aria-autocomplete="list">
  <button class="ehs-clear" id="ehs-clear" type="button" aria-label="Clear search">&times;</button>
</div>
<script>
__SCROLL__
(() => {
  const INDEX = __INDEX__, ALIASES = __ALIASES__, PATHS = __PATHS__;
  const MAX = __MAX__, MIN = __MIN__;
  const outer = window.parent, doc = outer.document, frame = window.frameElement;
  const box = document.getElementById("ehs-box");
  const input = document.getElementById("ehs-q");
  const clearBtn = document.getElementById("ehs-clear");

  const PANEL_CSS = `
#ehs-panel {
  position: fixed; z-index: 2000000; display: none;
  background: #FFFFFF; border: 1px solid rgba(10, 31, 61, 0.22); border-top: none;
  box-shadow: 0 12px 30px rgba(10, 31, 61, 0.14);
  max-height: 21rem; overflow-y: auto;
}
#ehs-panel.is-open { display: block; }
.ehs-hit {
  display: flex; align-items: baseline; justify-content: space-between; gap: 1rem;
  padding: 0.44rem 0.72rem 0.48rem 0.72rem; cursor: pointer;
  border-bottom: 1px solid rgba(10, 31, 61, 0.07);
}
.ehs-hit:last-child { border-bottom: none; }
.ehs-hit.is-active { background: #F4F2E9; }
.ehs-hit-name {
  font-family: 'Newsreader', Georgia, 'Times New Roman', serif; font-optical-sizing: auto;
  font-size: 0.95rem; font-weight: 400; line-height: 1.3; color: #0A1F3D; min-width: 0;
}
.ehs-hit-name b { font-weight: 700; color: #000000; }
.ehs-hit-page {
  font-family: 'Inter', -apple-system, sans-serif; font-size: 0.58rem; font-weight: 700;
  letter-spacing: 0.07em; text-transform: uppercase; color: #A85600; white-space: nowrap;
}
.ehs-empty {
  font-family: 'Inter', -apple-system, sans-serif; font-size: 0.78rem; color: #6A7280;
  padding: 0.55rem 0.72rem 0.6rem 0.72rem;
}
.ehs-foot {
  font-family: 'Inter', -apple-system, sans-serif; font-size: 0.55rem; font-weight: 600;
  letter-spacing: 0.06em; text-transform: uppercase; color: #9AA2AD;
  padding: 0.4rem 0.72rem 0.45rem 0.72rem; border-top: 1px solid rgba(10, 31, 61, 0.07);
}
`;

  // A rerun rebuilds this frame; anything the last one left in the page goes first.
  if (outer.__ehsCleanup) { try { outer.__ehsCleanup(); } catch (e) {} }
  if (!doc.getElementById("ehs-panel-style")) {
    const style = doc.createElement("style");
    style.id = "ehs-panel-style";
    style.textContent = PANEL_CSS;
    doc.head.appendChild(style);
  }
  const panel = doc.createElement("div");
  panel.id = "ehs-panel";
  panel.setAttribute("role", "listbox");
  doc.body.appendChild(panel);

  const esc = (s) => String(s).replace(/[&<>"]/g,
    (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));

  // What the reader typed, shown in bold where it matched the chart's name.
  const mark = (title, words) => {
    let out = esc(title);
    for (const w of words) {
      if (w.length < 2) continue;
      const safe = w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      out = out.replace(new RegExp("(" + safe + ")", "ig"), "<b>$1</b>");
    }
    return out;
  };

  // A typo still finds the chart: one edit for a short word, two for a long one.
  const near = (a, b) => {
    if (Math.abs(a.length - b.length) > 2) return false;
    let prev = Array.from({length: b.length + 1}, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const cur = [i];
      for (let j = 1; j <= b.length; j++) {
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1,
                          prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      }
      prev = cur;
    }
    return prev[b.length] <= (Math.max(a.length, b.length) >= 8 ? 2 : 1);
  };

  // Every word has to match something, so a second word narrows the list
  // rather than widening it. A word matches a chart's name, its page, or one
  // of the aliases; the start of a word counts for more than the middle of one.
  const search = (text) => {
    const words = text.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
    if (!words.length || words.join("").length < MIN) return {words: words, hits: []};
    const found = [];
    for (const item of INDEX) {
      const terms = item.terms, vocab = terms.split(" ");
      let score = 0, ok = true;
      for (const word of words) {
        if (vocab.some((v) => v.startsWith(word))) score += 3;
        else if (terms.indexOf(word) >= 0) score += 2;
        else {
          const aliases = (ALIASES[word] || []).filter((a) => terms.indexOf(a) >= 0).length;
          if (aliases) score += aliases;
          else if (word.length >= 4 && vocab.some((v) => near(word, v))) score += 1;
          else { ok = false; break; }
        }
      }
      if (ok && score) found.push([score, item]);
    }
    found.sort((a, b) => b[0] - a[0] || a[1].title.localeCompare(b[1].title));
    return {words: words, hits: found.slice(0, MAX).map((h) => h[1])};
  };

  let shown = [], active = -1, open = false;

  const place = () => {
    const r = frame.getBoundingClientRect();
    const b = box.getBoundingClientRect();
    if (r.bottom < 0 || r.top > outer.innerHeight) { panel.classList.remove("is-open"); return; }
    panel.style.left = r.left + "px";
    panel.style.top = (r.top + b.height) + "px";
    panel.style.width = r.width + "px";
    if (open) panel.classList.add("is-open");
  };

  const show = () => { open = true; input.setAttribute("aria-expanded", "true"); place(); };
  const hide = () => {
    open = false; active = -1;
    input.setAttribute("aria-expanded", "false");
    panel.classList.remove("is-open");
  };

  const paint = () => {
    const rows = panel.querySelectorAll(".ehs-hit");
    rows.forEach((row, i) => row.classList.toggle("is-active", i === active));
    if (active >= 0 && rows[active]) rows[active].scrollIntoView({block: "nearest"});
  };

  const render = () => {
    const text = input.value;
    box.classList.toggle("has-text", text.length > 0);
    if (!text.trim()) { panel.innerHTML = ""; hide(); return; }
    const {words, hits} = search(text);
    shown = hits;
    active = hits.length ? 0 : -1;
    panel.innerHTML = hits.length
      ? hits.map((h, i) =>
          '<div class="ehs-hit' + (i === 0 ? " is-active" : "") + '" data-i="' + i + '"'
          + ' role="option" aria-selected="' + (i === 0) + '">'
          + '<span class="ehs-hit-name">' + mark(h.title, words) + "</span>"
          + '<span class="ehs-hit-page">' + esc(h.page) + "</span></div>").join("")
        + '<div class="ehs-foot">&uarr;&darr; to move &middot; Enter to open</div>'
      : '<div class="ehs-empty">No chart matches &ldquo;' + esc(text.trim()) + "&rdquo;.</div>";
    show();
  };

  // Which page is on screen: the app's default page answers to the root URL,
  // so anything that is not one of the other paths is the default.
  const currentPath = () => {
    const seg = outer.location.pathname.replace(/\/+$/, "").split("/").pop() || "";
    return PATHS.indexOf(seg) >= 0 ? seg : PATHS[0];
  };

  const hardNav = (item) => {
    let base = outer.location.pathname.replace(/\/+$/, "");
    const seg = base.split("/").pop();
    if (PATHS.indexOf(seg) >= 0) base = base.slice(0, -(seg.length + 1));
    outer.location.assign(base + "/" + (item.path === PATHS[0] ? "" : item.path)
                          + "?chart=" + encodeURIComponent(item.slug));
  };

  const go = (item) => {
    if (!item) return;
    hide();
    input.blur();
    if (currentPath() === item.path) { ehScrollToChart(outer, item.slug); return; }
    const link = doc.querySelector('[class*="st-key-ehnav-' + item.path + '"] a');
    if (!link) { hardNav(item); return; }
    link.click();
    // The scroll is armed only once the app has actually changed page: two
    // pages can hold a chart of the same name, and it should be the new one.
    let waited = 0;
    const timer = setInterval(() => {
      if (currentPath() === item.path) { clearInterval(timer); ehScrollToChart(outer, item.slug); }
      else if ((waited += 100) > 2500) { clearInterval(timer); hardNav(item); }
    }, 100);
  };

  input.addEventListener("input", render);
  input.addEventListener("focus", () => { if (input.value.trim()) render(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!open || !shown.length) return;
      e.preventDefault();
      active = (active + (e.key === "ArrowDown" ? 1 : shown.length - 1)) % shown.length;
      paint();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (shown.length) go(shown[Math.max(active, 0)]);
    } else if (e.key === "Escape") {
      if (open) hide();
      else { input.value = ""; render(); }
    }
  });
  clearBtn.addEventListener("click", () => { input.value = ""; render(); input.focus(); });

  // mousedown, not click: the field must not lose focus before the choice is read.
  const onPanelDown = (e) => {
    const row = e.target.closest(".ehs-hit");
    if (!row) return;
    e.preventDefault();
    go(shown[+row.dataset.i]);
  };
  const onPanelMove = (e) => {
    const row = e.target.closest(".ehs-hit");
    if (!row) return;
    active = +row.dataset.i;
    paint();
  };
  const onDocDown = (e) => { if (!panel.contains(e.target)) hide(); };
  const onMove = () => { if (open) place(); };

  panel.addEventListener("mousedown", onPanelDown);
  panel.addEventListener("mousemove", onPanelMove);
  doc.addEventListener("mousedown", onDocDown);
  outer.addEventListener("scroll", onMove, true);
  outer.addEventListener("resize", onMove);

  outer.__ehsCleanup = () => {
    doc.removeEventListener("mousedown", onDocDown);
    outer.removeEventListener("scroll", onMove, true);
    outer.removeEventListener("resize", onMove);
    const stale = doc.getElementById("ehs-panel");
    if (stale) stale.remove();
  };
})();
</script></body></html>
"""

_SEARCH_PLACEHOLDER = "Search charts — try credit, PMI, inflation, gold"
_SEARCH_BOX_HEIGHT = 44          # the field, drawn at the top of its frame


def _search_box_html() -> str:
    """The search field, with every chart on the site inside it."""
    return (_SEARCH_TEMPLATE
            .replace("__SCROLL__", _SCROLL_JS)
            .replace("__INDEX__", json.dumps(_search_index(), separators=(",", ":")))
            .replace("__ALIASES__", json.dumps({k: list(v) for k, v in _SEARCH_ALIASES.items()},
                                               separators=(",", ":")))
            .replace("__PATHS__", json.dumps([p for _, _, p in _SEARCH_PAGES],
                                             separators=(",", ":")))
            .replace("__MAX__", str(_SEARCH_MAX_HITS))
            .replace("__MIN__", str(_SEARCH_MIN_CHARS))
            .replace("__PLACEHOLDER__", _SEARCH_PLACEHOLDER))


def _page_header_html(title: str, dek: str = "", meta_label: str = "", meta_value: str = "",
                      nav: list[tuple[str, str]] | None = None) -> str:
    """
    Page masthead; `nav` is (label, anchor id) pairs drawn as jump links under
    the standfirst. The standfirst and the right-hand meta are both optional —
    a page with nothing to date (About) carries the title alone.
    """
    links = ""
    if nav:
        links = ('<nav class="tab-jump" aria-label="Sections">'
                 + "".join(f'<a href="#{anchor}">{label}</a>' for label, anchor in nav)
                 + '</nav>')
    meta = ""
    if meta_label or meta_value:
        meta = ('<div class="rbi-head-meta">'
                f'<span class="rbi-head-meta-label">{meta_label}</span>'
                f'<span class="rbi-head-meta-value">{meta_value}</span>'
                '</div>')
    return (
        '<div class="rbi-head">'
        '<div class="rbi-head-text">'
        f'<p class="rbi-head-title">{title}</p>'
        + (f'<p class="rbi-head-dek">{dek}</p>' if dek else "")
        + f'{links}'
        '</div>'
        f'{meta}'
        '</div>'
    )


# ── Answer-led front page and India evidence ────────────────────────────────

_EH_QUESTIONS = (
    "How is India’s economic activity trending?",
    "How are inflation pressures evolving?",
    "How are monetary conditions changing?",
    "How is India’s external position changing?",
    "How are public finances evolving?",
    "How are Indian equities performing?",
    "How is consumer confidence trending?",
)
_EH_ANCHORS = ("Growth & Activity", "Inflation & Monetary Conditions",
               "Monetary Conditions", "External Sector", "Public Finances",
               "Equity Markets", "Consumer Confidence")

_EH_STYLE = """
<style>
/* Streamlit's markdown typography needs scoped overrides on p/h elements. */
.eh-question {font-family:Inter,sans-serif;}
.eh-question h2 {font-family:Inter,sans-serif!important;}
.eh-card .eh-card-title {font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif!important;
    font-size:18px!important;font-weight:600!important;line-height:1.4!important;
    margin:0 0 14px!important;padding:0!important;}
.eh-question h2 {font-size:1rem!important;line-height:1.5!important;margin:0 0 14px!important;padding:0!important;}
p.eh-evidence {font-size:.86rem!important;line-height:1.6!important;margin:12px 0!important;}
.eh-front {--nh-ink:#0A1F3D;color:#172331;margin:2.2rem 0 36px;font-family:Inter,sans-serif;}
.eh-cards {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px;grid-auto-rows:1fr;margin-top:22px;padding:0 5px 5px 0;}
.eh-card {position:relative;display:flex;flex-direction:column;background:#f8f0e3;border:2px solid #28251f;
    box-shadow:4px 4px 0 #28251f;padding:20px 20px 14px;min-width:0;transition:transform 180ms ease;}
@media(hover:hover) and (pointer:fine) {.eh-card:hover {transform:scale(1.025);z-index:1;}}
@media(prefers-reduced-motion:reduce) {.eh-card {transition:none;}}
.eh-card .eh-card-title {letter-spacing:0;text-transform:none;padding-right:28px!important;min-height:76px;}
.eh-card .eh-card-title a {display:block;color:#28251f!important;text-decoration:none!important;}
.eh-card .eh-card-title a:hover {text-decoration:underline!important;text-underline-offset:3px;}
.eh-card .eh-card-title a:focus-visible {outline:2px solid #853342;outline-offset:4px;}
.eh-card .eh-arrow {position:absolute;top:20px;right:20px;white-space:nowrap;line-height:1.4;}
.eh-card .eh-card-title a::after {content:"";position:absolute;inset:0;}
.eh-card:focus-within {outline:2px solid #0A1F3D;outline-offset:6px;}
.eh-card p.eh-conclusion {font-family:'Newsreader',Georgia,serif;font-size:1.08rem!important;
    line-height:1.45!important;font-weight:600;color:#28251f;margin:0 0 8px!important;overflow-wrap:break-word;}
.eh-card .eh-state {align-self:flex-start;border:1px solid #a84439;color:#923d34;
    font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-size:.76rem;
    line-height:1.4;font-weight:700;letter-spacing:.06em;text-transform:uppercase;padding:3px 7px;margin:0;
    margin-top:auto;}
.eh-card p.eh-evidence {font-family:'Newsreader',Georgia,'Times New Roman',serif;
    font-size:1.08rem!important;line-height:1.45!important;margin:0 0 14px!important;color:#514b42;}
.eh-state {font-size:1.65rem;line-height:1.15;font-weight:700;letter-spacing:-.025em;}
.eh-evidence {font-size:.86rem;line-height:1.6;margin:12px 0;}
.eh-question {border-top:3px solid #172331;padding:18px 0 8px;margin-top:30px;color:#172331;}
.eh-question h2 {font-size:1rem;letter-spacing:.025em;text-transform:uppercase;margin:0 0 14px;padding:0;}
.eh-metrics {display:flex;flex-wrap:wrap;gap:12px 30px;margin:18px 0;}
.eh-metric {font-size:.75rem;color:#606773;}
.eh-metric b {display:block;color:#172331;font-size:1.15rem;font-variant-numeric:tabular-nums;}
.eh-chart-source {font-family:Inter,sans-serif;font-size:.76rem;line-height:1.5;color:#606773;margin:.6rem 0 0;}
.eh-chart-source a {color:#315f82;text-decoration:underline;text-underline-offset:2px;}
@media(max-width:1000px) {.eh-cards {grid-template-columns:repeat(2,minmax(0,1fr));}}
@media(max-width:640px) {.eh-cards {grid-template-columns:minmax(0,1fr);}.eh-card {padding:18px 18px 14px;}.eh-card .eh-arrow {top:18px;right:18px;}.eh-card .eh-card-title {min-height:0;}}
</style>
"""


def _eh_number(value) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(value)


@st.cache_data(ttl=600, show_spinner=False)
def _eh_monetary_market_snapshot() -> dict:
    """Latest validated RBI readings reused by the section metrics and source links."""
    result = {}
    try:
        import pandas as pd
        from charts.india_charts.india_monetary import (
            liquidity_average, treps_spread_data, wacr_spread_data,
        )
        from data.fetchers.rbi_money_market import read_rows as read_money_market

        frame = pd.DataFrame(read_money_market())
        frame["date"] = pd.to_datetime(frame["date"], errors="raise")
        frame = frame.sort_values("date")
        for key, valid in (("wacr", wacr_spread_data(frame)),
                           ("treps", treps_spread_data(frame))):
            latest = valid.iloc[-1]
            result[key] = {
                "value": float(latest["spread_bps"]),
                "date": latest.name.strftime("%Y-%m-%d"),
                "repo_rate": float(latest["repo_rate"]),
                "source_url": latest["source_url"],
            }

        latest = frame.iloc[-1]
        result["system_liquidity"] = {
            "value": float(latest["net_liquidity_injection_cr"]),
            "date": latest["date"].strftime("%Y-%m-%d"),
            "source_url": latest["source_url"],
        }
        trend = liquidity_average(frame).dropna()
        if not trend.empty:
            result["liquidity_trend"] = {
                "value": float(trend.iloc[-1]),
                "date": trend.index[-1].strftime("%Y-%m-%d"),
            }
    except (ImportError, OSError, ValueError, KeyError, TypeError, OverflowError):
        pass

    try:
        from data.fetchers.rbi_liquidity import read_rows as read_liquidity_operations
        rows = read_liquidity_operations()
        if rows:
            latest = rows[-1]
            result["liquidity_operations"] = {
                "date": latest["date"],
                "release_date": latest["release_date"],
                "source_url": latest["source_url"],
            }
    except (ImportError, OSError, ValueError, KeyError, TypeError):
        pass
    return result


@st.cache_data(ttl=600, show_spinner=False)
def _eh_india_observations() -> dict:
    """One read-only connection; existing generic readers set writable WAL PRAGMAs.

    No fetch or migration. Reserves use the canonical WSS CSV. Keep dates per series;
    never forward-fill a partly populated latest month. IIP uses its existing
    accepted-source loader, not the legacy monthly mirror.
    """
    import sqlite3
    from contextlib import closing
    result = {"monthly": [], "weekly": [], "iip": [], "fiscal": [],
              "real_policy": None, "equity": [], "consumer": {}, "sector_rotation": {}, "sector_valuations": []}
    result["monetary_market"] = _eh_monetary_market_snapshot()
    path = INDIA_DB
    if path.exists():
        try:
            from data.fetchers.india_source_archive import read_connection
            with closing(read_connection(path)) as conn:
                conn.row_factory = sqlite3.Row
                for key, table, period in (("monthly", "india_monthly", "month"),
                                           ("weekly", "india_weekly", "week_ending")):
                    result[key] = [dict(r) for r in conn.execute(
                        f"SELECT * FROM {table} ORDER BY {period} DESC LIMIT 24")][::-1]
        except sqlite3.Error:
            pass
        try:
            from data.fetchers.mospi_iip import load
            result["iip"] = load(path)
        except (OSError, ValueError, sqlite3.Error, KeyError):
            pass
    # External evidence uses the same canonical WSS history as the chart.
    # Never show legacy DBIE reserve values after a canonical source failure.
    result["weekly"] = []
    try:
        from charts.india_charts.india_external import load_forex
        reserves = load_forex(24)
        if reserves is not None:
            result["weekly"] = reserves.assign(
                week_ending=lambda frame: frame["week_ending"].dt.strftime("%Y-%m-%d")
            ).to_dict("records")
    except (OSError, ValueError, KeyError):
        pass
    try:
        import pandas as pd
        from charts.india_charts.india_monetary import latest_real_policy_metric
        monthly = pd.DataFrame(result["monthly"]).rename(columns={"month": "date"})
        result["real_policy"] = latest_real_policy_metric(monthly)
    except (OSError, ValueError, KeyError, sqlite3.Error):
        pass  # Existing missing-data convention: omit unavailable metrics.
    try:
        from data.processors.nse_indices import load_risk_appetite
        panel, risk_meta = load_risk_appetite()
        # Compare actual closes at the end of completed calendar months;
        # exclude the partial current month and retain each trading date.
        completed = panel[panel.index < pd.Timestamp(date.today().replace(day=1))]
        closes = completed.groupby(completed.index.to_period("M")).tail(1).tail(2)
        if len(closes) == 2 and closes.index[-1].to_period("M") - closes.index[0].to_period("M") == pd.offsets.MonthEnd(1):
            result["equity"] = closes.reset_index().assign(
                month=lambda df: df["date"].dt.strftime("%Y-%m-%d"),
                base_date=risk_meta["base_date"]).to_dict("records")
    except (OSError, ValueError, KeyError, AssertionError):
        pass
    try:
        # Reuse the displayed chart's recorded snapshot, with its own date.
        india_charts, _ = get_charts("india")
        rotation_chart = next((p for p in india_charts if "sector_rotation_12m_benchmark" in p.name), None)
        if rotation_chart:
            rotation = json.loads(rotation_chart.with_suffix(".json").read_text())
            if rotation["observation_date"] <= date.today().isoformat():
                result["sector_rotation"] = rotation
    except (OSError, ValueError, KeyError):
        pass
    try:
        from data.fetchers.nse_valuations.production import ROOT, load_chart_data
        status = json.loads((ROOT / "update_status.json").read_text())
        cutoff = date.fromisoformat(status["requested_cutoff"])
        if cutoff <= date.today():
            # Validate the stored edition at its recorded cutoff. This does
            # not refresh sources or claim that the snapshot is from today.
            result["sector_valuations"], _ = load_chart_data(as_of=cutoff)
    except (OSError, ValueError, KeyError):
        pass
    try:
        from data.processors.rbi_surveys import load_consumer_comparison
        comparison = load_consumer_comparison()
        if comparison["latest_date"] <= date.today().isoformat():
            result["consumer"] = comparison["series"]
    except (OSError, ValueError, KeyError):
        pass
    try:
        from charts.india_charts.india_mospi_activity import HEATMAP, validate_heatmap
        india_charts, _ = get_charts('india')
        if india_charts:
            matrix = json.loads((india_charts[0].parent / HEATMAP).read_text())
            validate_heatmap(matrix)
            result['industry_leaders'] = matrix.get('leaders', [])
    except (OSError, ValueError, KeyError):
        pass
    # Reuse the validated, offline fiscal loader. Cached here so workbook
    # processing happens once, not for each question or card.
    try:
        from generate_india import load_cag_tables
    except ImportError:
        return result
    try:
        actual, _, _ = load_cag_tables()
        result["fiscal"] = actual.to_dict("records")
    except (OSError, ValueError, KeyError):
        pass
    return result


def _eh_brief() -> dict:
    """Reuse the existing brief; an absent policy database must not be created."""
    import sqlite3
    if not _manager.DB_PATH.exists():
        return {}
    try:
        return _load_cycle_brief() or {}
    except (OSError, sqlite3.Error):
        return {}


def _eh_pair(rows: list[dict], key: str, period: str = "month") -> list[dict]:
    return [r for r in rows if _eh_number(r.get(key)) and str(r[period]) <= date.today().isoformat()][-2:]


def _eh_metric(rows: list[dict], key: str, label: str, unit: str = "%",
               period: str = "month") -> dict | None:
    pair = _eh_pair(rows, key, period)
    if not pair:
        return None
    row = pair[-1]
    return {"label": label, "value": row[key], "display": f"{row[key]:,.2f}{unit}",
            "period": row[period], "previous": pair[0][key] if len(pair) == 2 else None,
            "previous_period": pair[0][period] if len(pair) == 2 else None}


def _eh_result(state: str, evidence: str, metrics: list, context: str = "") -> dict:
    return {"state": state, "evidence": evidence,
            "metrics": [m for m in metrics if m], "context": context}


def _eh_direction(metrics: list[dict], up: str, down: str) -> str:
    """Only compare consecutive observations, and require two corroborating series.

    All available directions must agree; disagreement or a flat reading is
    Mixed. No averaging unrelated magnitudes or dramatic numeric cut-offs.
    """
    changes = []
    for metric in metrics:
        if not metric:
            continue
        if _eh_number(metric.get("change")):
            changes.append(metric["change"])
        elif metric.get("previous") is not None:
            changes.append(metric["value"] - metric["previous"])
    if len(changes) < 2:
        return "Awaiting data"
    return up if all(c > 0 for c in changes) else down if all(c < 0 for c in changes) else "Mixed"


def _eh_india_answers(obs: dict, brief: dict) -> list[dict]:
    rows = obs["monthly"]
    mfg = _eh_metric(rows, "india_mfg_pmi", "Manufacturing PMI", "")
    svc = _eh_metric(rows, "india_svc_pmi", "Services PMI", "")
    iip = _eh_metric(obs["iip"], "growth_rate", "IIP YoY")
    # PMI's published 50 boundary is meaningful; expansion is not a claim
    # that GDP is 'strong'. Use both surveys in the same observation month.
    state = "Awaiting data"
    if mfg and svc and mfg["period"] == svc["period"]:
        state = "Expanding" if min(mfg["value"], svc["value"]) > 50 else (
            "Contracting" if max(mfg["value"], svc["value"]) < 50 else "Mixed")
    if iip and ((state == "Expanding" and iip["value"] < 0) or (state == "Contracting" and iip["value"] > 0)):
        state = "Mixed"
    growth_evidence = "Awaiting manufacturing and services PMI for the same month."
    if mfg and svc:
        growth_evidence = f'Manufacturing PMI {mfg["value"]:.1f} and services PMI {svc["value"]:.1f}; 50 separates expansion from contraction.'
        if iip:
            growth_evidence += f' IIP growth was {iip["value"]:.1f}% YoY.'
    if len(obs.get('industry_leaders', [])) > 1:
        growth_evidence += ' Industry TTM compares total output in the latest 12 months with the preceding 12 months.'
    growth = _eh_result(state, growth_evidence, [mfg, svc, iip] + obs.get('industry_leaders', []))
    prices = [_eh_metric(rows, k, label) for k, label in (
        ("india_cpi_yoy", "Headline CPI YoY"), ("india_core_cpi_yoy", "Core CPI YoY"),
        ("india_food_cpi_yoy", "Food CPI YoY"))]
    prices = [m for m in prices if m]
    # Compare like observation months; 4% target and 2–6% context already
    # documented in the chart insights. Never treat a forecast as an actual.
    aligned = [m for m in prices if m["period"] == max((x["period"] for x in prices), default="")]
    state = _eh_direction(aligned, "Building", "Easing")
    headline = next((m for m in aligned if m["label"] == "Headline CPI YoY"), None)
    if headline and headline["value"] > 6:
        state = "Above tolerance"
    inflation_evidence = "Awaiting comparable headline, core and food inflation observations."
    if headline:
        inflation_evidence = f'Headline CPI {headline["value"]:.2f}% against the 4% target (2–6% band). '
        inflation_evidence += "; ".join(f'{m["label"].replace(" CPI YoY", "")} {m["value"] - m["previous"]:+.2f} pp'
                                         for m in aligned if m["previous"] is not None) + " vs prior observation."
    inflation = _eh_result(state, inflation_evidence, prices)
    action = brief.get("rate_action")
    state = {"hike": "Tightening", "cut": "Easing", "hold": "On hold"}.get(action, "Awaiting data")
    monetary_metrics = []
    repo = brief.get("repo_rate_pct")
    if _eh_number(repo):
        monetary_metrics.insert(0, {"label": "Repo rate", "value": repo, "display": f"{repo:.2f}%",
                                    "period": f"As of {brief.get('policy_cycle', '')}", "previous": None})
    market = obs.get("monetary_market", {})
    for key, label in (("wacr", "WACR − repo"), ("treps", "TREPS − repo")):
        reading = market.get(key, {})
        if _eh_number(reading.get("value")):
            period = datetime.strptime(reading["date"], "%Y-%m-%d").strftime("%d %b %Y")
            period += f" · repo {reading['repo_rate']:.2f}%"
            monetary_metrics.append({
                "label": label,
                "value": reading["value"],
                "display": f"{reading['value']:+.0f} bps".replace("-", "−"),
                "period": period,
                "previous": None,
            })
    trend = market.get("liquidity_trend", {})
    if _eh_number(trend.get("value")):
        amount = abs(trend["value"])
        direction = "injected" if trend["value"] > 0 else "absorbed" if trend["value"] < 0 else "balanced"
        period = datetime.strptime(trend["date"], "%Y-%m-%d").strftime("Weekdays through %d %b %Y")
        monetary_metrics.append({
            "label": "20-weekday RBI liquidity trend",
            "value": trend["value"],
            "display": f"₹{amount:.2f} lakh cr {direction}",
            "period": period,
            "previous": None,
        })
    action_text = {"hike": "raised", "cut": "cut", "hold": "held"}.get(action, "unavailable")
    evidence = f"Latest MPC: repo {action_text}."
    if _eh_number(repo):
        evidence += f" The policy repo rate is {repo:.2f}%."
    if market.get("wacr") and market.get("treps"):
        market_date = max(market["wacr"]["date"], market["treps"]["date"])
        market_repo = market["wacr"]["repo_rate"]
        evidence += (f" Latest WACR and TREPS readings are through "
                    f"{datetime.strptime(market_date, '%Y-%m-%d'):%d %b}; "
                    f"their spreads use the {market_repo:.2f}% repo rate then in force.")
    monetary = _eh_result(state, evidence, monetary_metrics)
    reserve = _eh_metric(obs["weekly"], "forex_reserves_usd_bn", "FX reserves", " bn USD", "week_ending")
    trade = _eh_metric(rows, "india_trade_deficit_usd_bn", "Trade deficit", " bn USD")
    external_state = "Awaiting data"
    if reserve and trade and reserve["previous"] is not None and trade["previous"] is not None:
        # A narrower positive merchandise deficit and higher reserves corroborate.
        r, t = reserve["value"] - reserve["previous"], trade["value"] - trade["previous"]
        external_state = "Strengthening" if r > 0 and t < 0 else "Weakening" if r < 0 and t > 0 else "Mixed"
    external_evidence = "Awaiting comparable reserve and merchandise-deficit observations; both are required."
    if reserve and trade and reserve["previous"] is not None and trade["previous"] is not None:
        external_evidence = (f'FX reserves {reserve["previous"]:.2f} → {reserve["value"]:.2f} bn USD; '
                             f'merchandise deficit {trade["previous"]:.2f} → {trade["value"]:.2f} bn USD. '
                             "Weekly reserves and monthly trade are compared separately.")
    external = _eh_result(external_state, external_evidence, [reserve, trade])
    # Compare fiscal years at the same month, not cumulative July vs June.
    # Deficit down AND capex share up corroborate improvement. Seasonal budget
    # execution is not assumed to follow a straight line through the year.
    fiscal_rows = obs.get("fiscal", [])
    fiscal_metrics, fiscal_state = [], "Awaiting data"
    fiscal_evidence = "Awaiting comparable same-month fiscal-year deficit and expenditure observations."
    if fiscal_rows:
        latest = fiscal_rows[-1]
        matched = [r for r in fiscal_rows if r["FY"] < latest["FY"] and
                   str(r["Month"]).split("-")[0] == str(latest["Month"]).split("-")[0]]
        values = (latest.get("Fiscal Deficit"), latest.get("Capital Expenditure"), latest.get("Revenue Expenditure"))
        if all(_eh_number(v) for v in values) and values[1] + values[2] > 0:
            deficit, capex, revenue = values
            share = capex / (capex + revenue) * 100
            context = f'FY{latest["FY"]} through {latest["Month"]}'
            fiscal_metrics = [
                {"label": "Fiscal deficit YTD", "display": f"{deficit / 100000:.2f} lakh crore INR", "period": context},
                {"label": "Capex / expenditure YTD", "display": f"{share:.1f}%", "period": context},
            ]
            fiscal_state = "Mixed"
            fiscal_evidence = "Deficit and capex share are available, but improvement requires a comparable prior fiscal year at the same month."
            if matched:
                prev = matched[-1]
                old = (prev.get("Fiscal Deficit"), prev.get("Capital Expenditure"), prev.get("Revenue Expenditure"))
                if all(_eh_number(v) for v in old) and old[1] + old[2] > 0:
                    old_share = old[1] / (old[1] + old[2]) * 100
                    fiscal_state = "Improving" if deficit < old[0] and share > old_share else (
                        "Deteriorating" if deficit > old[0] and share < old_share else "Mixed")
                    fiscal_evidence = f'Deficit {old[0] / 100000:.2f} → {deficit / 100000:.2f} lakh crore INR; capex share {old_share:.1f}% → {share:.1f}% vs FY{prev["FY"]} at the same month.'
    fiscal = _eh_result(fiscal_state, fiscal_evidence, fiscal_metrics)
    equity_metrics = [_eh_metric(obs.get("equity", []), key, label, "") for key, label in (
        ("nifty50_close", "NIFTY 50"), ("smallcap_close", "NIFTY Smallcap 250"))]
    equity_state = _eh_direction(equity_metrics, "Gaining ground", "Losing ground")
    equity_evidence = "Awaiting comparable closes for two consecutive completed months."
    if all(m and m["previous"] is not None for m in equity_metrics):
        equity_evidence = "; ".join(
            f'{m["label"]} {m["previous"]:,.2f} → {m["value"]:,.2f} '
            f'({(m["value"] / m["previous"] - 1) * 100:+.1f}%)' for m in equity_metrics[:1])
        equity_evidence += (f' between {equity_metrics[0]["previous_period"]} and '
                            f'{equity_metrics[0]["period"]}, the last matched closes of completed months. '
                            'Price indices exclude dividends.')
    # Trailing returns, sector leadership and valuations add context; their
    # different horizons do not vote in the monthly price-direction label.
    equity_metrics = equity_metrics[:1]
    rotation = obs.get("sector_rotation", {})
    benchmark = next((r for r in rotation.get("rows", []) if r.get("index") == "NIFTY 50"
                      and _eh_number(r.get("return_pct"))), None)
    if benchmark:
        equity_metrics.append({"label": "NIFTY 50 (TTM)", "display": f'{benchmark["return_pct"]:+.2f}%',
                               "period": f'{rotation.get("observation_date", "")} · trailing 12 months'})
    sectors = [r for r in rotation.get("rows", []) if r.get("index") != "NIFTY 50"
               and _eh_number(r.get("return_pct"))]
    if sectors:
        leader = max(sectors, key=lambda r: r["return_pct"])
        laggard = min(sectors, key=lambda r: r["return_pct"])
        period = f'{rotation.get("observation_date", "")} · trailing 12 months'
        for row, label in ((leader, "Leading sector"), (laggard, "Lagging sector")):
            equity_metrics.append({"label": f'{label} · {row["label"]}',
                                   "display": f'{row["return_pct"]:+.2f}%', "period": period})
        equity_evidence += (f' Over the trailing 12 months, '
                            f'{leader["label"]} led ({leader["return_pct"]:+.2f}%) and '
                            f'{laggard["label"]} lagged ({laggard["return_pct"]:+.2f}%) '
                            f'as of {rotation.get("observation_date", "")}.')
    valuations = [r for r in obs.get("sector_valuations", []) if r.get("index") != "Nifty 50"
                  and _eh_number(r.get("percentile")) and _eh_number(r.get("current_multiple"))]
    if valuations:
        high = max(valuations, key=lambda r: r["percentile"])
        low = min(valuations, key=lambda r: r["percentile"])
        for row, label in ((high, "Highest Valuation"), (low, "Lowest Valuation")):
            equity_metrics.append({"label": f'{label} · {row["label"]}',
                                   "display": f'{row["metric"]} {row["current_multiple"]:.2f}×',
                                   "period": f'{row["percentile"]:.1f} / 100 own-history percentile · {row["observation_date"]}'})
        equity_evidence += (f' {high["label"]} trades at {high["metric"]} {high["current_multiple"]:.2f}×; '
                            f'{low["label"]} at {low["metric"]} {low["current_multiple"]:.2f}×. '
                            'Valuation ranking uses each sector’s own-history percentile.')
    equity = _eh_result(equity_state, equity_evidence, equity_metrics)
    consumer_metrics = [_eh_metric(obs.get("consumer", {}).get(geography, []), key,
                                  f"{geography} {label}", "", "date")
                        for geography in ("Urban", "Rural")
                        for key, label in (("csi", "current confidence"), ("fei", "future expectations"))]
    consumer_state = _eh_direction(consumer_metrics, "Improving", "Weakening")
    consumer_evidence = "Awaiting aligned urban and rural current and future confidence readings."
    if all(m and m["previous"] is not None for m in consumer_metrics):
        consumer_evidence = "; ".join(
            f'{m["label"]} {m["previous"]:.1f} → {m["value"]:.1f}' for m in consumer_metrics)
        consumer_evidence += (f' from {consumer_metrics[0]["previous_period"]} to '
                              f'{consumer_metrics[0]["period"]}. 100 is neutral; these are survey indices.')
    else:
        consumer_state = "Awaiting data"
    consumer = _eh_result(consumer_state, consumer_evidence, consumer_metrics)
    return [growth, inflation, monetary, external, fiscal, equity, consumer]


def _eh_metric_strip(metrics: list[dict]) -> str:
    return '<div class="eh-metrics">' + ''.join(
        f'<div class="eh-metric">{_esc(m["label"])}<b>{_esc(m["display"])}</b>'
        f'<span>{_esc(m["period"])}</span></div>' for m in metrics) + '</div>'


def _eh_question_header(index: int, answer: dict) -> str:
    return (f'<div id="chart-{_anchor("india", _EH_ANCHORS[index])}-question"></div>'
            f'<section class="eh-question" id="{_anchor("india", _EH_ANCHORS[index])}">'
            f'<h2>{_esc(_EH_QUESTIONS[index])}</h2><div class="eh-state">{_esc(answer["state"])}</div>'
            f'<p class="eh-evidence">{_esc(answer["evidence"])}</p>'
            + _eh_metric_strip(answer["metrics"]) + '</section>')


def _eh_state_card(question: str, answer: dict, destination: str) -> str:
    return (f'<article class="eh-card"><div class="eh-card-title" role="heading" aria-level="3"><a href="{_esc(destination)}" target="_self">'
            f'{_esc(question)} <span class="eh-arrow" aria-hidden="true">↗</span></a></div>'
            f'<p class="eh-conclusion">{_esc((answer.get("conclusion") or "Comparable evidence is still being assembled."))}</p>'
            f'<p class="eh-evidence">{_esc(answer["evidence"])}</p>'
            f'<div class="eh-state">{_esc(answer["state"])}</div></article>')


def _eh_world_answer(snapshot: dict, key: str, up: str, down: str) -> dict:
    from data.processors.macro_cards import month_label
    metrics = []
    for row in snapshot.get("scoreboard", []):
        if row.get("country") not in ("US", "EA", "CN"):
            continue
        cell = row.get("cells", {}).get(key, {})
        if not _eh_number(cell.get("value")) or not cell.get('period'):
            continue
        try:
            age = (date.today() - date.fromisoformat(cell['period'][:7] + '-01')).days
        except ValueError:
            continue
        metrics.append(dict(label=row['label'], value=cell['value'], change=cell.get('change'),
                            period=cell['period'], usable=cell.get('status') == 'ok' and 0 <= age <= 75))
    aligned = len({m['period'][:7] for m in metrics}) == 1
    complete = (len(metrics) == 3 and aligned and all(m['usable'] for m in metrics)
                and all(_eh_number(m['change']) for m in metrics))
    state = _eh_direction(metrics, up, down) if complete else 'Awaiting data'
    growth = key == 'mfg_pmi'
    conclusions = ({up: 'PMI readings are rising in the three-economy sample.',
                    down: 'PMI readings are falling in the three-economy sample.',
                    'Mixed': 'Manufacturing survey momentum differs across the sample.'} if growth else
                   {up: 'Headline inflation rose across the sampled economies.',
                    down: 'Headline inflation eased across the sampled economies.',
                    'Mixed': 'Headline inflation directions differ across the sample.'})
    evidence = '; '.join(f"{m['label']} {m['value']:.1f}{'' if growth else '%'} ({month_label(m['period'])}" +
                         (f", {m['change']:+.1f} {'points' if growth else 'pp'} MoM" if _eh_number(m['change']) else ', change unavailable') +
                         (', older reading' if not m['usable'] else '') + ')' for m in metrics) + '.' if metrics else 'Comparable observations unavailable.'
    if growth:
        levels = [m['value'] for m in metrics]
        evidence += (' All are above 50, indicating month-on-month expansion.' if len(levels) == 3 and min(levels) > 50 else
                     ' Above 50 indicates expansion; below 50 indicates contraction, even when the reading rises.')
    result = _eh_result(state, evidence, metrics)
    result['conclusion'] = conclusions.get(state, 'Aligned, current readings are needed to assess momentum.')
    return result


def _eh_front_india(obs: dict) -> tuple[dict, dict]:
    """Hero commentary only; keep the detailed India answers unchanged."""
    mfg = _eh_metric(obs["monthly"], "india_mfg_pmi", "Manufacturing PMI", "")
    svc = _eh_metric(obs["monthly"], "india_svc_pmi", "Services PMI", "")
    iip = _eh_metric(obs["iip"], "growth_rate", "Industrial production")
    state = "Awaiting data"
    if mfg and svc and mfg["period"] == svc["period"]:
        state = "Expanding" if min(mfg["value"], svc["value"]) > 50 else (
            "Slowing" if max(mfg["value"], svc["value"]) < 50 else "Mixed")
        if iip and ((state == "Expanding" and iip["value"] < 0) or
                    (state == "Slowing" and iip["value"] > 0)):
            state = "Mixed"
    opening = {"Expanding": "India’s activity remains firm.", "Slowing": "India’s activity is subdued.",
               "Mixed": "India’s activity signals are mixed."}
    evidence = opening.get(state, "India’s activity trend is awaiting aligned data.")
    points = [f'{m["label"]} was {m["value"]:.1f}' for m in (mfg, svc) if m]
    if iip:
        points.append(f'industrial production grew {iip["value"]:.1f}% YoY' if iip["value"] >= 0
                      else f'industrial production fell {abs(iip["value"]):.1f}% YoY')
    if points:
        sentence = ", ".join(points[:-1]) + ", while " + points[-1] if len(points) > 1 else points[0]
        evidence += " " + sentence[0].upper() + sentence[1:] + "."
    activity = _eh_result(state, evidence, [mfg, svc, iip])

    prices = [m for key, label in (("india_cpi_yoy", "Headline CPI"),
              ("india_core_cpi_yoy", "core inflation"), ("india_food_cpi_yoy", "food inflation"))
              if (m := _eh_metric(obs["monthly"], key, label))]
    latest = max((m["period"] for m in prices), default="")
    aligned = [m for m in prices if m["period"] == latest]
    # Direction requires consecutive monthly observations from the same release.
    comparable = [m for m in aligned if m["previous_period"] and
                  (datetime.strptime(str(m["period"])[:7], "%Y-%m").year * 12 + datetime.strptime(str(m["period"])[:7], "%Y-%m").month -
                   datetime.strptime(str(m["previous_period"])[:7], "%Y-%m").year * 12 - datetime.strptime(str(m["previous_period"])[:7], "%Y-%m").month) == 1]
    state = _eh_direction(comparable, "Broadening", "Cooling")
    opening = {"Broadening": "India’s inflation measures rose from the prior month.",
               "Cooling": "India’s inflation pressures are cooling.",
               "Mixed": "India’s inflation trends are mixed."}
    evidence = opening.get(state, "India’s inflation trend is awaiting comparable data.")
    if aligned:
        evidence += " " + ", ".join(f'{m["label"]} was {m["value"]:.2f}%' for m in aligned) + "."
    return activity, _eh_result(state, evidence, aligned)


def _eh_front_stance(brief: dict) -> dict:
    score, previous = brief.get("composite_overall_score"), brief.get("previous_score")
    if not _eh_number(score):
        return _eh_result("Awaiting data", "No scored RBI policy meeting is available.", [])
    state = _stance_dir(score).title()
    opening = f'RBI communication is {state.lower()}.'
    tone = f'The Sentinel stands at {score:+.2f}'
    if _eh_number(previous):
        verb = "rose to" if score > previous else "fell to" if score < previous else "was unchanged at"
        tone = f'The Sentinel {verb} {score:+.2f} from {previous:+.2f}' if score != previous else f'The Sentinel was unchanged at {score:+.2f}'
        cycle = brief.get("previous_cycle")
        if cycle:
            tone += " on " + date.fromisoformat(cycle).strftime("%d %b %Y")
        else:
            tone += " at the prior meeting"
    repo, bps, action = brief.get("repo_rate_pct"), brief.get("rate_change_bps"), brief.get("rate_action")
    if action in ("hike", "cut"):
        tone += ", alongside a " + (f'{abs(bps):g} bp ' if _eh_number(bps) else "") + action
        if _eh_number(repo):
            tone += f' to {repo:.2f}%'
    elif action == "hold":
        tone += ", with repo held" + (f' at {repo:.2f}%' if _eh_number(repo) else " unchanged")
    stance = (brief.get("facts") or {}).get("stated_stance")
    if stance:
        tone += f' and a ‘{stance}’ stance'
    result = _eh_result(state, tone + ". Tone is separate from the rate decision.", [])
    result['conclusion'] = {'Hawkish': 'The policy message leans towards tighter conditions.',
                            'Dovish': 'The policy message leans towards easier conditions.',
                            'Neutral': 'The policy message has no strong directional tilt.'}.get(state, opening)
    cycle = brief.get('policy_cycle')
    if cycle:
        result['evidence'] = date.fromisoformat(cycle).strftime('%d %b %Y') + ': ' + result['evidence']
        result['observation_date'] = cycle
    from data.processors.macro_cards import dated_card
    return dated_card(result, date.today(), 120)


def _eh_front_page(charts: list[Path]) -> None:
    # Precomputed summaries keep source validation out of page rendering.
    # output/ is the local preview; workflows update the shared published artifact.
    richer = {}
    preview = PROJECT_ROOT / 'output/card_preview/macro_cards.json'
    published = PROJECT_ROOT / 'assets/macro_cards.json'
    artifact = preview if preview.exists() else published
    if artifact and artifact.exists():
        try:
            payload = json.loads(artifact.read_text())
            if payload.get('schema_version') == 1:
                richer = payload.get('cards', {})
        except (OSError, ValueError):
            pass
    from data.processors.macro_cards import dated_card
    for key, max_age, domain in [('risk', 14, 'markets'), ('commodities', 14, 'markets'), ('global_inflation', 100, 'world'),
                                 ('india_activity', 75, 'india'), ('india_inflation', 75, 'india')]:
        if key in richer:
            errors = payload.get('refresh_errors', {})
            richer[key] = dated_card(richer[key], date.today(), max_age, key in errors or domain in errors)
    brief = _eh_brief()
    if 'india_activity' in richer and 'india_inflation' in richer:
        activity, inflation = richer['india_activity'], richer['india_inflation']
    else:
        from data.processors.macro_cards import answer
        activity = answer('Awaiting data', 'Validated PMI, industrial production and manufacturing breadth are unavailable.')
        inflation = answer('Awaiting data', 'Validated CPI contributions and matched item observations are unavailable.')
    # Same direction labels as the existing Sentinel, with no new scoring/LLM call.
    stance = _eh_front_stance(brief)
    from data.processors.macro_cards import answer
    risk = answer('Awaiting data', 'Validated three-month equity, credit and volatility evidence is unavailable.',
                  conclusion='The cross-asset assessment needs comparable observations.')
    cards = [
        ("Are global markets risk-on or risk-off?", richer.get('risk', risk), "#" + _anchor("weekly", "Cross-Asset Signals")),
        ("Are commodity gains broadening or staying concentrated?", richer.get('commodities', answer('Awaiting data', 'Validated commodity breadth and price observations are unavailable.')), "#" + _anchor("weekly", "Commodities")),
        ("Are global inflation pressures building or easing?", richer.get('global_inflation', answer('Awaiting data', 'Validated headline and core country comparisons are unavailable.')), "/world#global-inflation-breadth"),
        (_EH_QUESTIONS[0], richer.get('india_activity', activity), "/india?chart=" + _anchor("india", _EH_ANCHORS[0]) + "-question"),
        ("Are India’s inflation pressures broadening or cooling?", richer.get('india_inflation', inflation), "/india?chart=" + _anchor("india", _EH_ANCHORS[1]) + "-question"),
        ("How hawkish is the RBI?", stance, "/rbi-sentinel"),
    ]
    st.markdown(
        _EH_STYLE + '<section class="eh-front" aria-labelledby="eh-front-title"><div class="nh-head">'
        '<div class="nh-title" id="eh-front-title" role="heading" aria-level="2">Macro Picture at a glance</div></div>'
        '<div class="eh-cards">' + ''.join(_eh_state_card(*card) for card in cards) + '</div></section>',
        unsafe_allow_html=True,
    )


# ── Weekly Markets page ────────────────────────────────────────────────────

def _load_market_matrix(edition: Path) -> dict | None:
    """Read only the displayed edition; never search a different folder."""
    try:
        payload = json.loads((edition / 'market_matrix.json').read_text())
        if payload['schema_version'] != 2 or payload['as_of'] != edition.name:
            return None
        for group in payload['groups']:
            for row in group['rows']:
                if (row['latest_date'] > payload['as_of'] or
                    row['return_method'] not in ('dividend-adjusted investable total return',
                                                 'official total-return index', 'direct price return') or
                    not math.isfinite(row['latest_level']) or row['latest_level'] <= 0):
                    return None
                for field in ('source', 'source_url', 'instrument_or_index', 'ticker_or_series', 'currency'):
                    if not row.get(field):
                        return None
        return payload
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _market_matrix_html(payload: dict) -> str:
    """Presentation only: scoped CSS, escaped text, inline SVG; no chart loader."""
    import math
    from charts.style import EconStyle
    positive, negative = (EconStyle.CATEGORICAL_COLORS[i] for i in (0, 7))
    def cell_style(value):
        # Same restrained palette as India equities, on the existing column scale.
        strength = 0 if value is None else min(1, abs(value) / 20)
        intensity = 1 if strength == 1 else .14 * strength ** 2
        ink = (62, 107, 134) if value is not None and value > 0 else (139, 64, 87)
        rgb = tuple(round(255 + (channel - 255) * intensity) for channel in ink)
        bg = '#{:02x}{:02x}{:02x}'.format(*rgb)
        return bg, '#ffffff' if intensity == 1 else '#30393d', '600' if intensity == 1 else '400'
    columns = ('1W', '1M', 'YTD', '1Y', '3Y', '5Y', 'Off high')
    rows = [r for g in payload['groups'] for r in g['rows']]
    esc = lambda value: html.escape(str(value), quote=True).replace('$', '&#36;')
    def pct(value):
        if value is None or not math.isfinite(value):
            return '—'
        rounded = round(value, 1)
        return ('+' if rounded > 0 else '−' if rounded < 0 else '') + f'{abs(rounded):.1f}%'
    def value(row, col):
        return row['off_high'] if col == 'Off high' else row['returns'].get(col)
    scales = {}
    for col in columns:
        magnitudes = sorted(abs(value(r, col)) for r in rows if value(r, col) is not None)
        scales[col] = max(.5, magnitudes[min(len(magnitudes)-1, int((len(magnitudes)-1)*.8))]) if magnitudes else 1
    def spark(row):
        vals = [p['value'] for p in row['sparkline']]
        if not vals:
            return '—'
        low, high = min(vals), max(vals)
        points = [(3 + i*114/max(1,len(vals)-1), 29-(v-low)*24/(high-low or 1)) for i,v in enumerate(vals)]
        path = ' '.join(f'{x:.2f},{y:.2f}' for x,y in points)
        colour = {'uptrend':positive,'downtrend':negative}.get(row['trend_state'], '#91969e')
        tooltip = esc(f"{row['label']}: {row['trend_state']}; month-end {row['latest_month_end']}; distance from 10-month average {pct(row['distance_from_sma_pct'])}")
        x,y = points[-1]
        return f'<svg class="mmatrix-spark" viewBox="0 0 120 34" role="img" aria-label="{tooltip}"><title>{tooltip}</title><polyline points="{path}" fill="none" stroke="#505b64" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/><circle cx="{x:.2f}" cy="{y:.2f}" r="3" fill="{colour}"/></svg>'
    summary = payload['summary']
    sentence = f"{summary['uptrend_count']} of {summary['valid_markets']} markets are above their 10-month trend."
    if summary['best_1y'] and summary['worst_1y']:
        best,worst = summary['best_1y'],summary['worst_1y']
        sentence += f" Over one year, {best['label']} led at {pct(best['return_pct'])}, while {worst['label']} was weakest at {pct(worst['return_pct'])}."
    else:
        sentence += ' Too few markets have valid one-year history to compare leaders and laggards.'
    breadth = summary.get('breadth', [])
    if breadth:
        sentence += ' ' + ', while '.join(
            f"{b['uptrend_count']} of {b['valid_markets']} {b['label'].lower()} markets are above trend"
            for b in breadth) + '.'
    css = '''<style>
.mmatrix{color:#28251f;padding:0;margin:24px 0 32px;box-sizing:border-box;width:100%;max-width:100%;min-width:0;font-family:Inter,sans-serif}
.mmatrix .mmatrix-head{font-family:Newsreader,Georgia,serif;font-size:28px;line-height:1.2;color:#28251f;margin:0 0 16px;font-weight:600}
.mmatrix .mmatrix-lede{font-family:Inter,sans-serif;font-size:14px;line-height:1.6;margin:0 0 16px;color:#28251f;font-weight:500}
.mmatrix .mmatrix-method{font-family:Inter,sans-serif;font-size:12px;color:#68645d;line-height:1.6;margin:0 0 16px}
.mmatrix .mmatrix-scroll{overflow-x:auto;max-width:100%;overscroll-behavior-x:contain;scrollbar-color:#aaa296 #f4f4f1}
.mmatrix .mmatrix-scroll:focus-visible{outline:2px solid #0a1f3d;outline-offset:2px}
.mmatrix .mmatrix-table{table-layout:fixed;border:1.5px solid #87918f;border-collapse:separate;border-spacing:0;background:#ffffff;width:100%;min-width:970px;font-size:12px;font-family:Inter,sans-serif;font-variant-numeric:tabular-nums}
.mmatrix .mmatrix-market-col{width:218px}
.mmatrix .mmatrix-spark-col{width:120px}
.mmatrix .mmatrix-table th,.mmatrix .mmatrix-table td{padding:11px 10px;border:0;border-bottom:1px solid #edf0ee;white-space:nowrap;text-align:right;line-height:1.4}
.mmatrix .mmatrix-table thead th{color:#ffffff;background:#3d4549;font-size:12px;font-weight:600;padding-top:14px;padding-bottom:14px;border-bottom:1px solid #3d4549}
.mmatrix .mmatrix-table thead .mmatrix-name{color:#ffffff;background:#3d4549;font-size:12px;font-weight:600}
.mmatrix .mmatrix-table .mmatrix-name{position:sticky;left:0;z-index:1;background:#ffffff;text-align:left;white-space:normal;font-size:13px;font-weight:500;color:#172331}
.mmatrix .mmatrix-table .mmatrix-group{text-align:left;color:#394247;letter-spacing:.065em;font-size:11px;padding-top:11px;padding-bottom:10px;border-top:1px solid #d4dbd5;border-bottom:1px solid #dce2dc;border-left:3px solid #87948a;font-weight:700;background:#e7eae5}
.mmatrix .mmatrix-table .mmatrix-group-rest{background:#e7eae5;border-top:1px solid #d4dbd5;border-bottom:1px solid #dce2dc}
.mmatrix .mmatrix-group-label{position:sticky;left:0;display:block;width:max-content;max-width:200px}
.mmatrix .mmatrix-spark{width:104px;min-width:104px;height:30px;display:block}
.mmatrix .mmatrix-table .mmatrix-cell{color:#30393d;min-width:62px;font-weight:400}
.mmatrix .mmatrix-row>td:nth-child(3),.mmatrix .mmatrix-row>td:nth-child(7),.mmatrix .mmatrix-row>td:nth-child(9){padding-left:13px}
.mmatrix .mmatrix-row>td:nth-child(9){border-left:1px solid #eef0ed}
.mmatrix .mmatrix-table thead th:nth-child(3),.mmatrix .mmatrix-table thead th:nth-child(7),.mmatrix .mmatrix-table thead th:nth-child(9){padding-left:13px}
.mmatrix .mmatrix-details{font-family:Inter,sans-serif;font-size:11px;color:#68645d;margin-top:16px;line-height:1.7}
.mmatrix .mmatrix-details summary{cursor:pointer;color:#172331;font-weight:500}
.mmatrix .mmatrix-details a{color:#0a1f3d;text-decoration:underline}
.mmatrix .mmatrix-details .mmatrix-sources{padding-left:18px;margin:10px 0}
.mmatrix .mmatrix-note{font-family:Inter,sans-serif;font-size:11px;color:#68645d;line-height:1.6;margin-top:12px}
@media(max-width:700px){.mmatrix .mmatrix-head{font-size:24px}.mmatrix .mmatrix-market-col{width:170px}.mmatrix .mmatrix-spark-col{width:110px}}
</style>'''
    out = [css, '<section class="mmatrix" aria-label="Cross-Asset Market Performance Matrix">',
           '<h2 class="mmatrix-head">Cross-Asset Market Performance Matrix</h2>',
           f'<p class="mmatrix-lede">{esc(sentence)}</p>',
           f'<p class="mmatrix-method">Returns through {esc(_fmt_day(date.fromisoformat(payload["as_of"])))}. Returns use total-return indices or dividend-adjusted investable proxies where available; non-income assets use underlying price returns. 3Y and 5Y are annualised. All returns in USD; no currency conversion.</p>',
           '<div class="mmatrix-scroll" tabindex="0" role="region" aria-label="Market returns; scroll horizontally for all horizons"><table class="mmatrix-table"><colgroup><col class="mmatrix-market-col"><col class="mmatrix-spark-col"><col span="7"></colgroup><thead><tr><th class="mmatrix-name" scope="col">Market</th><th scope="col">52 weeks</th>']
    out.extend(f'<th scope="col" title="{esc(c + (" annualised" if c in ("3Y","5Y") else ""))}">{esc(c)}</th>' for c in columns)
    out.append('</tr></thead><tbody>')
    for group in payload['groups']:
        out.append(f'<tr><th class="mmatrix-group" colspan="2" scope="rowgroup"><span class="mmatrix-group-label">{esc(group["label"].upper())}</span></th><td class="mmatrix-group-rest" colspan="7"></td></tr>')
        for row in group['rows']:
            metadata = f"{row['label']}; underlying: {row['instrument_or_index']} ({row['ticker_or_series']}); source: {row['source']}; method: {row['return_method']}; {row['methodology_note']}; currency: {row['currency']}; latest observation: {row['latest_date']}"
            out.append(f'<tr class="mmatrix-row"><th class="mmatrix-name" scope="row" title="{esc(metadata)}" aria-label="{esc(metadata)}">{esc(row["label"])}</th><td>{spark(row)}</td>')
            for col in columns:
                v = value(row,col)
                intensity = min(1,abs(v)/scales[col]) if v is not None else 0
                # Preserve the matrix's existing per-column relative intensity.
                colour_value = None if v is None else (20*intensity if v > 0 else -20*intensity) if abs(v)>=.05 else 0
                bg, foreground, weight = cell_style(colour_value)
                tip = f"Peak: {row['high_date']}; history since {row['history_start']}" if col=='Off high' else f"As of {row['latest_date']}; anchor {row['anchor_dates'].get(col) or 'unavailable'}" + ('; annualised CAGR' if col in ('3Y','5Y') else '')
                out.append(f'<td class="mmatrix-cell" style="background:{bg};color:{foreground};font-weight:{weight}" title="{esc(tip)}">{pct(v)}</td>')
            out.append('</tr>')
    out.append('</tbody></table></div>')
    missing = summary['valid_markets']-summary['trend_valid_count']
    if missing:
        out.append(f'<p class="mmatrix-note">{missing} markets have insufficient completed-month history for the trend rule.</p>')
    if payload['left_out']:
        out.append('<p class="mmatrix-note">Left out: ' + '; '.join(esc(f"{r['label']} ({r['ticker_or_series']}): {r['reason']}") for r in payload['left_out']) + '.</p>')
    out.append('<details class="mmatrix-details"><summary>How this is measured</summary><p>' + ' '.join(esc(v) for v in payload['methodology'].values()) + '</p><ul class="mmatrix-sources">')
    for row in rows:
        url = row['source_url']
        source_label = esc(row['source'])
        if url.startswith(('https://', 'http://')):
            source_label = f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{source_label}</a>'
        out.append(f'<li>{esc(row["label"])} — {esc(row["instrument_or_index"])}; {source_label}; {esc(row["return_method"])} ({esc(row["currency"])}). {esc(row["methodology_note"])}</li>')
    out.append('</ul></details></section>')
    return ''.join(out)


def page_weekly() -> None:
    charts, date_label = get_charts("weekly")

    if not charts:
        st.warning(
            "No weekly charts found. Run **generate_weekly.py** locally "
            "or trigger the Weekly Markets workflow on GitHub Actions."
        )
    else:
        weekly_cfg = _fresh_config(_weekly_settings)
        summary, charts = _pop_summary(charts, [weekly_cfg.SUMMARY_CHART, "00_"])
        # Sections and their chart order live in config/weekly_settings.py.
        sections, unlisted = group_charts(charts, weekly_cfg.WEEKLY_SECTIONS)

        news = _load_news(charts)
        headlines = _headlines_html(news) if news else None

        st.markdown(
            _page_header_html(
                "The Week in Markets",
                "Weekly moves and the trends behind equities, bonds, currencies, commodities "
                "and crypto across the major markets.",
                "Last updated", _fmt_day(datetime.strptime(date_label, "%Y-%m-%d").date()),
                nav=([("Top Headlines", "nh-title")] if headlines else [])
                    + [(title, _anchor("weekly", title)) for title, _ in sections],
            ),
            unsafe_allow_html=True,
        )

        _eh_front_page(charts)

        if summary:
            _render_capped(summary, CAP_TABLE + "-weekly-snapshot-card")

        matrix = _load_market_matrix(charts[0].parent)
        if matrix:
            st.markdown(_market_matrix_html(matrix), unsafe_allow_html=True)
        else:
            st.caption("Market performance matrix unavailable for this Weekly edition.")

        # The week in headlines, when this edition has them.
        if headlines:
            st.markdown(headlines, unsafe_allow_html=True)

        for title, section_charts in sections:
            _section(title, anchor=_anchor("weekly", title))
            _render_grid(section_charts, center_odd=True)

        # A chart the generator writes but the config does not list yet.
        if unlisted:
            _section("Other")
            _render_grid(unlisted, center_odd=True)


# ── World page ─────────────────────────────────────────────────────────────

def page_world() -> None:
    charts, date_label = get_charts("macro")
    snapshot = _load_world_snapshot(charts)

    if not charts or snapshot is None:
        st.warning(
            "No World data found. Run **generate_macro.py** locally "
            "or trigger the World workflow on GitHub Actions."
        )
    else:
        # Partition once so jump links follow exactly the sections this edition renders.
        cycle, charts = _pop_summary(charts, ["rate_cycle"])
        world_sections = (
            ("Global Inflation Breadth", ("global_inflation_breadth",)),
            ("United States", ("inflation", "labour", "balance_sheet", "banking_liquidity", "cfnai", "nfci")),
            ("Europe", ("euro_area_ciss", "europe_sector_rotation")),
            ("US Equity Valuations", ("macro_cape", "equity_risk_premium")),
            ("Global Government Bond Yields", ("global_yields",)),
            ("Country and Supply Chain Risks", ("country_erp", "regional_erp", "ratings_vs_markets", "supply_chain_pressure")),
            ("Emerging Markets", ("macro_em_",)),
            ("Global Growth", ("oecd_cli",)),
        )
        section_charts = {}
        for title, keywords in world_sections:
            section_charts[title] = [c for c in charts if any(k in c.name for k in keywords)]
            charts = [c for c in charts if c not in section_charts[title]]
        nav_labels = {
            "Global Inflation Breadth": "Inflation",
            "Country and Supply Chain Risks": "Country Risks",
            "Global Government Bond Yields": "Bond Yields",
        }
        nav = [("Policy rates", _anchor("world", "Global Rate Cycle"))]
        nav += [(nav_labels.get(title, title), _anchor("world", title))
                for title, _ in world_sections if section_charts[title]]
        if charts:
            nav.append(("Other", _anchor("world", "Other")))
        _as_of = datetime.strptime(snapshot["generated_at"], "%Y-%m-%d %H:%M")
        st.markdown(
            _page_header_html(
                "The World Economy",
                "Central banks, growth and inflation, equity valuations and country risk "
                "across the world&rsquo;s major economies.",
                "Data as of", _fmt_day(_as_of.date()),
                nav=nav,
            ),
            unsafe_allow_html=True,
        )
        if snapshot.get("problems"):
            st.warning(
                "This snapshot was built with source problems, so some figures may be missing:\n\n"
                + "\n".join(f"- {p}" for p in snapshot["problems"])
            )
        world_brief = _load_cycle_brief()

        # 1. Central banks
        st.markdown(f'<p class="w-eyebrow" id="{_anchor("world", "Central Banks")}">Central banks</p>', unsafe_allow_html=True)
        st.markdown(_central_bank_strip_html(snapshot, world_brief), unsafe_allow_html=True)
        # Rates are refreshed on weekdays (rates.yml) between the Saturday runs.
        if snapshot.get("rates_updated_at", "") > snapshot["generated_at"]:
            _rates_at = datetime.strptime(snapshot["rates_updated_at"], "%Y-%m-%d %H:%M")
            st.markdown(f'<p class="w-foot">Rates updated {_fmt_day(_rates_at.date())}, {_rates_at:%H:%M} UTC.</p>',
                        unsafe_allow_html=True)

        # 2. Global rate cycle and calendar
        col_cycle, col_cal = st.columns([3, 2], gap="large")
        with col_cycle:
            st.markdown(f'<p class="w-eyebrow is-ruled" id="{_anchor("world", "Global Rate Cycle")}">The global rate cycle</p>', unsafe_allow_html=True)
            rate_data = snapshot.get("rate_cycle")
            if rate_data and rate_data.get("hikes"):
                from charts.world_charts.world_rate_cycle_dashboard import chart, latest_summary, frames, legend_html
                _chart_anchor(cycle or Path("10_macro_rate_cycle.png"))
                weighted = st.toggle("GDP weighted", value=False, key="world-rate-cycle-weighted",
                                     disabled=not bool(rate_data.get("weighted")))
                st.caption("GDP (PPP)-weighted monthly rate moves · basis points" if weighted
                           else "Central banks hiking or cutting each month · unweighted counts")
                st.markdown(legend_html(weighted), unsafe_allow_html=True)
                st.altair_chart(chart(rate_data, weighted), use_container_width=True, theme=None)
                st.markdown("**" + latest_summary(rate_data, weighted) + "**")
                _, _, partial = frames(rate_data, weighted)
                source = f"Source: BIS policy rates · BIS data through {rate_data['bis_through']}"
                if rate_data.get("extended"):
                    source += " · latest moves supplemented by central bank announcements"
                if weighted:
                    w = rate_data["weighted"]
                    source += f" · World Bank GDP (latest {w['gdp_year']}) · monthly moves capped at {w['cap_bp']} bp"
                if partial:
                    source += ". Dashed guide marks the latest month's faded bars; this incomplete month is excluded from the six-month averages."
                st.caption(source)
                _cycle_insight = get_insight("10_macro_rate_cycle.png")
                if _cycle_insight:
                    with st.expander("Chart insights"):
                        st.markdown(_cycle_insight)
            else:
                st.info("Monthly rate-cycle data are unavailable for this edition.")
        with col_cal:
            st.markdown(f'<p class="w-eyebrow is-ruled" id="{_anchor("world", "Coming Up")}">Coming up &middot; next five weeks</p>', unsafe_allow_html=True)
            st.markdown(_calendar_html(snapshot, world_brief), unsafe_allow_html=True)

        # 3. Scoreboard
        _section("Six Economies at a Glance", anchor=_anchor("world", "Six Economies at a Glance"))
        st.markdown(_scoreboard_html(snapshot), unsafe_allow_html=True)
        st.markdown(
            '<p class="w-foot">Change beside each figure is vs the previous month (10-year: vs a month earlier). '
            'Green = better, red = worse: rising inflation or unemployment is red, a stronger currency against '
            'the dollar is green. The US currency cell is the dollar index itself. Euro area 10-year = German Bund.</p>',
            unsafe_allow_html=True,
        )

        # Global small multiples use the full page width. Remove them before
        # the US keyword match, which also contains "inflation".
        global_inflation = section_charts["Global Inflation Breadth"]
        if global_inflation:
            st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
            st.markdown('<div class="chart-anchor" id="global-inflation-breadth"></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="chart-anchor" id="{_anchor("world", "Global Inflation Breadth")}"></div>', unsafe_allow_html=True)
            for chart_path in global_inflation:
                _render_global_inflation(chart_path, snapshot)

        # 4. United States
        us_charts = section_charts["United States"]
        if us_charts:
            _section("United States", anchor=_anchor("world", "United States"))
            _render_grid(us_charts, center_odd=True)

        europe_charts = section_charts["Europe"]
        if europe_charts:
            _section("Europe", anchor=_anchor("world", "Europe"))
            _render_grid(europe_charts)

        # 5. US equity valuations
        valuations = section_charts["US Equity Valuations"]
        if valuations:
            _section("US Equity Valuations", anchor=_anchor("world", "US Equity Valuations"))
            _render_grid(valuations, center_odd=True)

        yields = section_charts["Global Government Bond Yields"]
        if yields:
            st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)
            st.markdown(f'<div id="{_anchor("world", "Global Government Bond Yields")}"></div>', unsafe_allow_html=True)
            for chart_path in yields:
                _render_global_yields(chart_path, snapshot)

        # 5b. Country risk (Damodaran's country and regional equity risk premiums)
        country_risk = section_charts["Country and Supply Chain Risks"]
        if country_risk:
            _section("Country and Supply Chain Risks", anchor=_anchor("world", "Country and Supply Chain Risks"))
            disagreements = [c for c in country_risk if "ratings_vs_markets" in c.name]
            supply_chain = [c for c in country_risk if "supply_chain_pressure" in c.name]
            _render_grid([c for c in country_risk if c not in disagreements + supply_chain], center_odd=True)
            if disagreements and supply_chain:
                left, right = st.columns(2, gap="large")
                with left:
                    for chart_path in disagreements:
                        _render_chart(chart_path)
                with right:
                    for chart_path in supply_chain:
                        _render_chart(chart_path)
            else:
                _render_grid(disagreements, center_odd=True)
                for chart_path in supply_chain:
                    _render_chart(chart_path)

        # 6. Emerging markets
        em = section_charts["Emerging Markets"]
        if em:
            _section("Emerging Markets", anchor=_anchor("world", "Emerging Markets"))
            _render_grid(em, center_odd=True)

        # 7. Global growth: one wide ranked chart of every OECD leading indicator
        growth = section_charts["Global Growth"]
        if growth:
            _section("Global Growth", anchor=_anchor("world", "Global Growth"))
            for chart_path in growth:
                _render_wide(chart_path)

        # Catch-all
        if charts:
            _section("Other", anchor=_anchor("world", "Other"))
            _render_grid(charts)


def _iip_heatmap_html(data: dict) -> str:
    """Render prepared labels/colours only; economic calculations live in generation."""
    from html import escape
    esc = lambda value: escape(str(value), quote=True)
    heads = ''.join(f'<th scope="col">{esc(m["label"])}</th>' for m in data['months'])
    rows = []
    for row in data['rows']:
        cells = []
        for cell in row['cells']:
            if not all(re.fullmatch(r'#[0-9a-fA-F]{6}', cell[k]) for k in ('background', 'foreground')):
                raise ValueError('Invalid heatmap colour')
            tooltip = (f'{row["industry"]} · {cell["month"]} · {cell["label"]}% YoY · '
                       f'{cell["status"]} · Released {cell["release_date"]}')
            cells.append(f'<td style="background:{cell["background"]};color:{cell["foreground"]}" '
                         f'title="{esc(tooltip)}">{esc(cell["label"])}</td>')
        rows.append(f'<tr><th scope="row" title="{esc(row["industry"])}">'
                    f'<span class="iip-nic">{esc(row["nic_code"])}</span> '
                    f'{esc(row["display_name"])}</th>{"".join(cells)}</tr>')
    return ('<style>'
            '.iip-block{max-width:100%;min-width:0;margin:24px 0 32px;font-family:Inter,sans-serif;}'
            '.iip-block h3{font-family:Newsreader,Georgia,serif;font-size:28px;line-height:1.2;font-weight:600;color:#28251f;margin:0 0 16px;}'
            '.iip-block p{font-size:14px;line-height:1.6;color:#28251f;margin:0 0 16px;}'
            '.iip-scroll{display:block;overflow-x:auto;max-width:100%;overscroll-behavior-x:contain;'
            '}'
            '.iip-scroll table{border:1.5px solid #28251f;border-collapse:separate;border-spacing:2px;table-layout:fixed;'
            'width:max-content;min-width:100%;font-size:12px;font-variant-numeric:tabular-nums;}'
            '.iip-scroll th,.iip-scroll td{padding:8px 7px;text-align:center;min-width:59px;}'
            '.iip-scroll thead th{font-weight:700;white-space:nowrap;background:#28251f;color:#ffffff;}'
            '.iip-scroll tr>th:first-child{position:sticky;left:0;z-index:1;text-align:left;'
            'width:260px;min-width:260px;max-width:260px;white-space:normal;'
            'background:#f4f4f1;color:#292d30;font-weight:500;line-height:1.35;}'
            '.iip-scroll thead tr>th:first-child{background:#28251f;color:#ffffff;font-weight:700;}'
            '.iip-nic{color:#747a7d;font-size:10px;}'
            '.iip-method{color:#737a7e;font-size:12px!important;}'
            '@media(max-width:600px){.iip-block h3{font-size:24px;}'
            '.iip-scroll tr>th:first-child{width:170px;min-width:170px;max-width:170px;}}'
            '</style>'
            '<section class="iip-block" id="chart-india-iip-industry-heatmap">'
            f'<h3>{esc(data["title"])}</h3><p>{esc(data["description"])}</p>'
            f'<p><strong>{esc(data["breadth"]["sentence"])}</strong></p>'
            '<div class="iip-scroll" tabindex="0" role="region" aria-label="Manufacturing industry growth; scroll months horizontally">'
            '<table aria-label="Manufacturing output growth, percent year on year">'
            f'<thead><tr><th scope="col">Manufacturing industry · NIC</th>{heads}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>'
            f'<p class="iip-method">Source: <a href="{esc(data["source_url"])}" target="_blank" rel="noopener">'
            f'MoSPI monthly IIP annexure</a> · Released {esc(data["release_date"])}</p></section>')


def _render_iip_industry_heatmap(folder: Path) -> None:
    path = folder / 'india_iip_industry_heatmap.json'
    if path.exists():
        try:
            data = json.loads(path.read_text())
            if data['schema_version'] != 1 or len(data['rows']) != 23:
                raise ValueError('Invalid heatmap schema')
            st.markdown(_iip_heatmap_html(data), unsafe_allow_html=True)
        except (ValueError, KeyError, TypeError, OSError):
            st.warning('IIP industry breadth is unavailable: the current edition artifact failed validation.')


def _render_india_equity_matrix(folder: Path) -> None:
    """Read the displayed edition only; never fetch market data in the app."""
    from config.india_equity_matrix import ARTIFACT
    from charts.india_charts.india_equity_matrix import render_html
    try:
        payload = json.loads((folder / ARTIFACT).read_text())
        if payload['requested_as_of'][:7] != folder.name:
            raise ValueError('India equity matrix belongs to another edition')
        st.markdown(render_html(payload), unsafe_allow_html=True)
    except (ValueError, KeyError, TypeError, OSError, OverflowError):
        st.caption('India equity matrix unavailable for this edition: validated official NSE TRI data is required.')


def _render_cpi_items(folder: Path) -> None:
    from html import escape
    from data.processors import cpi_items
    # Streamlit can rerun app.py after a pull while retaining imported modules
    # from the previous release. Refresh this dependency before using its new API.
    if not hasattr(cpi_items, 'DISPLAY_NAME') or not hasattr(cpi_items, 'load_display'):
        from importlib import reload
        cpi_items = reload(cpi_items)
    NAME = cpi_items.DISPLAY_NAME
    path = folder / (NAME + '.json')
    if not path.exists():
        st.caption('CPI item price pressures are unavailable: a validated official item snapshot is required.')
        return
    try:
        data, panels = cpi_items.load_display(folder)
        st.markdown('<style>.cpi-items-heading{margin:24px 0 8px;font-family:Newsreader,Georgia,serif;'
                    'font-size:28px;line-height:1.2;font-weight:600;color:#28251f;'
                    'text-decoration:none;}'
                    '.cpi-items-copy{font-family:Inter,sans-serif;font-size:14px;line-height:1.6;'
                    'color:#28251f;margin:0 0 16px;}'
                    '.cpi-mobile-note{display:none;}'
                    '@media(max-width:600px){.cpi-items-heading{font-size:24px;}'
                    '.cpi-mobile-note{display:block;font-size:12px;color:#737a7e;}'
                    '.st-key-cpi-item-panels [data-testid=stImage]{overflow-x:auto;display:block;max-width:100%;}'
                    '.st-key-cpi-item-panels img{min-width:680px;width:680px!important;max-width:none!important;}}'
                    '</style>'
                    f'<h3 class="cpi-items-heading" id="chart-india-cpi-items">{escape(data["title"])}</h3>'
                    f'<p class="cpi-items-copy">{escape(data["subtitle"])}</p>'
                    f'<p class="cpi-items-copy"><strong>{escape(data["summary"])}</strong></p>',
                    unsafe_allow_html=True)
        st.markdown('<p class="cpi-mobile-note">Scroll each panel horizontally to read all labels and values.</p>',
                    unsafe_allow_html=True)
        with st.container(key='cpi-item-panels'):
            for column, panel in zip(st.columns(2, gap='large'), panels):
                with column:
                    st.image(str(panel), use_container_width=True)
        st.caption(data['source_line'])
    except (ValueError, OSError, KeyError, TypeError):
        st.warning('CPI item price pressures are unavailable: official snapshot validation failed.')


# ── India page ─────────────────────────────────────────────────────────────

def page_india() -> None:
    charts, date_label = get_charts("india")
    # Hide retired charts from existing editions as well as future runs.
    charts = [c for c in charts if "india_nifty_it_trend" not in c.name and "india_cpi_items" not in c.name]

    if not charts:
        st.warning(
            "No India charts found. Run **generate_india.py** locally "
            "or trigger the India Dashboard workflow on GitHub Actions."
        )
    else:
        st.markdown(
            _page_header_html(
                "The Indian Economy",
                "Growth, equity markets, inflation, consumer confidence, external conditions and public finances, "
                "from RBI, MoSPI, NSE and CAG data. Charts reflect the latest data available for this edition.",
                "Edition",
                datetime.strptime(date_label, "%Y-%m").strftime("%B %Y"),
                nav=[(label, _anchor("india", anchor)) for label, anchor in zip(
                    ("Growth & Activity", "Inflation", "Equity Markets", "Monetary Conditions",
                     "External Sector", "Public Finances", "Consumer Confidence"),
                    [_EH_ANCHORS[i] for i in (0, 1, 5, 2, 3, 4, 6)])],
            ),
            unsafe_allow_html=True,
        )

        # RBI's own read of the month, when this edition was published with one.
        soe = _load_soe(charts)
        briefing = _soe_html(soe) if soe else None
        if briefing:
            st.markdown(briefing, unsafe_allow_html=True)

        # The month's numbers beside the month's words: the snapshot table on the
        # left, RBI's verdict on each topic against last month's on the right.
        # Either half stands on its own when the other is missing.
        summary, charts = _pop_summary(charts, ["india_table", "05_india"])
        changed = _soe_changes_block(soe) if soe else ""
        if summary and changed:
            col_table, col_changed = st.columns([1, 1], gap="large")
            with col_table, st.container(key=f"{CAP_HERO}-{_chart_slug(summary.name)}-india-snapshot-card"):
                _chart_anchor(summary)
                st.image(str(summary), use_container_width=True)
            with col_changed:
                st.markdown(changed, unsafe_allow_html=True)
        elif summary:
            _render_capped(summary, CAP_TABLE + "-india-snapshot-card")
        elif changed:
            st.markdown(changed, unsafe_allow_html=True)

        answers = _eh_india_answers(_eh_india_observations(), _eh_brief())
        st.markdown(_EH_STYLE, unsafe_allow_html=True)
        # Consume each chart exactly once; summary was already rendered above.
        # Preserve old section anchors and every per-chart anchor/insight renderer.
        keywords = (
            ("pmi", "iip", "india_gdp", "gva", "gross_fixed_capital_formation"),
            ("inflation", "cpi", "wpi", "household_price_categories"),
            ("money_market_corridor", "treps_repo_spread", "system_liquidity", "liquidity_operations", "credit_deposit", "short_term_funding_raised", "money_supply", "liquidity"),
            ("external_vulnerability", "forex", "reserves", "reer", "trade", "export", "import"),
            ("fiscal", "deficit", "capex", "expenditure", "gst", "tax", "revenue", "consolidation"),
        )
        for index, keys in enumerate(keywords):
            section_charts = [c for c in charts if any(k in c.name for k in keys)]
            if index == 2:
                order = ("money_market_corridor", "treps_repo_spread",
                         "system_liquidity", "liquidity_operations", "credit_deposit",
                         "short_term_funding_raised", "money_supply", "liquidity")
                section_charts.sort(key=lambda c: next((i for i, key in enumerate(order) if key in c.name), len(order)))
            if index == 3:
                order = ("external_vulnerability", "forex_reserves", "reer", "trade")
                section_charts.sort(key=lambda c: next((i for i, key in enumerate(order) if key in c.name), len(order)))
            charts = [c for c in charts if c not in section_charts]
            st.markdown(_eh_question_header(index, answers[index]), unsafe_allow_html=True)
            if index == 0:
                activity = [c for c in section_charts if chart_key(c.name) in
                            ('india_pmi', 'india_iip')]
                activity.sort(key=lambda c: ('india_pmi', 'india_iip').index(chart_key(c.name)))
                _render_grid(activity)
                if section_charts:
                    _render_iip_industry_heatmap(section_charts[0].parent)
                _render_grid([c for c in section_charts if c not in activity])
            elif index == 1:
                section_charts.sort(key=lambda c: (0 if "india_inflation_bar" in c.name else
                                                   1 if "india_cpi_contributions" in c.name else 2))
                trends = [c for c in section_charts if chart_key(c.name) in
                          ('india_inflation_bar', 'india_cpi_contributions')]
                _render_grid(trends)
                if section_charts:
                    _render_cpi_items(section_charts[0].parent)
                _render_grid([c for c in section_charts if c not in trends])
            else:
                _render_grid(section_charts)

            if index == 1:
                equity_keys = ("fpi_monthly", "institutional_flows_weekly", "nifty_downside_skew", "risk_appetite", "sector_valuations", "sector_rotation")
                equity = [c for c in charts if any(k in c.name for k in equity_keys)]
                charts = [c for c in charts if c not in equity]
                st.markdown(_eh_question_header(5, answers[5]), unsafe_allow_html=True)
                if equity:
                    first = [c for c in equity if any(k in c.name for k in ('fpi_monthly', 'institutional_flows_weekly', 'nifty_downside_skew', 'risk_appetite'))]
                    first.sort(key=lambda c: next((i for i, key in enumerate(
                        ('fpi_monthly', 'institutional_flows_weekly', 'nifty_downside_skew', 'risk_appetite')) if key in c.name), 4))
                    last = [c for c in equity if c not in first]
                    last.sort(key=lambda c: 0 if 'sector_valuations' in c.name else 1)
                    _render_grid(first)
                    _render_india_equity_matrix(equity[0].parent)
                    _render_grid(last)
                # Subsection of Equity Markets, after valuation and rotation.
                # Preserve the old fragment for previously shared links.
                st.markdown('<span id="india-emerging-opportunity"></span>'
                            '<span id="india-institutional-flows-ownership"></span>'
                            '<h3 id="india-foreign-investment-sectors" '
                            'style="font-family:Newsreader,Georgia,serif;color:#28251f;margin-top:1.5rem;'
                            'border-bottom:1px solid #333638;padding-bottom:.65rem;margin-bottom:1rem">'
                            'Foreign Investment by Sector</h3>', unsafe_allow_html=True)
                from charts.india_charts.emerging_opportunity import render as render_emerging_opportunity
                render_emerging_opportunity()

        consumer = [c for c in charts if "consumer_confidence" in c.name or "discretionary_spending_sentiment" in c.name]
        charts = [c for c in charts if c not in consumer]
        if consumer:
            st.markdown(_eh_question_header(6, answers[6]), unsafe_allow_html=True)
            headline = [c for c in consumer if "urban_rural" in c.name or "discretionary" in c.name]
            _render_grid(headline)
            _render_grid([c for c in consumer if c not in headline])
        if charts:
            _section("Supporting Indicators")
            _render_grid(charts)


# ── RBI Sentinel page ───────────────────────────────────────────────────────

def page_rbi() -> None:
    charts, date_label = get_charts("rbi_sentinel")

    if not charts:
        st.warning(
            "No RBI Sentinel charts found. Run **generate_rbi_sentinel.py** locally "
            "or trigger the RBI Sentinel workflow on GitHub Actions."
        )
    else:
        brief = _load_cycle_brief()

        # ── Header: title, one-line standfirst, latest meeting ──
        _meeting_meta = ""
        if brief:
            _d = datetime.strptime(brief["meeting_date"], "%Y-%m-%d")
            _meeting_meta = (
                '<div class="rbi-head-meta">'
                '<span class="rbi-head-meta-label">Latest MPC meeting</span>'
                f'<span class="rbi-head-meta-value">{_d.day} {_d.strftime("%B %Y")}</span>'
                '</div>'
            )
        st.markdown(
            '<div class="rbi-head">'
            '<div class="rbi-head-text">'
            '<p class="rbi-head-title">The RBI Sentinel</p>'
            '<p class="rbi-head-dek">Quantitative tracking of India&rsquo;s monetary policy stance '
            'across all three classes of MPC communication: the Resolution, the Minutes '
            'and the Governor&rsquo;s Statement.</p>'
            '<nav class="tab-jump" aria-label="RBI Sentinel sections">'
            '<a class="rbi-archive-link" href="/rbi-sentinel-archive" target="_self">Archive <span aria-hidden="true">↗</span></a></nav>'
            '</div>'
            f'{_meeting_meta}'
            '</div>',
            unsafe_allow_html=True,
        )

        # 2. The Technical Expander (The Methodology "Button")
        with st.expander("⚙️ Scoring Methodology & Pipeline Architecture", expanded=False):
            st.markdown(
                "### Scoring Methodology\n\n"
                "**Corpus**\n\n"
                "The engine reads three official documents for every Monetary Policy Committee (MPC) "
                "decision: the *Monetary Policy Resolution* and the *Governor's Statement*, both published "
                "on the decision date, and the *MPC Minutes*, published about 14 days later. Documents are "
                "grouped by **policy cycle**, so Minutes released a fortnight after a meeting are scored "
                "against the decision they record rather than as a separate event. The current corpus is "
                "159 documents across 61 cycles, October 2016 to date, each scored from its full text — "
                "no excerpt or summary is used.\n\n"
                "**Why standard lexicons are insufficient**\n\n"
                "Standard financial word-lists, including the widely cited Loughran-McDonald dictionary "
                "(see [Loughran & McDonald, 2011](https://doi.org/10.1111/j.1540-6261.2010.01625.x)), "
                "perform well on corporate filings but systematically fail on central bank communication. "
                "Policymakers rely on deliberate hedging: *\"remaining vigilant on inflation\"* conveys "
                "hawkish intent without a single term from a standard dictionary. The same problem is "
                "documented for FOMC statements "
                "(see [Lucca & Trebbi, 2009](https://www.nber.org/papers/w15367)), where context and "
                "negation handling are prerequisites, not refinements.\n\n"
                "**Stage 1 — Domain lexicon (10% of each document score)**\n\n"
                "A bespoke RBI lexicon of 62 hawkish and 61 dovish phrases, each weighted by diagnostic "
                "value. A 5-word negation window reverses a phrase's polarity when a negation precedes it "
                "(*\"not concerned about inflation\"* scores dovish). The count is normalised by "
                "tanh(score / √word\\_count × 3) so long and short documents are comparable.\n\n"
                "*Why only 10%:* across the corpus the lexicon's scores have a standard deviation of 0.263 "
                "against the language model's 0.587 — tanh normalisation compresses it toward zero. A "
                "heavier weight would drag every confident reading toward the midpoint. It is kept as an "
                "independent, fully deterministic cross-check on the model.\n\n"
                "**Stage 2 — Claude Opus 5 (90% of each document score)**\n\n"
                "Each document is read in full by **Claude Opus 5**, Anthropic's frontier Opus-class model, under "
                "a structured prompt. Scoring a policy document is a judgement task rather than an "
                "extraction task, and model choice changes the answer: in testing, Opus correctly read "
                "*\"downside risks to growth\"* as dovish where a smaller model read it as marginally "
                "hawkish. Large language models substantially outperform lexicon methods on nuanced "
                "financial text (see [López-Lira & Tang, 2023](https://doi.org/10.2139/ssrn.4412788)). "
                "Documents are sent whole — up to 32,000 tokens, which clears the longest Minutes — and "
                "the model returns validated JSON: an overall score, five sub-dimension scores, a "
                "confidence estimate, the 3–5 phrases that most influenced its reading, and a "
                "two-paragraph narrative (*How to read this document* and *Practical takeaway*). "
                "Every score in the current model version (`hybrid_v2`) was produced by Opus 5.\n\n"
                "*Failure handling:* if the model cannot return a valid score after a re-prompt, the "
                "document is left unscored. It is never silently replaced by a lexicon-only number.\n\n"
                "*Conflict detection:* when |lexicon − model| > 0.60 the document is flagged and its stored "
                "confidence capped at 0.45. This fires on about 9% of documents; a sudden rise across many "
                "documents signals an upstream change — a revised prompt, a model substitution, or a shift "
                "in how the RBI writes.\n\n"
                "**Composite meeting score**\n\n"
                "Document scores are combined into one score per policy cycle with fixed weights:\n\n"
                '<table class="method-table"><thead><tr>'
                '<th>Document</th><th>Weight</th><th>Rationale</th></tr></thead><tbody>'
                '<tr><td>MPC Minutes</td><td>50%</td><td>Individual member deliberation, reasoning and dissent</td></tr>'
                '<tr><td>Monetary Policy Resolution</td><td>35%</td><td>The formal committee decision statement</td></tr>'
                '<tr><td>Governor&rsquo;s Statement</td><td>15%</td><td>The Governor&rsquo;s forward-guidance overlay</td></tr>'
                '</tbody></table>\n\n'
                "**Reading the scores**\n\n"
                "Every score runs from **−1.0** to **+1.0**. The overall and composite scores measure "
                "policy tone: −1 is maximally dovish (leaning toward cuts), +1 maximally hawkish (leaning "
                "toward hikes), 0 balanced. A score near zero is not an absence of view; it often means the "
                "committee is actively weighing competing risks. The five sub-dimensions each isolate one "
                "part of the committee's reasoning:\n\n"
                '<table class="method-table"><thead><tr>'
                '<th>Sub-dimension</th><th>&minus;1.0 means</th><th>+1.0 means</th></tr></thead><tbody>'
                '<tr><td>Inflation concern</td><td>Unconcerned about inflation</td><td>Alarmed about inflation</td></tr>'
                '<tr><td>Growth assessment</td><td>Worried about India&rsquo;s growth</td><td>Confident about India&rsquo;s growth</td></tr>'
                '<tr><td>Liquidity stance</td><td>Adding liquidity, easy conditions</td><td>Draining liquidity, tight conditions</td></tr>'
                '<tr><td>Rate guidance</td><td>Signalling cuts ahead</td><td>Signalling hikes ahead</td></tr>'
                '<tr><td>External stance</td><td>Tolerant of rupee weakness</td><td>Defensive of the rupee</td></tr>'
                '</tbody></table>\n\n'
                "Growth assessment is read in the committee's own framing of the domestic economy (real GDP "
                "and activity), not as a GDP number. A more confident growth reading leans hawkish in effect: "
                "the less the economy needs support, the more room the MPC has to focus on inflation.\n\n"
                "**Decision strip and key takeaways**\n\n"
                "The repo rate, decision and rate history come from the Sentinel database. The RBI's stated "
                "stance, its full-year CPI and real GDP projections, and the next meeting dates are read "
                "directly from each Resolution's text by fixed patterns — no model is involved, and anything "
                "that does not match is shown as a dash. The six takeaways are assembled from these facts, "
                "the scores above and the model's own output: *Implication* is the opening line of the "
                "Practical takeaway paragraph, and *In their words* is the lead pivotal phrase from the "
                "document leaning furthest in the composite's direction. Every line regenerates "
                "automatically for each new meeting.\n\n"
                "**Limitations**\n\n"
                "Scores for historical meetings were produced by a model whose training data post-dates "
                "those meetings, so they may carry hindsight about what the RBI did next; live scores for "
                "new meetings do not. All outputs are quantitative estimates intended for research, not "
                "investment advice.\n\n"
                "---\n\n"
                "### Pipeline Architecture\n",
                unsafe_allow_html=True,
            )
            st.markdown("""
<style>
/* 1. Aligned to Inter font */
.arch-wrap { font-family: 'Inter', sans-serif; font-size: 13px; color: #111; padding: 8px 0; }

/* 2. Added subtle elevation shadow and rounded the container */
.arch-stage { display: flex; align-items: stretch; margin-bottom: 6px; box-shadow: 0 2px 6px rgba(0,0,0,0.04); border-radius: 4px; }

.arch-label { background: #003366; color: #fff; font-weight: 700; font-size: 11px;
              writing-mode: vertical-rl; text-orientation: mixed; transform: rotate(180deg);
              min-width: 32px; display: flex; align-items: center; justify-content: center;
              border-radius: 4px 0 0 4px; padding: 4px 2px; letter-spacing: 0.5px; }

/* 3. Softened the structural border to match your custom grey */
.arch-content { background: #F4F6F9; border: 1px solid #E2DFD8; border-left: none;
                border-radius: 0 4px 4px 0; flex: 1; display: flex;
                align-items: center; gap: 6px; padding: 10px 14px; flex-wrap: wrap; }

.arch-box { background: #D6E4F0; border: 1px solid #003366; border-radius: 5px;
            padding: 6px 12px; text-align: center; min-width: 130px; }
.arch-box b { display: block; font-size: 12px; color: #111; }
.arch-box span { font-size: 10.5px; color: #444; }

.arch-box-db { background: #A8C8E8; border: 1px solid #003366; border-radius: 5px;
               padding: 6px 12px; text-align: center; min-width: 130px; }
.arch-box-db b { display: block; font-size: 12px; color: #111; }
.arch-box-db span { font-size: 10.5px; color: #333; }

.arch-box-dark { background: #003366; border: 1px solid #003366; border-radius: 5px;
                 padding: 6px 12px; text-align: center; min-width: 130px; }
.arch-box-dark b { display: block; font-size: 12px; color: #fff; }
.arch-box-dark span { font-size: 10.5px; color: #cce; }

/* Softened the flow arrows so they don't compete with the data */
.arch-arrow { font-size: 18px; color: #888888; font-weight: 300; flex-shrink: 0; padding: 0 2px; }
.arch-branch { display: flex; flex-direction: column; gap: 6px; }
.arch-down { text-align: center; font-size: 20px; color: #888888; font-weight: 300; line-height: 1; margin: 4px 0; }
</style>
<div class="arch-wrap">

  <div class="arch-stage">
    <div class="arch-label">Fetch</div>
    <div class="arch-content">
      <div class="arch-box"><b>rbi.org.in</b><span>MPC Documents Catalogue</span></div>
      <div class="arch-arrow">→</div>
      <div class="arch-box"><b>Master Fetcher</b><span>HTTP + ASP.NET Pagination</span></div>
      <div class="arch-arrow">→</div>
      <div class="arch-box"><b>File Cache</b><span>HTML / PDF</span></div>
    </div>
  </div>

  <div class="arch-down">↓</div>

  <div class="arch-stage">
    <div class="arch-label">Extract</div>
    <div class="arch-content">
      <div class="arch-box"><b>Document Extractor</b><span>HTML (CSS selectors) + PDF (pdfplumber)</span></div>
      <div class="arch-arrow">→</div>
      <div class="arch-box"><b>Text Normalizer</b><span>Dedup + sentence splitting</span></div>
      <div class="arch-arrow">→</div>
      <div class="arch-box"><b>Policy-Cycle Grouping</b><span>Minutes attached to their decision</span></div>
    </div>
  </div>

  <div class="arch-down">↓</div>

  <div class="arch-stage">
    <div class="arch-label">Score</div>
    <div class="arch-content">
      <div class="arch-branch">
        <div class="arch-box"><b>Domain Lexicon — 10%</b><span>123 phrases · 5-word negation window</span></div>
        <div class="arch-box"><b>Claude Opus 5 — 90%</b><span>Anthropic · full text · 5 sub-dimensions · JSON</span></div>
      </div>
      <div class="arch-arrow">→</div>
      <div class="arch-box"><b>Score Fusion</b><span>0.10×lexicon + 0.90×Opus · conflict flag: |Δ| &gt; 0.60</span></div>
    </div>
  </div>

  <div class="arch-down">↓</div>

  <div class="arch-stage">
    <div class="arch-label">Store</div>
    <div class="arch-content">
      <div class="arch-box-db"><b>sentiment_scores</b><span>SQLite — raw per-doc scores</span></div>
      <div class="arch-arrow">→</div>
      <div class="arch-box"><b>Composite Engine</b><span>Minutes 50% · Resolution 35% · Governor 15%</span></div>
      <div class="arch-arrow">→</div>
      <div class="arch-box-db"><b>meeting_composites</b><span>SQLite — per-cycle aggregates</span></div>
      <div class="arch-arrow">+</div>
      <div class="arch-box"><b>Fact Extractor</b><span>Projections · stated stance · next meeting</span></div>
    </div>
  </div>

  <div class="arch-down">↓</div>

  <div class="arch-stage">
    <div class="arch-label">Visualise</div>
    <div class="arch-content">
      <div class="arch-box"><b>Chart Generator</b><span>EconStyle matplotlib charts</span></div>
      <div class="arch-arrow">→</div>
      <div class="arch-box-dark"><b>Streamlit Dashboard</b><span>Decision strip · takeaways · charts</span></div>
    </div>
  </div>

</div>
<p class="rbi-head-note" style="margin-top: 1.1rem;">The scored database behind these charts took ten years of MPC
documents and a large language model to build. If you would like to use it in your own research, please get in
touch at <a href="mailto:shreyasurgunde20@gmail.com">shreyasurgunde20@gmail.com</a> &mdash; glad to share it,
I would just like to know where it goes.</p>
""", unsafe_allow_html=True)

        # ── Decision strip: the cycle's facts in one row, ahead of any chart ──
        if brief:
            st.markdown(_decision_strip_html(brief), unsafe_allow_html=True)

        # ── Hero: Stance Meter & AI Briefing (Side-by-Side) ──
        stance, charts = _pop_summary(charts, ["01_rbi_stance_meter"])
        if stance:
            col_chart, col_text = st.columns([1, 1], gap="large")

            # The meter and the source documents under it share one width.
            with col_chart, st.container(key=f"{CAP_HERO}-{_chart_slug(stance.name)}"):
                _chart_anchor(stance)
                st.image(str(stance), use_container_width=True)

                # ── Source documents: one column per document, same row
                #    structure in each, ordered by weight in the composite ──
                if brief and brief.get("documents"):
                    _names = {
                        DOC_MINUTES: "Minutes",
                        DOC_RESOLUTION: "Resolution",
                        DOC_GOVERNOR: "Governor&rsquo;s Statement",
                    }
                    _doc_scores = {
                        DOC_MINUTES: brief.get("minutes_score"),
                        DOC_RESOLUTION: brief.get("resolution_score"),
                        DOC_GOVERNOR: brief.get("governor_score"),
                    }
                    _rows = []
                    for _doc in sorted(
                        brief["documents"],
                        key=lambda d: -_DOC_WEIGHTS.get(d["doc_type"], 0),
                    ):
                        _type = _doc["doc_type"]
                        _dd = datetime.strptime(_doc["publication_date"], "%Y-%m-%d")
                        _ds = _doc_scores.get(_type)
                        if _ds is None:
                            _score_html = '<span class="mpc-doc-score mpc-neutral">&mdash;</span>'
                            _track_html = ""
                        else:
                            _ddir = "hawkish" if _ds > 0.05 else ("dovish" if _ds < -0.05 else "neutral")
                            _score_html = (
                                f'<span class="mpc-doc-score mpc-{_ddir}">{_ds:+.2f}'
                                f'<span class="mpc-doc-dir">{_ddir.title()}</span></span>'
                            )
                            # Position on the bounded [-1, +1] scale, centre tick at 0.
                            _pos = (max(-1.0, min(1.0, _ds)) + 1) * 50
                            _track_html = (
                                f'<span class="mpc-doc-track"><i class="mpc-dot-{_ddir}" '
                                f'style="left:{_pos:.1f}%"></i></span>'
                            )
                        _weight = _DOC_WEIGHTS.get(_type)
                        _weight_html = (
                            f'<span class="mpc-doc-weight">{_weight:.0%} weight</span>'
                            if _weight is not None else ""
                        )
                        _rows.append(
                            '<li>'
                            '<span class="mpc-doc-top">'
                            f'<a href="{_doc["source_url"]}" target="_blank" rel="noopener">'
                            f'{_names.get(_type, _type)}</a>{_weight_html}'
                            '</span>'
                            f'{_score_html}{_track_html}'
                            f'<span class="mpc-prov-meta">{_dd.day} {_dd.strftime("%b %Y")} '
                            f'&middot; {_doc["word_count"]:,} words</span>'
                            '</li>'
                        )
                    _available_doc_count = sum(
                        score is not None for score in _doc_scores.values()
                    )

                    _cycle_note = ""
                    if _available_doc_count < 3:
                        _cycle_note = (
                            '<p class="mpc-sources-note">'
                            'Current reading uses available MPC documents with weights re-normalised, '
                            'preserving the underlying economic weighting logic.'
                            '</p>'
                        )

                    st.markdown(
                        '<div class="mpc-sources">'
                        '<p class="mpc-sources-label">Source documents</p>'
                        '<ul class="mpc-prov">' + "".join(_rows) + "</ul>"
                        f'{_cycle_note}'
                        '</div>',
                        unsafe_allow_html=True,
                    )

            with col_text:
                # ── Executive summary ──
                ai_summary = (brief or {}).get("composite_narrative")
                if not ai_summary:
                    ai_summary = "Awaiting narrative generation for the current policy cycle."

                clean_summary = ai_summary
                if "Awaiting narrative" not in clean_summary:
                    for _label in (
                        "**How to read this document:**", "How to read this document:",
                        "**Practical takeaway:**", "Practical takeaway:",
                    ):
                        clean_summary = clean_summary.replace(_label, "")
                    clean_summary = clean_summary.strip()
                    clean_summary = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", clean_summary)
                    clean_summary = clean_summary.replace("\n\n", "</p><p class='mpc-body'>")
                    clean_summary = clean_summary.replace("\n", " ")

                st.markdown(
                    f"""
<div class="mpc-exec-head">
  <p class="mpc-exec-title">Executive Summary</p>
  <p class="mpc-exec-sub">NLP-driven narrative synthesis of the current policy cycle</p>
</div>
<div class="mpc-exec-body">{_takeaways_html(brief) if brief else ""}<p class="mpc-body">{clean_summary}</p></div>
""",
                    unsafe_allow_html=True,
                )

        # ── Meeting Analysis ──
        _section("Meeting Analysis")

        comparison, charts = _pop_summary(charts, ["03_rbi_resolution_vs_minutes"])
        radar, charts = _pop_summary(charts, ["04_rbi_subdimension_radar"])

        # Equal columns provide the reading width; the square radar keeps
        # its existing cap and both images retain their natural aspect ratio.
        col_comparison, col_radar = st.columns(2)
        with col_comparison:
            if comparison:
                _render_rbi_chart(comparison, CAP_WIDE)
        with col_radar:
            if radar:
                _render_rbi_chart(radar, CAP_SQUARE)

        # ── Sentiment Trends ──
        trajectory, charts = _pop_summary(charts, ["02_rbi_sentiment_trajectory"])
        rate_chart, charts = _pop_summary(charts, ["05_rbi_rate_and_sentiment"])
        if trajectory or rate_chart:
            _section("Sentiment Trends")
            col_trajectory, col_rate = st.columns(2)
            with col_trajectory:
                if trajectory:
                    _render_rbi_chart(trajectory, CAP_WIDE)
            with col_rate:
                if rate_chart:
                    _render_rbi_chart(rate_chart, CAP_WIDE)

        # ── Tone and the bond market ──
        # A static research chart (rbi_sentinel/research/tone_vs_10y_chart.py); it is not
        # part of the automated pipeline's month folders.
        _tone_chart = PROJECT_ROOT / "assets" / "rbi_research" / "07_rbi_tone_vs_10y.png"
        if _tone_chart.exists():
            _section("Tone and the Bond Market")
            _render_rbi_chart(
                _tone_chart, CAP_WIDE, "Chart insights and testing method", show_caption=False,
            )

        # ── Governor Signal Analysis ──
        gov_divergence, charts = _pop_summary(charts, ["07_rbi_governor_divergence"])

        if gov_divergence:
            _section("Governor Signal Analysis")
            _render_capped(gov_divergence, CAP_WIDE)

        # ── Catch-all ──
        if charts:
            _section("Other")
            _render_grid(charts)


# ── Research reference sections ────────────────────────────────────────────
# Copy and source lists live in config/resources.py.

def _about_list_html(items: list[dict]) -> str:
    rows = []
    for item in items:
        tags = ""
        if item.get("used"):
            tags += '<span class="about-tag">used here</span>'
        if item.get("paywall"):
            tags += '<span class="about-tag about-tag-lock">paywall</span>'
        rows.append(
            '<li class="about-item">'
            f'<a class="about-name" href="{item["url"]}" target="_blank" rel="noopener">{item["name"]}</a>'
            f'{tags}'
            f'<span class="about-note">{item["note"]}</span>'
            '</li>'
        )
    return '<ul class="about-list">' + "".join(rows) + '</ul>'


def _about_group_html(groups: list[tuple[str, list[dict]]]) -> str:
    return (
        '<div class="about-grid">'
        + "".join(
            f'<div class="about-group"><p class="about-group-title">{title}</p>'
            f'{_about_list_html(items)}</div>'
            for title, items in groups
        )
        + '</div>'
    )


def _research_methods_html(res) -> str:
    cards = []
    for method in res.METHODS:
        cards.append(
            '<article class="research-method">'
            f'<h3>{method["name"]}</h3>'
            f'<p class="research-method-cadence">{method["cadence"]}</p>'
            + ''.join(f'<p><strong>{label}</strong>{body}</p>' for label, body in method['points'])
            + '</article>'
        )
    return (
        f'<p class="about-lede">{res.METHODS_INTRO}</p>'
        '<div class="research-methods">' + ''.join(cards) + '</div>'
    )


def _render_research_reference() -> None:
    res = _fresh_config(_resources)

    _section("About Monetaria", anchor="research-about")

    st.markdown(
        '<div class="about-prose">'
        + "".join(f"<p>{para}</p>" for para in res.INTRO)
        + '</div>',
        unsafe_allow_html=True,
    )

    _section("Methods & Sources", anchor="research-methods")
    st.markdown(_research_methods_html(res), unsafe_allow_html=True)

    _section("Research Resources", anchor="research-resources")
    st.markdown(
        '<p class="about-lede">'
        'Marked <span class="about-tag">used here</span> are the sources these charts '
        'are built from. The rest are portals worth knowing if you are putting '
        'together your own work — most are free, and all of them publish data you '
        'can download rather than only read.'
        '</p>',
        unsafe_allow_html=True,
    )
    st.markdown(_about_group_html(res.SOURCES), unsafe_allow_html=True)


def page_about() -> None:
    """Preserve old bookmarks and land at the About section of the combined page."""
    st.session_state['_scroll_to'] = 'research-about'
    st.switch_page(RESEARCH_PAGE)


# ── Analysis page ──────────────────────────────────────────────────────────
# Signals are read from the Weekly edition; pinned essays use config/analysis.py
# and the Substack archive. Reference copy lives in config/resources.py.

# What each group is called in a sentence ("Currencies take 5 of the top 8 places").
_SIG_GROUP_NOUNS = {
    "Equities": "stock markets", "Rates": "bond yields", "Credit": "credit spreads",
    "Currencies": "currencies", "Commodities": "commodities",
    "Volatility": "volatility indices", "Crypto": "crypto assets",
}

_AN_CHEVRON = ('<svg viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.6" '
               'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 1.8 6.8 5 3.5 8.2"/></svg>')


def _load_signals(charts: list[Path]) -> dict | None:
    """signals.json from the newest Weekly edition, beside the charts of the same week."""
    path = charts[0].parent / "signals.json" if charts else None
    if path is None or not path.exists():
        return None
    try:
        with path.open() as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _minus(text: str) -> str:
    """
    A true minus sign, since a hyphen in a column of figures reads as a dash;
    and no sign at all on a figure that rounds to zero ("+0.00%" is not a rise).
    """
    if text[:1] in "+-" and not any(ch in "123456789" for ch in text):
        return text[1:]
    return "−" + text[1:] if text.startswith("-") else text


def _sig_level(row: dict) -> str:
    """The latest level, written the way the market quotes it."""
    v, fmt = row["level"], row["fmt"]
    if fmt == "yield":
        return f"{v:.2f}%"
    if fmt == "spread":
        return f"{v * 100:.0f} bp"
    if fmt == "usd":
        return f"${v:,.0f}" if v >= 10_000 else f"${v:,.2f}"
    if fmt == "eur":
        return f"€{v:,.2f}"
    if fmt == "fx4":
        return f"{v:,.4f}"
    if fmt == "fx2":
        return f"{v:,.2f}"
    if fmt == "vol":
        return f"{v:.1f}"
    return f"{v:,.0f}"


def _sig_amount(value: float, measure: str, signed: bool = True) -> str:
    """A move, or a typical week, in the series' own unit: per cent, or basis points."""
    sign = "+" if signed else ""
    if measure == "bp":
        return _minus(f"{value:{sign}.0f} bp")
    return _minus(f"{value:{sign}.{1 if abs(value) >= 1 else 2}f}%")


def _sig_since(row: dict, week_to: date) -> str:
    """'Largest rise since Jun 2026': the last week that moved at least as far the same way."""
    if row["move"] == 0:
        return "Unchanged"
    word = "rise" if row["move"] > 0 else "fall"
    if row["since"]:
        when = date.fromisoformat(row["since"])
        # Within the past half-year the day matters; beyond it the month says enough.
        stamp = f"{when.day} {when:%b}" if (week_to - when).days < 183 else f"{when:%b %Y}"
        return f"Largest {word} since {stamp}"
    return f"Largest {word} in data back to {date.fromisoformat(row['history_from']):%b %Y}"


def _sig_lede(rows: list[dict], top: list[dict], notable: float) -> str:
    """Two counts, nothing inferred: how many series moved notably, and where the top of the ranking sits."""
    # Counted on the multiple as the board shows it (one decimal), so a row
    # reading 2.0x is never contradicted by a sentence saying none reached 2.
    n = sum(round(abs(r["multiple"]), 1) >= notable for r in rows)
    times = "twice" if notable == 2 else f"{notable:g} times"
    if n:
        lede = (f"<b>{n} of the {len(rows)}</b> series moved at least {times} "
                f"{'its' if n == 1 else 'their'} typical week.")
    else:
        lede = f"A quiet week by this measure: none of the {len(rows)} series moved {times} its typical week."
    counts: dict[str, int] = {}
    for r in top:
        counts[r["group"]] = counts.get(r["group"], 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    if ranked and ranked[0][1] * 2 > len(top):
        noun = _SIG_GROUP_NOUNS.get(ranked[0][0], ranked[0][0].lower())
        lede += f" {noun[0].upper() + noun[1:]} take {ranked[0][1]} of the top {len(top)} places."
    elif len(ranked) == 2 and ranked[0][1] == ranked[1][1]:
        a, b = (_SIG_GROUP_NOUNS.get(g, g.lower()) for g, _ in ranked)
        lede += f" {a[0].upper() + a[1:]} and {b} share the top {len(top)} places, {ranked[0][1]} each."
    return lede


def _signals_html(sig: dict) -> str:
    """The board: the top of the ranking as rows with a bar, the rest in a table below."""
    cfg = _fresh_config(_signals_settings)
    rows = sig.get("rows", [])
    top = rows[:cfg.TOP_N]
    week_to = date.fromisoformat(sig["week"]["to"])
    notable = sig.get("notable", cfg.NOTABLE)

    # One scale for the rows on show, never less than three typical weeks
    # either side, so a quiet week does not stretch small moves across the column.
    span = max(3.0, math.ceil(max((abs(r["multiple"]) for r in top), default=0)))
    marks = [k for k in (1, 2, 4, 8) if k < span]

    def at(k: float) -> float:
        return 50 + 50 * k / span

    ticks = "".join(f'<i class="sig-tick" style="left:{at(s * k):.2f}%"></i>' for k in marks for s in (1, -1))
    # Label the ticks at one and two typical weeks; the direction words sit at
    # the ends and give way on a narrow column, where the sign carries it.
    scale = ('<i class="sig-dir" style="left:0">&larr; Fall</i>'
             '<i class="sig-dir" style="right:0; left:auto">Rise &rarr;</i>'
             + "".join(f'<i style="left:{at(s * k):.2f}%">{k}&times;</i>' for k in marks if k <= 2 for s in (1, -1)))

    def row_html(i: int, r: dict) -> str:
        width = min(abs(r["multiple"]) / span, 1.0) * 50
        move = _sig_amount(r["move"], r["measure"])
        typical = _sig_amount(r["typical"], r["measure"], signed=False)
        title = (f"{r['name']}: {move} in the week, {abs(r['multiple']):.1f} times a typical week "
                 f"of {typical}. {_sig_since(r, week_to)}.")
        return (
            f'<li class="sig-row {"is-up" if r["move"] > 0 else "is-down"}" title="{_esc(title)}">'
            f'<span class="sig-rank">{i}</span>'
            f'<span class="sig-name"><b>{_esc(r["name"])}</b>'
            f'<small>{_esc(r["group"])} &middot; {_esc(_sig_level(r))}</small></span>'
            f'<span class="sig-move"><b>{_esc(move)}</b><small>typical week &plusmn;{_esc(typical)}</small></span>'
            f'<span class="sig-bar" aria-hidden="true">{ticks}<i class="sig-fill" style="width:{width:.2f}%"></i></span>'
            f'<span class="sig-x">{abs(r["multiple"]):.1f}&times;</span>'
            f'<span class="sig-since">{_esc(_sig_since(r, week_to))}</span>'
            '</li>'
        )

    table = "".join(
        f'<tr><td class="num">{i}</td><td>{_esc(r["name"])}</td><td>{_esc(r["group"])}</td>'
        f'<td class="num">{_esc(_sig_level(r))}</td>'
        f'<td class="num">{_esc(_sig_amount(r["move"], r["measure"]))}</td>'
        f'<td class="num">&plusmn;{_esc(_sig_amount(r["typical"], r["measure"], signed=False))}</td>'
        f'<td class="num">{_minus(format(r["multiple"], "+.1f"))}&times;</td>'
        f'<td>{_esc(_sig_since(r, week_to))}</td></tr>'
        for i, r in enumerate(rows, 1)
    )
    years = max(1, round(sig.get("window_weeks", cfg.TYPICAL_WINDOW_WEEKS) / 52))
    how = (
        f'<details class="an-how"><summary>{_NH_INFO}How this is measured</summary>'
        '<div class="an-how-panel">'
        '<span>Each series&rsquo; move over the week to Friday is divided by the size of a typical week '
        f'for the same series: the root mean square of its weekly moves over the past {years} years. '
        'A 2% week in an index that usually moves 1% scores 2&times;; the same 2% in a currency that '
        'usually moves 0.3% scores nearly 7&times;.</span>'
        '<span>Prices and volatility indices are compared in per cent, yields and credit spreads in '
        'basis points. <b>Largest since</b> is the last week, in up to '
        f'{sig.get("history_years", cfg.HISTORY_YEARS)} years of data, with a move at least as large '
        'in the same direction; FRED keeps three years of the US credit spreads.</span>'
        '<span>Commodities are front-month futures, so a contract roll can add to a week&rsquo;s move '
        'when the futures curve is steep.</span>'
        f'<span class="an-how-foot">The week to Friday {_fmt_day(week_to)}. Weekly closes from Yahoo Finance '
        f'and FRED. {len(rows)} series ranked, built {_esc(sig.get("generated_at", ""))}.</span>'
        '</div></details>'
    )
    left = sig.get("left_out", [])
    foot = ('<div class="an-foot">Left out this week, with nothing filled in: '
            + "; ".join(f"{_esc(x['name'])} ({_esc(x['reason'])})" for x in left) + ".</div>") if left else ""
    return (
        '<section class="an-block sig" id="analysis-signal">'
        '<div class="an-head"><div class="an-head-l"><span class="an-title">Signal or noise</span>'
        f'<span class="an-meta">{len(rows)} markets, ranked</span></div>{how}</div>'
        f'<div class="sig-lede">{_sig_lede(rows, top, notable)}</div>'
        '<div class="sig-cols" aria-hidden="true"><span></span><span>Series</span><span>This week</span>'
        f'<span class="sig-scale">{scale}</span><span class="sig-x-h">&times; typical</span>'
        '<span>Largest since</span></div>'
        '<ol class="sig-list">' + "".join(row_html(i, r) for i, r in enumerate(top, 1)) + '</ol>'
        f'<details class="an-more"><summary>{_AN_CHEVRON}All {len(rows)} series, ranked</summary>'
        '<div class="sig-table-wrap"><table class="sig-table"><thead><tr>'
        '<th class="num">#</th><th>Series</th><th>Group</th><th class="num">Level</th>'
        '<th class="num">This week</th><th class="num">Typical week</th><th class="num">Multiple</th>'
        f'<th>Largest since</th></tr></thead><tbody>{table}</tbody></table></div></details>'
        f'{foot}'
        '</section>'
    )


@st.cache_data(ttl=3 * 60 * 60, show_spinner=False)
def _substack_posts(base_url: str) -> tuple[list[dict], str | None]:
    """The newsletter's posts, read at most every three hours; a failed read is not kept (see page_analysis)."""
    return _substack.fetch_posts(base_url)


def _essay_card_html(card: dict) -> str:
    url = _safe_url(card["url"])
    if not url:
        return ""
    cover = _safe_url(_substack.cover_url(card.get("cover")))
    minutes = _substack.reading_minutes(card.get("words"))
    meta = ['<span class="es-new">New</span>'] if card.get("is_new") else []
    meta.append(f'<span>{card["date"].day} {card["date"]:%b %Y}</span>')
    if minutes:
        meta.append(f"<span>{minutes} min read</span>")
    dot = '<span class="an-dot"></span>'
    return (
        f'<a class="es-card" href="{url}" target="_blank" rel="noopener">'
        + (f'<span class="es-cover"><img src="{cover}" alt="" loading="lazy"></span>' if cover
           else '<span class="es-cover"></span>')
        + f'<span class="es-meta">{dot.join(meta)}</span>'
        f'<span class="es-title">{_esc(card["title"])}</span>'
        + (f'<span class="es-sub">{_esc(card["subtitle"])}</span>' if card.get("subtitle") else "")
        + '</a>'
    )


def _essays_html(posts: list[dict], cfg) -> str:
    base = cfg.SUBSTACK_URL.rstrip("/")
    cards = _substack.shelf(posts, cfg.PINNED, date.today(), cfg.NEW_FOR_DAYS)
    head = (
        '<div class="an-head"><div class="an-head-l"><span class="an-title">From the newsletter</span>'
        f'</div><a class="an-headlink" href="{_safe_url(base + "/archive")}" target="_blank" '
        f'rel="noopener">All essays{_NH_ARROW}</a></div>'
    )
    if cards:
        body = '<div class="es-grid">' + "".join(_essay_card_html(c) for c in cards) + '</div>'
    else:
        body = (f'<div class="an-empty">The essays are on '
                f'<a href="{_safe_url(base)}" target="_blank" rel="noopener">Substack</a>.</div>')
    return f'<section class="an-block es" id="analysis-essays">{head}{body}</section>'


def _analysis_config():
    """
    config/analysis.py, read afresh when it changes (see _fresh_config), with
    the error if it cannot be read. It is edited by hand, so it is imported
    here rather than with the app: a slip in it (a missing comma, an unclosed
    quote) then stops this page with a note saying where, not the whole site.
    """
    try:
        module = sys.modules.get("config.analysis") or importlib.import_module("config.analysis")
        return _fresh_config(module), None
    except Exception as exc:
        return None, exc


def page_research() -> None:
    cfg, problem = _analysis_config()
    if cfg is None:
        where = f", line {problem.lineno}" if getattr(problem, "lineno", None) else ""
        st.markdown(
            '<div class="an-empty">This page is being updated and will be back shortly.'
            f'<br><small>config/analysis.py{where}: {_esc(str(getattr(problem, "msg", problem)))}</small></div>',
            unsafe_allow_html=True,
        )
        return
    weekly, _ = get_charts("weekly")
    signals = _load_signals(weekly)

    st.markdown(
        _page_header_html(
            "Research & About", "The week’s market signals, how Monetaria is built, "
            "and the sources and essays behind the research.",
            nav=[("Signal or noise", "analysis-signal"),
                 ("About", "research-about"), ("Methods", "research-methods"),
                 ("Resources", "research-resources"), ("Essays", "analysis-essays")],
        ),
        unsafe_allow_html=True,
    )

    if signals and signals.get("rows"):
        st.markdown(_signals_html(signals), unsafe_allow_html=True)
    else:
        st.markdown(
            '<section class="an-block sig" id="analysis-signal"><div class="an-head"><div class="an-head-l">'
            '<span class="an-title">Signal or noise</span></div></div>'
            '<div class="an-empty">The board is built with each Saturday edition; this edition was '
            'published without one.</div></section>',
            unsafe_allow_html=True,
        )

    _render_research_reference()

    posts, problem = _substack_posts(cfg.SUBSTACK_URL)
    if problem:
        _substack_posts.clear()      # a failed read is tried again on the next visit, not kept for hours
    st.markdown(_essays_html(posts, cfg), unsafe_allow_html=True)


def page_analysis() -> None:
    """Preserve the old Analysis address and land at the signals section."""
    st.session_state['_scroll_to'] = 'analysis-signal'
    st.switch_page(RESEARCH_PAGE)


# ── Site footer ────────────────────────────────────────────────────────────
# The black strip at the foot of every page. Its words and links live in
# config/resources.py (FOOTER_*), beside the About page's.

def _footer_link(label: str, href: str) -> str:
    """A page of this site opens in the same tab; anything else in a new one."""
    if href.startswith("/") or href.startswith("mailto:"):
        target = ' target="_self"' if href.startswith("/") else ""
        return f'<a href="{html.escape(href, quote=True)}"{target}>{_esc(label)}</a>'
    url = _safe_url(href)
    return f'<a href="{url}" target="_blank" rel="noopener">{_esc(label)}</a>' if url else _esc(label)


def _footer_html() -> str:
    res = _fresh_config(_resources)
    columns = "".join(
        f'<nav class="ehf-col" aria-label="{_esc(title)}"><div class="ehf-h">{_esc(title)}</div>'
        '<ul class="ehf-list">' + "".join(f"<li>{_footer_link(label, href)}</li>" for label, href in items)
        + '</ul></nav>'
        for title, items in res.FOOTER_COLUMNS
    )
    licence, licence_url = res.FOOTER_LICENCE
    return (
        '<footer class="ehf">'
        '<div class="ehf-top">'
        '<div class="ehf-brand">'
        '<a class="ehf-mark" href="/" target="_self" aria-label="The Economics Hub: home">'
        '<span class="ehf-the">The</span><span class="ehf-name">Economics Hub</span></a>'
        f'<div class="ehf-tag">{_esc(res.FOOTER_TAGLINE)}</div>'
        f'<a class="ehf-cta" href="{_safe_url(res.FOOTER_SUBSCRIBE)}" target="_blank" rel="noopener">'
        f'Subscribe on Substack{_NH_ARROW}</a>'
        '</div>'
        f'{columns}'
        '</div>'
        '<div class="ehf-bottom">'
        f'<div class="ehf-legal">&copy; {date.today().year} Shreyas Urgunde. Charts and code are licensed '
        f'{_footer_link(licence, licence_url)}. {_esc(res.FOOTER_LEGAL)}</div>'
        '<a class="ehf-up" href="#ehtop" target="_self">Back to top &uarr;</a>'
        '</div>'
        '</footer>'
    )


# ---------------------------------------------------------------------------
# Masthead, navigation, page
# ---------------------------------------------------------------------------
# Each page has its own URL (/world, /india, /rbi-sentinel), so a section can be
# linked to and the browser's back button works. Weekly Markets is the default
# page and keeps the app's root URL, so older links still open it.
#
# The navigation is drawn here rather than by Streamlit (position="hidden"):
# in the sidebar it would be hidden behind the collapsed sidebar, and at the
# top of the app it would sit above the masthead. These links keep the tabs'
# place under the masthead and are styled to match.

from portfolio_lab.page import render as page_portfolio_lab

PORTFOLIO_PAGE = st.Page(page_portfolio_lab, title="Portfolio Lab", url_path="portfolio-lab")
RESEARCH_PAGE = st.Page(page_research, title="Research & About", url_path="research")

PAGES = [
    st.Page(page_weekly, title="Weekly Markets", url_path="weekly", default=True),
    st.Page(page_world, title="World", url_path="world"),
    st.Page(page_india, title="India", url_path="india"),
    st.Page(page_rbi, title="RBI Sentinel", url_path="rbi-sentinel"),
    PORTFOLIO_PAGE,
    RESEARCH_PAGE,
]
# Registered so it has a URL of its own to link and share, but kept out of the
# main tab row below.
ABOUT_PAGE = st.Page(page_about, title="About & Resources", url_path="about")
ANALYSIS_PAGE = st.Page(page_analysis, title="Analysis", url_path="analysis")
from rbi_sentinel.archive import render as page_rbi_archive
RBI_ARCHIVE_PAGE = st.Page(page_rbi_archive, title="RBI Sentiment Archive", url_path="rbi-sentinel-archive")
current = st.navigation(PAGES + [ABOUT_PAGE, ANALYSIS_PAGE, RBI_ARCHIVE_PAGE], position="hidden")
if current.url_path:                      # the default page keeps the plain title
    st.set_page_config(page_title=f"{current.title} · The Economics Hub")

st.markdown(
    # #ehtop is where the footer's "Back to top" lands.
    '<div id="ehtop"></div>'
    '<h1 class="insti-masthead">Global Macro &amp; Cross-Asset Monitor</h1>'
    '<p class="insti-descriptor">Research &amp; Maintained by '
    '<a class="insti-author" href="https://shreyasxi.github.io/" target="_blank" rel="noopener">'
    'Shreyas Urgunde</a></p>'
    '<div class="substack-center-container">'
        '<a class="substack-cta" href="https://economicshub.substack.com/" target="_blank" rel="noopener">'
            '<span class="substack-cta__label">Subscribe on Substack</span>'
            '<svg class="substack-cta__arrow" viewBox="0 0 16 16" fill="none" stroke="#FFFFFF" '
                'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M4.5 11.5 11.5 4.5M5.5 4.5h6v6"/>'
            '</svg>'
        '</a>'
    '</div>',
    unsafe_allow_html=True,
)

st.markdown('<div class="insti-rule"></div>', unsafe_allow_html=True)

nav = st.container(key="ehnav", horizontal=True, gap="medium")
for page in PAGES:
    with nav.container(key=f"ehnav-{page.url_path or 'weekly'}"
                           f"{'-current' if page.url_path == current.url_path or (page.url_path == 'rbi-sentinel' and current.url_path == RBI_ARCHIVE_PAGE.url_path) else ''}"):
        st.page_link(page, label=page.title)

# One box for all four pages: type what you want to see, land on the chart.
# The suggestions appear as the reader types and lie over the page, so nothing
# below moves until a chart is chosen. About has no charts to search, so the
# box would only be something to ignore there.
if current.url_path not in (ABOUT_PAGE.url_path, RBI_ARCHIVE_PAGE.url_path, "rbi-sentinel", "portfolio-lab"):
    with st.container(key="ehsearch"):
        components.html(_search_box_html(), height=_SEARCH_BOX_HEIGHT)

# Install delegated jump handling before the page emits its section links or targets.
components.html("<script>" + _SECTION_JUMP_JS + "</script>", height=0)

current.run()

# The chart a search result asked for, put on screen now the page has been
# built. ?chart=<slug> does the same thing from a link someone has kept.
_wanted = st.session_state.pop("_scroll_to", "") or st.query_params.get("chart", "")
if re.fullmatch(r"[a-z0-9-]{2,64}", _wanted or ""):
    components.html(_scroll_to_chart_html(_wanted), height=0)

# Last on every page, so nothing sits under it.
with st.container(key="ehfoot"):
    st.markdown(_footer_html(), unsafe_allow_html=True)
