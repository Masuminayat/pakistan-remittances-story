"""Render 4_Interactive_Web_Story/index.html from Secondary_Files/build_tools/web_template/index.template.html and copy the dashboard pictures.

The story text never holds a typed result. Every number is a placeholder such as {{q1.latest_fy_usd_mn|bn}}:
section and key of results.json, then a format. An unknown key or format stops the build.

    python -m src.build_web
"""
from __future__ import annotations

import html
import json
import math
import re

import pandas as pd

from . import style
from .paths import PROCESSED, RESULTS_JSON, SCREENSHOTS, TOOLS, WEB

TEMPLATE = TOOLS / "web_template" / "index.template.html"
IMAGES = WEB / "img"
PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_]+)\.([A-Za-z0-9_]+)\s*(?:\|\s*([a-z0-9]+)\s*)?\}\}")


def _num(v: float, digits: int, sign: bool = False) -> str:
    """Number with thousands separators and a real minus sign; never shows minus zero."""
    v = math.copysign(math.floor(abs(float(v)) * 10 ** digits + 0.5 + 1e-6) / 10 ** digits, float(v)) + 0.0   # same rule as num() in core.js
    v = v or 0.0
    return f"{v:{'+' if sign else ''},.{digits}f}".replace("-", "−")


def _ordinal(v: float) -> str:
    n = int(v)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _join(v: list) -> str:
    items = [str(x) for x in v]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


FORMATS = {
    "text": str,
    "bn": lambda v: _num(v / 1000, 1),                                       # US$ million → billion
    "f0": lambda v: _num(v, 0), "f1": lambda v: _num(v, 1), "f2": lambda v: _num(v, 2),
    "s0": lambda v: _num(v, 0, True), "s1": lambda v: _num(v, 1, True),
    "abs0": lambda v: _num(abs(v), 0), "abs1": lambda v: _num(abs(v), 1),
    "year": lambda v: str(int(v)),
    "month": lambda v: f"{pd.Timestamp(v):%B %Y}",
    "ord": _ordinal, "list": _join,
    "logpct": lambda v: _num(abs(math.exp(v / 100) - 1) * 100, 0),           # log points → size of the change in %
}


def render(template: str, results: dict) -> str:
    """Fill every placeholder; raise KeyError when a section, key or format does not exist."""
    def fill(m: re.Match) -> str:
        section, key, fmt = m.group(1), m.group(2), m.group(3) or "text"
        return html.escape(FORMATS[fmt](results[section][key]["value"]), quote=True)

    out = PLACEHOLDER.sub(fill, template)
    left = re.findall(r"\{\{.*?\}\}", out)
    if left:
        raise ValueError(f"placeholders not understood: {left}")
    return re.sub(r"FY\d{4}-\d{2}", r'<span class="nw">\g<0></span>', out)        # fiscal years never break across lines


def copy_pictures() -> int:
    """Dashboard screenshots as WebP for the gallery (about a third of the PNG size); returns how many."""
    from PIL import Image
    IMAGES.mkdir(parents=True, exist_ok=True)
    files = sorted(SCREENSHOTS.glob("pbi_*.png"))
    for old in set(IMAGES.glob("pbi_*.webp")) - {IMAGES / f"{f.stem}.webp" for f in files}:
        old.unlink()                                                              # pages that no longer exist
    for f in files:
        Image.open(f).convert("RGB").save(IMAGES / f"{f.stem}.webp", "WEBP", quality=88, method=6)
    return len(files)


def css_variables() -> str:
    """The colour variables of the page, written from src/style.py so that the web uses the same palette."""
    ink = style.INK
    pairs = {"pakistan": style.PAKISTAN, "navy": style.SEQ_BLUE[-1], "ink": ink["primary"], "muted": ink["secondary"],
             "grid": ink["grid"], "axis": ink["axis"], "surface": ink["surface"], "page": ink["page"]}
    return ":root {\n" + "".join(f"  --{k}: {v};\n" for k, v in pairs.items()) + "}\n"


def derived(results: dict) -> dict:
    """Small counts that the text needs and that follow directly from stored results or tables."""
    accuracy = pd.read_parquet(PROCESSED / "analysis_forecast_accuracy.parquet")
    from .seasonality import design
    total = pd.read_parquet(PROCESSED / "fact_pk_monthly.parquet").set_index("month").remit_total_usd_mn.dropna()
    months = design(total, "2005-01-01")
    before = months[months.pre_fitr >= 0.5]                      # the month that holds most of the 30 days before Eid-ul-Fitr
    return {"pre_fitr_years": {"value": len(before)}, "pre_fitr_above": {"value": int((before.y > 0).sum())},
            "ehi_changes": {"value": results["q7"]["ehi_last_year"]["value"] - results["q7"]["ehi_first_year"]["value"]},
            "backtest_months": {"value": accuracy.loc[accuracy.is_preferred, "n"].iloc[0]}}


def build() -> None:
    """Write 4_Interactive_Web_Story/index.html, 4_Interactive_Web_Story/css/palette.css and 4_Interactive_Web_Story/img/*.webp."""
    results = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    results["derived"] = derived(results)
    text = render(TEMPLATE.read_text(encoding="utf-8"), results)
    (WEB / "index.html").write_text(text, encoding="utf-8", newline="\n")
    (WEB / "css").mkdir(exist_ok=True)
    (WEB / "css" / "palette.css").write_text("/* Generated by build_tools/build_web.py from src/style.py. */\n" + css_variables(),
                                             encoding="utf-8", newline="\n")
    print(f"  index.html {len(text) / 1024:.0f} KB, {copy_pictures()} dashboard pictures")


if __name__ == "__main__":
    build()
