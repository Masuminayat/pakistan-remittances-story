"""One visual system for notebooks, Power BI (theme JSON) and the web story.

Palette = the dataviz skill's validated reference palette (scripts/validate_palette.js, run 2026-12-12):
* COUNTRY colours: Pakistan is always slot-1 blue and drawn thicker; every peer is the same neutral grey and is named by a label or a
  title next to the mark. A hue for India or Nepal would be one that already means a corridor (orange = Saudi Arabia, pink = USA).
  Only the South Asia composite, an own series next to Pakistan, has a hue (violet).
* CATEGORICAL is the validated hue order for things that are not countries or corridors (models, drivers, theme defaults).
* CORRIDOR colours never use blue (blue means Pakistan everywhere); 7 hues validated adjacent, light and dark;
  'Other' corridors are neutral grey.
* STATUS colours (traffic lights) are reserved for good/warning/serious/critical and always ship with icon + label.
Course link: L2a colour guidelines (colour-blind safety, reserve red for errors), L3a Gestalt similarity
(same entity → same colour across every view), L7 expressiveness (hue only for identity).
"""
from __future__ import annotations

PAKISTAN = "#257de0"

CATEGORICAL = [PAKISTAN, "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
CONTEXT_GREY = "#b3b3b3"      # peers and other context
HIGHLIGHT = CATEGORICAL[1]    # second series or marked months; never a country
COUNTRY_COLORS = {
    "PAK": PAKISTAN,
    **{k: CONTEXT_GREY for k in ("IND", "BGD", "LKA", "NPL", "EGY")},      # named by labels or titles, not by colour
    "SAS": "#666666",     # WB South Asia aggregate (excl. PAK): neutral, an aggregate is not an entity hue
    "PEER_COMPOSITE": CATEGORICAL[6],  # violet: PPP-weighted IND/BGD/LKA/NPL composite (WEO method)
    "G505": "#8c8c8c",    # IMF Emerging & Developing Asia (grey)
    "G400": "#b3b3b3",    # IMF Middle East & Central Asia (light grey)
}
COUNTRY_COLORS_DARK = {"PAK": "#338ced", **{k: "#7a7a7a" for k in ("IND", "BGD", "LKA", "NPL", "EGY")}, "SAS": "#9c9c9c", "PEER_COMPOSITE": "#9887ef", "G505": "#7a7a7a",
                       "G400": "#5c5c5c"}
COUNTRY_NAMES = {"PAK": "Pakistan", "IND": "India", "BGD": "Bangladesh", "LKA": "Sri Lanka", "NPL": "Nepal",
                 "EGY": "Egypt", "SAS": "WB South Asia aggregate (excl. Pakistan)",
                 "PEER_COMPOSITE": "South Asia peer composite (PPP-weighted IND, BGD, LKA, NPL)",
                 "G505": "IMF Emerging & Developing Asia", "G400": "IMF Middle East & Central Asia"}

CORRIDOR_ORDER = ["Saudi Arabia", "UAE", "UK", "USA", "Other GCC", "EU", "Malaysia"]
CORRIDOR_COLORS = dict(zip(CORRIDOR_ORDER, ["#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2",
                                             "#ec4647"]))
CORRIDOR_COLORS_DARK = dict(zip(CORRIDOR_ORDER, ["#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef",
                                                  "#eb6263"]))
OTHER_GREY = "#8c8c8c"

STATUS = {"good": "#0aac23", "warning": "#fbb315", "serious": "#f18a59", "critical": "#dc3c3d"}
STATUS_ICON = {"good": "●", "warning": "▲", "serious": "◆", "critical": "■"}

# Sequential (single hue, blue) and diverging (blue ↔ red, grey midpoint)
SEQ_BLUE = ["#cce3fd", "#b6d5f8", "#9dc8f7", "#84b9f3", "#6aabf1", "#519ced", "#338ced", "#257de0", "#2370cd",
            "#1b64be", "#1757ac", "#0f4a96", "#0e3d7e"]
DIVERGING = {"neg": "#ec4647", "mid": "#efefef", "pos": "#257de0"}

INK = {"primary": "#191919", "secondary": "#666666", "grid": "#e7e7e7", "axis": "#c2c2c2", "surface": "#ffffff",
       "page": "#f9f9f9"}
FONT = "Segoe UI"

# Power BI page furniture ("Emerald & Gold" design, user choice 2026-12-13). Never a data colour: gold and green only frame the page.
# The mockup's teal-blue #1f6f8b for Pakistan FAILED validate_palette.js (chroma 0.086 < 0.1: reads as grey), so Pakistan stays blue.
CHROME = {"sidebar": "#0b3d2e", "selected": "#14543f", "gold": "#c9a227", "nav": "#d9e6df", "nav_muted": "#a9c3b6", "page": "#f6f4ee",
          "card": "#ffffff", "border": "#e7e4da", "row": "#f0eee6", "title": "#1d2a24", "sub": "#6b7770", "note": "#4b5852",
          "foot": "#5f6a64", "chip": "#eaf3ee", "chip_text": "#0b5a3e"}

# Event annotations used on every remittance time-series (dates are first-of-month, sources in methodology.md)
EVENTS = [
    ("2008-09-01", "Global financial crisis"),
    ("2020-03-01", "COVID-19 shock"),
    ("2020-09-01", "Roshan Digital Accounts launched"),
    ("2022-07-01", "FX crisis / exchange-rate gap"),
]


def apply_matplotlib_style() -> None:
    """Recessive axes/grid, thin marks, system sans (marks-and-anatomy spec)."""
    import matplotlib as mpl
    mpl.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": [FONT, "DejaVu Sans", "Arial"],
        "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.edgecolor": INK["axis"], "axes.labelcolor": INK["secondary"], "axes.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True, "text.parse_math": False, "grid.color": INK["grid"], "grid.linewidth": 0.6,
        "xtick.color": INK["secondary"], "ytick.color": INK["secondary"], "lines.linewidth": 2,
        "legend.frameon": False, "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight",
        "figure.facecolor": INK["surface"], "axes.facecolor": INK["surface"],
        "axes.prop_cycle": mpl.cycler(color=CATEGORICAL[:6]),
    })


def source_note(fig, text: str) -> None:
    """Add the mandatory source line at the bottom-left of a matplotlib figure."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = fig.transFigure.inverted()
    y0 = min(a.get_tightbbox(r).transformed(inv).y0 for a in fig.axes)       # below tick labels / x-axis title
    x0 = min(a.get_tightbbox(r).transformed(inv).x0 for a in fig.axes)
    import textwrap
    width = max(60, int(fig.get_size_inches()[0] * 17))          # ~17 characters per inch at 8 pt
    fig.text(x0, y0 - 0.02, textwrap.fill(f"Source: {text}", width), ha="left", va="top", fontsize=8,
             color=INK["secondary"])


def line_width(iso3: str) -> float:
    """Pakistan is emphasised (thicker line); everything else uses the 2px default."""
    return 3.0 if iso3 == "PAK" else 1.6
