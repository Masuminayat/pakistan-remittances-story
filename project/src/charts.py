"""Shared matplotlib helpers so every static chart meets the quality bar:
insight title, labelled axes with units, source line, event annotations, labelled projections, fixed colours.
"""
from __future__ import annotations

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from . import style
from .paths import FIGURES

SOURCES = {
    "sbp": "State Bank of Pakistan, Workers' Remittances by country (monthly, US$ mn).",
    "sbp_fx": "State Bank of Pakistan, monthly average PKR/US$ exchange rate.",
    "sbp_cpi": "State Bank of Pakistan EasyData, national CPI (2007-08 and 2015-16 bases, spliced Jul 2016).",
    "wb": "World Bank, World Development Indicators (2026 release).",
    "owid": "Our World in Data (World Bank data), GDP per capita PPP, constant 2021 int'l $.",
    "weo": "IMF World Economic Outlook database, October 2026.",
}


def src(*keys: str) -> str:
    """Join source lines by key."""
    return " ".join(SOURCES[k] for k in keys)


def finish(fig, ax, title: str, ylabel: str, source: str, xlabel: str | None = None, subtitle: str | None = None):
    """Insight title (+ optional subtitle), axis labels with units, source line."""
    ax.set_title(title, loc="left", pad=22 if subtitle else 8)
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=style.INK["secondary"], va="bottom")
    ax.set_ylabel(ylabel)
    if xlabel is not None:
        ax.set_xlabel(xlabel)
    style.source_note(fig, source)


def events(ax, start=None, end=None, events=None, y=0.98, fontsize=7.5, min_gap_days=400):
    """Vertical dashed lines + labels for the project's shock events inside the visible range.
    An event closer than `min_gap_days` to the NEXT event gets its label on the left of its line (no overlap)."""
    ev = [(pd.Timestamp(d), lab) for d, lab in (events or style.EVENTS)
          if (start is None or pd.Timestamp(d) >= pd.Timestamp(start)) and (end is None or pd.Timestamp(d) <= pd.Timestamp(end))]
    for i, (t, label) in enumerate(ev):
        left = i + 1 < len(ev) and (ev[i + 1][0] - t).days < min_gap_days
        ax.axvline(t, color=style.INK["axis"], lw=0.8, ls="--", zorder=0)
        ax.text(t, y, label + " " if left else " " + label, transform=ax.get_xaxis_transform(), rotation=90,
                va="top", ha="right" if left else "left", fontsize=fontsize, color=style.INK["secondary"])


def year_events(ax, years_labels, y=0.98, fontsize=7.5):
    """Event markers on an annual (numeric year) axis: list of (year, label)."""
    for yr, label in years_labels:
        ax.axvline(yr, color=style.INK["axis"], lw=0.8, ls="--", zorder=0)
        ax.text(yr, y, " " + label, transform=ax.get_xaxis_transform(), rotation=90, va="top", ha="left",
                fontsize=fontsize, color=style.INK["secondary"])


def shade_projection(ax, start, end, label="IMF projection"):
    """Grey band + label for projected years."""
    ax.axvspan(start, end, color=style.INK["grid"], alpha=0.6, zorder=0, lw=0)
    ax.text(start, 0.02, f" {label}", transform=ax.get_xaxis_transform(), fontsize=8, color=style.INK["secondary"],
            va="bottom")


def year_axis(ax, interval=2):
    """Readable yearly date axis."""
    ax.xaxis.set_major_locator(mdates.YearLocator(interval))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))


def end_label(ax, x, y, text, color, dx=4, fontsize=8.5):
    """Direct label at the end of a line (text in ink, coloured marker carries identity)."""
    ax.plot([x], [y], "o", ms=4, color=color)
    ax.annotate(text, (x, y), xytext=(dx, 0), textcoords="offset points", va="center", fontsize=fontsize,
                color=style.INK["primary"])


def log_axis(ax, which: str = "y", ticks=None):
    """Log scale with plain-number tick labels (mathtext is disabled project-wide so 'US$' never italicises)."""
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter
    getattr(ax, f"set_{which}scale")("log")
    axis = ax.yaxis if which == "y" else ax.xaxis
    if ticks is not None:
        axis.set_major_locator(FixedLocator(ticks))
    axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    axis.set_minor_formatter(NullFormatter())


def save(fig, name: str) -> str:
    """Save to reports/figures/<name>.png and close; returns the relative path."""
    path = FIGURES / f"{name}.png"
    fig.savefig(path)
    plt.close(fig)
    return f"reports/figures/{name}.png"
