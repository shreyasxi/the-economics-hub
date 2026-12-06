"""RBI facility-level liquidity operations, rendered in the EconHub house style."""
from __future__ import annotations

import logging
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

from charts.style import EconStyle
from data.fetchers.rbi_liquidity import LiquidityDataError, read_rows

log = logging.getLogger(__name__)
CHART_FILE = "20b_india_liquidity_operations.png"
MONTHS_SHOWN = 12
CRORE_PER_LAKH_CRORE = 100_000


def liquidity_operations_data(rows: list[dict]) -> pd.DataFrame:
    """Keep actual RBI rows and the RBI-reported net figure; no smoothing."""
    if not rows:
        raise LiquidityDataError("No RBI WSS liquidity observations")
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
    frame["release_date"] = pd.to_datetime(frame["release_date"], errors="raise")
    if frame.date.duplicated().any():
        raise LiquidityDataError("Duplicate daily liquidity observations")
    numeric = ["variable_rate_repo_cr", "variable_rate_reverse_repo_cr", "msf_cr", "sdf_cr", "net_injection_cr"]
    for column in numeric:
        frame[column] = pd.to_numeric(frame[column], errors="raise") / CRORE_PER_LAKH_CRORE
        if not np.isfinite(frame[column]).all():
            raise LiquidityDataError(f"Non-finite RBI liquidity observation in {column}")
    for column in numeric[:-1]:
        if (frame[column] < 0).any():
            raise LiquidityDataError(f"Negative gross facility observation in {column}")
    frame = frame.sort_values("date").set_index("date")
    cutoff = frame.index.max() - pd.DateOffset(months=MONTHS_SHOWN)
    frame = frame.loc[frame.index >= cutoff].copy()
    if len(frame) < 7:
        raise LiquidityDataError("Fewer than seven observed days in the RBI liquidity window")
    # Explicit calendar index exposes missing observations as visual breaks.
    return frame.reindex(pd.date_range(frame.index.min(), frame.index.max(), freq="D"))


def render_liquidity_operations(frame: pd.DataFrame, output: str | Path) -> Path:
    if frame.empty or frame.index.isna().any():
        raise LiquidityDataError("Empty or invalid RBI liquidity chart window")

    dates = frame.index
    sdf = frame["sdf_cr"].to_numpy(dtype=float)
    vrrr = frame["variable_rate_reverse_repo_cr"].to_numpy(dtype=float)
    msf = frame["msf_cr"].to_numpy(dtype=float)
    vrr = frame["variable_rate_repo_cr"].to_numpy(dtype=float)
    net_absorption = -frame["net_injection_cr"].to_numpy(dtype=float)

    colors = EconStyle.CATEGORICAL_COLORS
    color_by_series = {
        "sdf": colors[2],
        "vrrr": colors[0],
        "msf": colors[5],
        "vrr": colors[7],
    }

    fig, ax = EconStyle.create_figure(size="wide")
    ax.fill_between(dates, 0, sdf, color=color_by_series["sdf"], alpha=.92,
                    linewidth=0, label="Standing deposit facility (SDF)", zorder=1)
    ax.fill_between(dates, sdf, sdf + vrrr, color=color_by_series["vrrr"], alpha=.9,
                    linewidth=0, label="Variable rate reverse repo (VRRR)", zorder=2)
    ax.fill_between(dates, 0, -vrr, color=color_by_series["vrr"], alpha=.86,
                    linewidth=0, label="Variable rate repo (VRR)", zorder=1)
    ax.fill_between(dates, -vrr, -(vrr + msf), color=color_by_series["msf"], alpha=.92,
                    linewidth=0, label="Marginal standing facility (MSF)", zorder=2)

    ax.plot(dates, net_absorption, color=EconStyle.INK, lw=1.65,
            linestyle=(0, (4.5, 3)), label="Net RBI absorption (+) / injection (−)",
            zorder=5, solid_capstyle="round")
    ax.axhline(0, color=EconStyle.INK, lw=1.1, zorder=4)
    ax.grid(axis="y", color=EconStyle.GRID_COLOR, lw=.7, alpha=.78, zorder=0)
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("₹ lakh crore · absorption (+), injection (−)")
    ax.set_xlabel("Date")
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=6, maxticks=8))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.yaxis.set_major_locator(mticker.MaxNLocator(nbins=7, steps=[1, 2, 2.5, 5, 10]))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda value, _: f"{value:,.1f}".replace("-", "−").rstrip("0").rstrip(".")))
    ax.tick_params(labelsize=EconStyle.FONT_SIZE_TICK, colors=EconStyle.TEXT_SECONDARY)

    observed = frame.dropna(subset=["net_injection_cr"])
    latest_date = observed.index.max()
    latest = float(-observed.loc[latest_date, "net_injection_cr"])
    latest_release = observed.loc[latest_date, "release_date"]
    ax.scatter([latest_date], [latest], s=25, color=EconStyle.INK,
               edgecolor="white", linewidth=.7, zorder=7)

    EconStyle.set_title(
        ax,
        "How Is the RBI Managing System Liquidity?",
        "Daily RBI facility activity and net cash supplied or absorbed",
    )
    EconStyle.add_top_rule(ax)
    ax.set_xlim(dates.min() - pd.Timedelta(days=3), dates.max() + pd.Timedelta(days=16))
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, .065),
               ncol=3, frameon=False, fontsize=EconStyle.FONT_SIZE_ANNOTATION,
               columnspacing=1.6, handlelength=2.2, handletextpad=.6)
    first = observed.index.min()
    last = observed.index.max()
    EconStyle.add_source(
        fig,
        "RBI Weekly Statistical Supplement, Table 8 · daily observations",
        f"{first:%d %b %Y}–{last:%d %b %Y} · latest issue {latest_release:%d %b %Y}",
    )
    fig.tight_layout(rect=[.035, .15, .965, .91])
    return EconStyle.save_chart(fig, Path(output) / CHART_FILE)


def generate(output: str | Path, path: str | Path | None = None) -> list[Path]:
    output = Path(output)
    target = output / CHART_FILE
    try:
        frame = liquidity_operations_data(read_rows(path) if path else read_rows())
        return [render_liquidity_operations(frame, output)]
    except (LiquidityDataError, OSError, ValueError) as exc:
        log.warning("RBI liquidity operations chart omitted: %s", exc)
        target.unlink(missing_ok=True)
        return []
