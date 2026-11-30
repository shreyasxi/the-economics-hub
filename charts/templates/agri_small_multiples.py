"""Compact, family-grouped small multiples for agricultural futures."""

from collections.abc import Mapping

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from matplotlib.lines import Line2D

from charts.style import EconStyle


AGRI_PANELS = (
    ("GRAINS & OILSEEDS", ("Wheat", "Corn", "Soybeans")),
    ("SOFT COMMODITIES", ("Coffee", "Sugar", "Cocoa")),
)

AGRI_COLORS = {
    "Wheat": "#1F5596",
    "Corn": "#C8620A",
    "Soybeans": "#0B8F82",
    "Coffee": "#9B1C31",
    "Sugar": "#6C4BA4",
    "Cocoa": "#697B2D",
}


def render_agri_small_multiples(
    series: Mapping[str, tuple[list, list]],
    title: str,
    subtitle: str,
    source: str,
    date_text: str | None = None,
):
    """Render six indexed futures as compact, independently scaled panels.

    ``series`` maps each commodity name to its dates and closing prices. Each
    series is rebased to 100 at its first close, so the header shows its
    trailing-period return while each panel keeps a readable local y-scale.
    """
    fig, axes = EconStyle.create_figure(size=(9.5, 5.8), nrows=2, ncols=3)
    fig.patch.set_facecolor(EconStyle.BACKGROUND)

    # Tight masthead to match the compact EconHub chart layout.
    fig.text(.045, .962, title, ha="left", va="top",
             fontsize=17, fontweight="bold", color="#000000",
             fontproperties=EconStyle._get_font("bold"))
    fig.text(.045, .915, subtitle, ha="left", va="top",
             fontsize=9.5, color="#202020",
             fontproperties=EconStyle._get_font("regular"))
    fig.add_artist(Line2D([.045, .985], [.882, .882],
                          transform=fig.transFigure,
                          color="#171717", linewidth=1.35))

    # The two family headers align with the rows, followed by compact panel
    # labels and a light charcoal divider directly above each plot.
    for row, (family, names) in enumerate(AGRI_PANELS):
        axes_row = axes[row]
        axes_row[0].text(-.01, 1.31, family, transform=axes_row[0].transAxes,
                         ha="left", va="bottom", fontsize=10.5,
                         fontweight="bold", color="#111111",
                         fontproperties=EconStyle._get_font("bold"),
                         clip_on=False)
        for col, name in enumerate(names):
            ax = axes_row[col]
            ax.set_facecolor(EconStyle.BACKGROUND)
            ax.text(.0, 1.08, name, transform=ax.transAxes,
                    ha="left", va="bottom", fontsize=10,
                    fontweight="bold", color="#111111",
                    fontproperties=EconStyle._get_font("bold"),
                    clip_on=False)

            item = series.get(name)
            if item is None:
                ax.set_visible(False)
                continue

            dates, closes = item
            values = np.asarray(closes, dtype=float)
            valid = np.isfinite(values) & (values > 0)
            values = values[valid]
            panel_dates = np.asarray(dates, dtype=object)[valid]
            if len(values) < 2:
                ax.set_visible(False)
                continue

            indexed = values / values[0] * 100
            ret = indexed[-1] - 100
            ax.text(1.0, 1.08, f"{ret:+.1f}%", transform=ax.transAxes,
                    ha="right", va="bottom", fontsize=10,
                    fontweight="bold", color=AGRI_COLORS[name],
                    fontproperties=EconStyle._get_font("bold"),
                    clip_on=False)

            ax.plot(panel_dates, indexed, color=AGRI_COLORS[name],
                    linewidth=2.35, solid_capstyle="round",
                    solid_joinstyle="round", zorder=3)
            ax.axhline(100, color="#656B70", linewidth=.8,
                       linestyle=(0, (3, 3)), alpha=.8, zorder=1)

            low = min(float(indexed.min()), 100.0)
            high = max(float(indexed.max()), 100.0)
            spread = max(high - low, 8.0)
            pad = spread * .12
            ax.set_ylim(low - pad, high + pad)
            ax.set_xlim(panel_dates[0], panel_dates[-1])
            ax.yaxis.set_major_locator(mticker.MaxNLocator(nbins=3))
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=4))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
            ax.tick_params(axis="both", labelsize=7.5, length=2.5,
                           color="#555B60", labelcolor="#33383D", pad=2)
            ax.grid(axis="y", color="#D6D6D6", linewidth=.55, zorder=0)
            ax.grid(axis="x", visible=False)
            for spine in ax.spines.values():
                spine.set_color("#454A4F")
                spine.set_linewidth(.55)

            if row == 0:
                ax.tick_params(axis="x", labelbottom=False)

    # Position the grid explicitly: this leaves room for panel labels while
    # keeping the last row close to the source footer.
    fig.subplots_adjust(left=.055, right=.985, top=.755, bottom=.09,
                        wspace=.22, hspace=.52)
    for y in (.817, .411):
        fig.add_artist(Line2D([.055, .985], [y, y],
                              transform=fig.transFigure,
                              color="#6B7075", linewidth=.55))
    EconStyle.add_source(fig, source, date_text=date_text)
    return fig
