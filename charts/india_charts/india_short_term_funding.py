"""India short-term funding issuance chart."""
from __future__ import annotations

from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.ticker as mticker
import pandas as pd

from charts.style import EconStyle
from data.fetchers.india_short_term_funding import (
    DEFAULT_PATH, FundingDataError, read_rows,
)

ISSUANCE_FILE = "19b_india_short_term_funding_raised.png"
HISTORY_MONTHS = 12
COLORS = {
    "T-Bill": EconStyle.CATEGORICAL_COLORS[0],
    "CD": EconStyle.CATEGORICAL_COLORS[5],
    "CP": EconStyle.CATEGORICAL_COLORS[2],
}


def _data(path=DEFAULT_PATH):
    frame = pd.DataFrame(read_rows(path))
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
    for column in (
        "tenor_days", "gross_issuance_cr", "outstanding_cr", "rate_low_pct",
        "rate_high_pct", "notified_cr", "bids_received_cr",
    ):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["month"] = frame["date"].dt.to_period("M")
    return frame.sort_values(["date", "instrument", "tenor_days"])


def _latest_issuance_months(frame, instruments):
    latest = {}
    for instrument in instruments:
        subset = frame.loc[frame.instrument == instrument].dropna(
            subset=["gross_issuance_cr"]
        )
        if subset.empty:
            raise FundingDataError(f"No usable {instrument} observations")
        latest[instrument] = subset.month.max()
    return latest


def _history(end, months=HISTORY_MONTHS):
    start = end - months + 1
    return pd.period_range(start, end, freq="M")


def _axis_style(ax):
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines["left"].set_color(EconStyle.RULE_LIGHT)
    ax.spines["bottom"].set_color(EconStyle.RULE_LIGHT)
    ax.grid(axis="y", color=EconStyle.GRID_COLOR, linewidth=.65, alpha=.8)
    ax.grid(axis="x", visible=False)
    ax.tick_params(axis="both", labelsize=EconStyle.FONT_SIZE_TICK, length=0, pad=7)
    ax.margins(x=0)


def _period_dates(periods):
    return periods.to_timestamp(how="start") + pd.Timedelta(days=14)


def _period_label(period):
    return period.strftime("%b ’%y")


def issuance_chart(frame, output_dir):
    latest = _latest_issuance_months(frame, ("T-Bill", "CD", "CP"))
    end = max(latest.values())
    periods = _history(end)
    issuance = frame.dropna(subset=["gross_issuance_cr"]).groupby(
        ["month", "instrument"]
    ).gross_issuance_cr.sum().unstack("instrument").reindex(periods)
    values = issuance / 100_000  # RBI reports ₹ crore; chart uses ₹ lakh crore.
    positions = _period_dates(periods)

    fig, ax = EconStyle.create_figure(size="wide")
    width, offset = 6.2, 7.0
    for instrument, shift in (("T-Bill", -offset), ("CD", 0), ("CP", offset)):
        series = values[instrument] if instrument in values else pd.Series(index=periods, dtype=float)
        ax.bar(
            positions + pd.to_timedelta(shift, unit="D"),
            series.to_numpy(), width=width, color=COLORS[instrument],
            label={"T-Bill": "Government T-bills", "CD": "Bank CDs", "CP": "Corporate CP"}[instrument],
            alpha=.96, edgecolor=EconStyle.BAR_EDGE_COLOR,
            linewidth=EconStyle.BAR_EDGE_WIDTH, zorder=3,
        )
    ax.set_ylabel("₹ lakh crore")
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_locator(mticker.MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda value, _: f"{value:g}"))
    tick_indices = list(range(0, len(periods), 3))
    if tick_indices[-1] != len(periods) - 1:
        tick_indices.append(len(periods) - 1)
    ticks = _period_dates(periods[tick_indices])
    ax.set_xticks(ticks)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b ’%y"))
    ax.set_xlim(positions[0] - pd.Timedelta(days=24), positions[-1] + pd.Timedelta(days=24))
    ax.legend(loc="upper left", ncol=3, frameon=False,
              fontsize=EconStyle.FONT_SIZE_ANNOTATION, handlelength=1.5, columnspacing=1.5)
    _axis_style(ax)
    if latest["CD"] == latest["CP"]:
        coverage = (f"T-bills {_period_label(latest['T-Bill'])}; "
                    f"CDs/CP {_period_label(latest['CD'])}")
    else:
        coverage = (f"T-bills {_period_label(latest['T-Bill'])}; "
                    f"CDs {_period_label(latest['CD'])}; "
                    f"CP {_period_label(latest['CP'])}")
    EconStyle.set_title(
        ax, "How Much Short-Term Funding Is Raised?",
        f"Monthly gross issuance · latest available: {coverage}",
    )
    EconStyle.add_top_rule(ax)
    EconStyle.add_source(
        fig, "RBI Bulletin Current Statistics; RBI T-bill auction results",
        f"{periods[0].strftime('%b %Y')}–{end.strftime('%b %Y')}",
    )
    fig.tight_layout(rect=[.025, .09, .98, .96])
    destination = Path(output_dir) / ISSUANCE_FILE
    EconStyle.save_chart(fig, destination)
    return destination


def generate(output_dir, path=DEFAULT_PATH):
    output_dir = Path(output_dir)
    try:
        frame = _data(path)
        if frame.empty:
            raise FundingDataError("Stored RBI funding history is empty")
        raised = issuance_chart(frame, output_dir)
    except (FundingDataError, OSError, ValueError, KeyError) as exc:
        print(f"   ⚠ Short-term funding issuance unavailable: {exc}")
        return []
    print(f"   ✓ Short-term funding issuance: {raised.name}")
    return [raised]
