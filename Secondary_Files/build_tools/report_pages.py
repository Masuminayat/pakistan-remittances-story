"""The five visible report pages, the hidden drill-through page and two tooltip pages of the Power BI report, as PBIR dicts.

Design "Emerald & Gold" (user choice, 2026-12-13). The green sidebar, the white cards and the gold bars are drawn into one background picture per
page by `report_art.py` from the boxes that each page lists under `cards`, `tiles`, `gold` and `rules`; the visuals lie on top without a frame.

Rules: native visuals only; Pakistan is always blue; green and gold never carry data; every chart has an insight title, axis titles and alt text;
every page has a source footer; numbers inside static titles are read from results.json or the processed tables.
"""
from __future__ import annotations

import calendar
import math

import pandas as pd

from . import style
from .paths import PROCESSED
from .pbir import (H, W, average, axis, button, color, error_bars, event_lines, field, filter_cmp, filter_in, gradient, group, live_text,
                   measure_color, measure_expr, number, obj, proj, rect, series_color, slicer, textbox, visual)
from .results import load

INK, C = style.INK, style.CHROME
RAIL = 236                                     # width of the green sidebar
X0, X1 = RAIL + 28, W - 28                     # content area
Y0, Y1 = 88, 866
GAP, CW, CH = 16, X1 - X0, Y1 - Y0
ROW, PILL = 44, 150                            # scorecard: height of one row, top of the first light (measured in Power BI Desktop)
RES = {s: {k: v["value"] for k, v in d.items()} for s, d in load().items() if s != "_meta"}
SBP = "State Bank of Pakistan, Workers' Remittances"
WB_SRC = "World Bank WDI; Our World in Data (GDP per capita, PPP)"
WEO_SRC = "IMF World Economic Outlook, October 2026; composite = PPP-weighted India, Bangladesh, Sri Lanka and Nepal (project calculation)"


def tbl(name: str) -> pd.DataFrame:
    """Processed table."""
    return pd.read_parquet(PROCESSED / f"{name}.parquet")


_D = [d for d, _ in style.EVENTS]                # same dates as the notebooks; the Roshan line is explained in the subtitle
EV = [(_D[0], "Global financial crisis", "left"), (_D[1], "COVID-19", "left"), (_D[2], "Roshan Digital Accounts"), (_D[3], "FX crisis", "right")]
RDA = "Line without label: Roshan Digital Accounts, Sep 2020"
NAMES = dict(zip(tbl("dim_country").iso3, tbl("dim_country").country))
GROUPS = {**style.CORRIDOR_COLORS, "All others": style.OTHER_GREY}
GROUP_COL = [series_color(c, "dim_corridor[chart_group]", h) for c, h in GROUPS.items()]
MAP_COL = [series_color(c, "dim_corridor[map_legend]", h) for c, h in GROUPS.items()]
CTRY_COL = [series_color(NAMES[k], "dim_country[country]", h) for k, h in style.COUNTRY_COLORS.items()]
ISO_COL = [series_color(k, "dim_country[iso3]", h) for k, h in style.COUNTRY_COLORS.items()]
FOCUS_COL = [obj(defaultColor=color(style.CONTEXT_GREY))] + [                   # one country against the rest
    series_color(NAMES[k], "dim_country[country]", style.PAKISTAN if k == "PAK" else style.CONTEXT_GREY) for k in ("PAK", "IND", "BGD", "LKA", "NPL", "EGY")]
LAST_WB = int(tbl("fact_macro_annual").query("indicator_code == 'BX.TRF.PWKR.DT.GD.ZS'").year.max())
LAST_FY = tbl("dim_fy").query("is_complete_remit_fy").sort_values("fy_end_year").fy_label.iloc[-1]
LAST_MACRO = int(tbl("fact_pk_monthly").dropna(subset=["cpi_yoy_pct"]).date_key.max())
TOP = filter_in("dim_corridor[is_top_level]", [True], "top")
PEERS = filter_in("dim_country[role]", ["Pakistan", "Peer"], "peers")
ACTUAL = filter_in("dim_date[is_actual_remit]", [True], "actual")
FULL_FY = filter_in("dim_fy[is_complete_remit_fy]", [True], "complete")
FY2001 = filter_cmp("dim_fy[fy_end_year]", 2, 2001, "fy2001")
FY_RANGE = (2000.5, 2026.5)                                                    # complete remittance FYs 2001-2026: no empty axis to 2030
FY_NUM, FY_AX = ("dim_fy[fy_end_year]", "Fiscal year"), "Fiscal year ending in June"
NOLEG, LEG = [obj(show=False)], [obj(show=True, position="Top", showTitle=False)]
VALUES = [obj(show=True, fontSize=10.0)]
THICK = [obj(strokeWidth=3)]
VIOLET = style.COUNTRY_COLORS["PEER_COMPOSITE"]
TINT = style.SEQ_BLUE[2]                         # the other years of a highlighted column chart
MONTH = dict(zip(calendar.month_abbr, calendar.month_name))                     # "Mar" → "March"
PAGE_ORDER = ["overview", "corridors", "drivers", "outlook", "health"]          # sidebar order = story order


def ordinal(n: int) -> str:
    """1 → 1st, 2 → 2nd, 3 → 3rd, 4 → 4th."""
    return f"{n}" + {1: "st", 2: "nd", 3: "rd"}.get(n, "th")


TT = {"visualTooltip": [obj(show=True, type="Canvas", section="tt_month")]}


def inn(box: tuple, top=10, side=12, bottom=8) -> tuple:
    """Area for a visual inside a white card."""
    x, y, w, h = box
    return x + side, y + top, w - 2 * side, h - top - bottom


def cols3(a: int, b: int) -> list[tuple]:
    """Three columns (x, width): a, b and the rest, with the standard gap."""
    return [(X0, a), (X0 + a + GAP, b), (X0 + a + b + 2 * GAP, CW - a - b - 2 * GAP)]


INFO = {                                         # the info panel: name → (left, top, height, heading, paragraphs)
    "sources": (28, 84, 300, "Data sources", [
        "State Bank of Pakistan: workers' remittances by corridor (monthly, from July 1972), PKR per US$ and consumer prices.",
        "World Bank, World Development Indicators: eight indicators for Pakistan and peers, and every indicator available for Pakistan.",
        "International Monetary Fund, World Economic Outlook, October 2026: history and projections to 2031.",
        "Our World in Data: inflation and GDP per capita (World Bank data).", "Natural Earth: map positions of host countries."]),
    "methods": (668, 84, 330, "How it was built", [
        "Python cleans every raw file and writes one star schema; this report only reads those tables.",
        "Eid effects: regression with month dummies and moving-holiday windows. Forecasts: SARIMA and Prophet, tested on the last 24 months and on earlier starting points.",
        "Economic Health Index: principal component analysis of growth rates and ratios; its direction is set by six indicators such as growth, inflation and debt.",
        "South Asia composite: IMF weighting method for India, Bangladesh, Sri Lanka and Nepal. The World Bank South Asia aggregate does not include Pakistan."]),
    "limits": (28, 430, 230, "Limits", [
        "Only formal channels are recorded; hawala and hundi are not.", "Correlations do not prove causes. Projections and forecasts are uncertain.",
        "SBP changed its corridor list in July 2018 and its method in July 2019, so long corridor comparisons need care.",
        "The health index shows macro stability, not living standards."]),
    "team": (668, 430, 230, "Team and course", [
        "Group: Jihad bil Data", "Zaheem Sajid, Masum Abbas, Asfaar Maham Ghazi",
        "DS-360 Data Visualization, Air University Islamabad, Fall 2026. Instructor: Dr. Faiza Qamar"])}


def info_panel(page: str) -> list[dict]:
    """Hidden overlay with sources, methods, limits and team; the sidebar button opens it with a bookmark."""
    back = rect("info_back", 0, 0, CW, CH, C["card"])
    back["visual"]["visualContainerObjects"].update({"background": [obj(show=True, color=color(C["card"]), transparency=0.0)],
                                                     "border": [obj(show=True, color=color(C["gold"]), radius=14.0)]})
    m = [back, textbox("info_head", 22, 14, 900, 60, [
        [("About this report", 17, C["title"], True)], [("Where the numbers come from, how they were made and what they cannot tell you", 10, C["sub"], False)]], tab=951)]
    for i, (n, (x, y, h, t, ps)) in enumerate(INFO.items()):
        m.append(textbox(f"info_{n}", x, y, 612, h, [[(t, 14, C["title"], True)]] + [z for p in ps for z in ([(" ", 4, C["sub"], False)], [(p, 11.5, C["note"], False)])], tab=952 + i))
    m += [live_text("info_asof", 30, CH - 70, 900, 30, "Data As Of", "Latest months covered by the data", size=11.0, bold=True, tab=956, z=2000),
          button("info_close", CW - 128, 18, 100, 36, "✕  Close", "Close the info panel", {"type": "Bookmark", "bookmark": f"bm_{page}_info_close"}, tab=957)]
    return group("info", X0, Y0, CW, CH, "Info panel", m)


def frame(page: str, title: str, question: str, source: str, width: int = 760) -> list[dict]:
    """Parts shared by every page: navigation, header, source footer, team line; on visible pages also the fiscal-year slicer, two buttons and the info panel."""
    state = lambda s: {"id": s}
    clear = lambda s: obj(state(s), show=True, fillColor=color(C["selected"]), transparency=100.0)       # the pill of the open page is in the picture
    nav = visual("nav", "pageNavigator", 18, 130, RAIL - 20, 270, objects={
        "layout": [obj(orientation=1, cellPadding=4)],
        "pages": [obj(showHiddenPages=False, showTooltipPages=False)],
        "text": [obj(show=True), obj(state("default"), fontColor=color(C["nav"]), fontSize=9.5, fontFamily=style.FONT, horizontalAlignment="left", leftMargin=44),
                 obj(state("hover"), fontColor=color("#ffffff")), obj(state("selected"), show=True, fontColor=color("#ffffff"), bold=True)],
        "fill": [clear("default"), obj(state("hover"), show=True, fillColor=color(C["selected"]), transparency=50.0), clear("selected")],
        "outline": [obj(show=False)]}, alt="Page navigation", z=3000, tab=900, frame=False)
    out = [
        textbox("brand", 12, 18, RAIL - 20, 84, [[("Pakistan's Remittances", 13.5, "#ffffff", True)], [("and South Asia, 2000–2031", 9, C["nav_muted"], False)]], z=3000, tab=901),
        nav,
        textbox("header", X0 - 6, 14, width, 66, [[(title, 19, C["title"], True)], [(question, 10.5, C["foot"], False)]], tab=1),
        textbox("source", X0 - 6, 868, CW, 28, [[("Source: " + source, 8.5, C["foot"], False)]], tab=800),
        textbox("team", 12, 858, RAIL - 20, 28, [[("Jihad bil Data · DS-360 · Fall 2026", 8.5, C["nav_muted"], False)]], z=3000, tab=902)]
    if page in PAGE_ORDER:
        out += [button("about", 18, 670, RAIL - 36, 36, "Sources and methods", "Open the info panel: sources, methods, limits and team",
                       {"type": "Bookmark", "bookmark": f"bm_{page}_info"}, tab=903, dark=True, margin=44),
                button("reset", 18, 710, RAIL - 36, 36, "Reset this page", "Reset the slicers on this page", {"type": "Bookmark", "bookmark": f"bm_{page}_reset"}, tab=904, dark=True, margin=44),
                slicer("fy", 14, 762, RAIL - 28, 72, "dim_fy[fy_label]", "Fiscal year", "Fiscal year for the highlighted numbers on every page", default=LAST_FY,
                       sync="fiscal_year", filters=[FULL_FY, FY2001], tab=905, dark=True)]
        out += info_panel(page)
    return out


def kpis(*items: tuple, w=150) -> list[dict]:
    """Small numbers at the top right. items = (measure, label)."""
    n = len(items)
    return [number(f"kpi{i}", X1 - (n - i) * w, 18, w, 62, m, lab, f"{lab}: single number", tab=3 + i) for i, (m, lab) in enumerate(items)]


def since(year: int) -> dict:
    """Month filter from January of a year."""
    return filter_cmp("dim_date[year]", 2, year, f"from{year}")


def years(a: int, b: int | None = None) -> list[dict]:
    """Calendar-year range filter."""
    return [filter_cmp("dim_year[year]", 2, a, "y0")] + ([filter_cmp("dim_year[year]", 4, b, "y1")] if b else [])


def closed(ref: str, name: str) -> dict:
    """Projection of a decomposition-tree level that is not opened yet."""
    return {k: v for k, v in proj(ref, name).items() if k != "active"}


def blue(measure: str) -> list[dict]:
    """Pakistan blue for a single measure series."""
    return one(measure, style.PAKISTAN)


def one(measure: str, hex_: str) -> list[dict]:
    """One colour for a chart with a single measure."""
    return [obj(defaultColor=color(hex_)), measure_color(measure, hex_)]


def no_filter(source: str, *targets: str) -> list[dict]:
    """Interactions switched off (e.g. a one-year slicer must not cut a trend chart to one point)."""
    return [{"source": source, "target": t, "type": "NoFilter"} for t in targets]


# The only clicks on one chart that may change another visual. All other pairs are off: a click on Nepal must not turn "Pakistan, % of GDP" into Nepal's
# number, and a concentration index of one single corridor would always be 10,000.
CROSS_FILTER = {("corridors", "map", "shares"), ("outlook", "ranked", "multiples")}


def interactions(page: dict) -> list[dict]:
    """Interactions of a page: the slicer rules written in the page plus 'off' for every chart pair that is not in CROSS_FILTER."""
    kind = {v["name"]: v["visual"]["visualType"] for v in page["visuals"] if "visual" in v and "parentGroupName" not in v}
    has_data = {v["name"] for v in page["visuals"] if v["name"] in kind and (v["visual"].get("query") or kind[v["name"]] == "shape")}
    sources = [n for n in kind if n in has_data and kind[n] not in {"slicer", "shape", "cardVisual"}]
    out = list(page.get("interactions", []))
    done = {(i["source"], i["target"]) for i in out}
    for s in sources:
        out += no_filter(s, *[n for n in kind if n in has_data and n != s and (page["name"], s, n) not in CROSS_FILTER and (s, n) not in done])
    return out


def line(name, x, y, w, h, cat, ys, xt, yt, title, alt, tab, colours, filters=None, sub=None, refs=None, legend=NOLEG,
         lines=THICK, container=None, start=None, end=None, sort=None, categorical=False, series=None, xrange=None) -> dict:
    """Line chart with the house formatting. ys = [(measure, label)]."""
    roles = {"Category": [proj(*cat)], "Y": [proj(f"[{m}]", lab) for m, lab in ys]}
    if series:
        roles["Series"] = [proj(*series)]
    va = {k: float(v) for k, v in (("start", start), ("end", end)) if v is not None}
    xa = {"start": float(xrange[0]), "end": float(xrange[1])} if xrange else {}           # stop a continuous axis at the last year
    o = {"categoryAxis": axis(xt, **({"axisType": "Categorical"} if categorical else {}), **xa), "valueAxis": axis(yt, **va),
         "legend": legend, "dataPoint": colours, "lineStyles": lines}
    if refs:
        o["xAxisReferenceLine"] = refs
    return visual(name, "lineChart", x, y, w, h, roles, o, title=title, subtitle=sub, alt=alt, tab=tab, filters=filters,
                  container=container, sort=sort)


def bars(name, kind, x, y, w, h, cat, ys, xt, yt, title, alt, tab, colours, filters=None, sub=None, sort=None, labels=True,
         tips=None, legend=NOLEG, series=None, categorical=False, refs=None, xrange=None) -> dict:
    """Bar/column chart with the house formatting (xt = category axis title, yt = value axis title)."""
    roles = {"Category": [proj(*cat)], "Y": [proj(f"[{m}]", lab) for m, lab in ys]}
    if series:
        roles["Series"] = [proj(*series)]
    if tips:
        roles["Tooltips"] = [proj(f"[{m}]", lab) for m, lab in tips]
    wide = {"maxMarginFactor": 50} if kind in ("barChart", "clusteredBarChart") else {}                  # room for long category names
    xa = {"start": float(xrange[0]), "end": float(xrange[1])} if xrange else {}           # stop a continuous axis at the last year
    o = {"categoryAxis": axis(xt, **({"axisType": "Categorical"} if categorical else {}), **wide, **xa), "valueAxis": axis(yt), "legend": legend,
         "dataPoint": colours}
    if labels:
        o["labels"] = VALUES
    if refs:
        o["xAxisReferenceLine"] = refs
    return visual(name, kind, x, y, w, h, roles, o, title=title, subtitle=sub, alt=alt, tab=tab, filters=filters, sort=sort)


def table(name, x, y, w, h, cols: list, alt, tab=0, title=None, size=9.0, widths=None, wrap=False, pad=3) -> dict:
    """Plain table. cols = [(field, label)]."""
    white = color(C["card"])                                # no banding: thin lines separate the rows
    vals = [obj(fontSize=size, wordWrap=wrap, backColorPrimary=white, backColorSecondary=white)]
    o = {"values": vals, "total": [obj(totals=False)], "columnHeaders": [obj(fontSize=size, wordWrap=wrap, fontColor=color(C["sub"]))],
         "grid": [obj(gridVertical=False, gridHorizontal=True, gridHorizontalColor=color(C["row"]), outlineColor=color(C["border"]), rowPadding=pad)]}
    if widths:
        refs = [proj(r)["queryRef"] for r, _ in cols]
        o["columnWidth"] = [obj({"metadata": q}, value=float(v)) for q, v in zip(refs, widths)]
    return visual(name, "tableEx", x, y, w, h, {"Values": [proj(r, lab) for r, lab in cols]}, o, title=title, alt=alt, tab=tab)


# ------------------------------------------------------------------------------------------------------- pages
def page_overview() -> dict:
    """Page 1 (Q1 and the scorecard): hero number, fiscal-year columns, corridors, peers, traffic lights, next year."""
    q2, q5, k = RES["q2"], RES["q5"], RES["kpi"]
    (xa, wa), (xb, wb), (xc, wc) = cols3(512, 402)
    top, low = 332, CH - 332 - GAP
    y2 = Y0 + top + GAP
    v = frame("overview", "Executive overview", "Q1: how large are remittances, and where does the economy stand?",
              "State Bank of Pakistan; World Bank WDI; IMF World Economic Outlook, October 2026. Project calculations.")
    v += kpis(("Remittances % GDP", f"% of GDP ({LAST_WB})"), ("PKR/USD (last month)", f"PKR per US$ ({k['pkr_depr_period'][:3]})"), ("CPI YoY %", f"CPI inflation ({k['cpi_period'][:3]})"), w=134)
    green = C["sidebar"]
    v += [live_text("hero_label", X0 + 14, Y0 + 14, 236, 24, "Hero Label", "Label of the large number: workers' remittances and fiscal year", hex_=C["sub"], tab=10),
          textbox("hero_usd", X0 + 12, Y0 + 74, 50, 40, [[("US$", 15, green, True)]], alt="US dollars", tab=11),
          number("hero", X0 + 62, Y0 + 38, 128, 82, "Latest FY Remittances (US$ bn)", None, "Workers' remittances in the chosen fiscal year, US$ billion", size=42.0, hex_=green, tab=12, align="center"),
          textbox("hero_bn", X0 + 190, Y0 + 74, 48, 40, [[("bn", 15, green, True)]], alt="billion", tab=13),
          live_text("hero_record", X0 + 14, Y0 + 120, 236, 28, "Hero Record", "Is the chosen fiscal year the record?", hex_=C["sub"], tab=14),
          live_text("hero_chip", X0 + 18, Y0 + 156, 196, 30, "Growth Chip", "Growth on the year before", hex_=C["chip_text"], bold=True, fill=C["chip"], tab=15),
          live_text("hero_note", X0 + 28, Y0 + 204, 220, 118, "Hero Note", "Multiple of the first fiscal year and the years of decline", hex_=C["note"], tab=16)]
    hero = bars("fy_total", "clusteredColumnChart", X0 + 262, Y0 + 10, wa + GAP + wb - 274, top - 18, ("dim_date[fy_end_year]", "Fiscal year"),
                [("Other FY Total (US$ bn)", "Other years"), ("Chosen FY Total (US$ bn)", "Chosen fiscal year")], FY_AX, "US$ billion", {"measure": "Title FY Totals"},
                "Column chart of remittances per fiscal year since FY2000-01, US$ billion; the chosen year is highlighted", 17,
                [measure_color("Other FY Total (US$ bn)", TINT), measure_color("Chosen FY Total (US$ bn)", style.PAKISTAN)], [filter_cmp("dim_date[fy_end_year]", 2, 2001, "fy2001")],
                "Fiscal-year totals since 2000 (Jul–Jun), US$ billion", labels=False, xrange=FY_RANGE)
    hero["visual"]["objects"]["labels"] = [obj(show=True, fontSize=10.0), obj({"metadata": "_Measures.Other FY Total (US$ bn)"}, showSeries=False)]
    hero["visual"]["objects"]["layout"] = [obj(clusteredGapOverlaps=True, clusteredGapSize=100)]          # one full-width column per year
    v.append(hero)
    v.append(bars("money", "barChart", *inn((xa, y2, wa, low - 78)), ("dim_corridor[chart_group]", "Corridor"), [("Corridor Share % (chosen FY)", "Share, %")], None, "Share of remittances, %",
                  {"measure": "Title Money"}, "Bar chart of the share of each corridor in the chosen fiscal year, percent", 20, GROUP_COL, [TOP], {"measure": "Subtitle Corridor Share"},
                  sort=[("[Corridor Share % (chosen FY)]", "Descending")]))
    v.append(textbox("money_note", xa + 24, Y1 - 74, wa - 44, 62, [[(
        f"Since {q2['base_fy_label']} Europe's share is up {q2['europe_share_change_pp']:.0f} points and the Gulf's down {abs(q2['gulf_share_change_pp']):.0f}: "
        "the money comes from more places than before.", 10, C["note"], False)]], tab=21))
    v.append(bars("peers", "barChart", *inn((xb, y2, wb, low - 78)), ("dim_country[country]", "Country"), [("Metric Value", "% of GDP")], None, "Remittances, % of GDP",
                  f"Dependence: Pakistan ranks {ordinal(q5[f'remit_gdp_pak_rank_{LAST_WB}'])} of 6", f"Bar chart of remittances as a share of GDP in {LAST_WB} for six countries; Pakistan highlighted", 22, FOCUS_COL,
                  [PEERS, filter_in("dim_year[year]", [LAST_WB], "latest")], f"Remittances, % of GDP, {LAST_WB}", sort=[("[Metric Value]", "Descending")]))
    v.append(textbox("peers_note", xb + 24, Y1 - 74, wb - 44, 62, [[("Pakistan depends more on remittances than India or Bangladesh, and far less than Nepal.", 10, C["note"], False)]], tab=23))
    # scorecard: names and values in one table, the lights as eight pills beside it
    v.append(live_text("score_title", xc + 14, Y0 + 10, wc - 28, 48, "Title Scorecard Short", "How many of the eight indicators are on track, to watch or on alert", size=13.0, bold=True, tab=30))
    v.append(textbox("score_sub", xc + 10, Y0 + 58, wc - 20, 28, [[("Eight indicators against public benchmarks", 10, C["sub"], False)]], tab=31))
    t = table("score", xc + 8, Y0 + 86, 246, 8 * ROW + 74, [("dim_kpi[kpi_name]", "Indicator"), ("[KPI Display]", "Latest")], "Table of eight macro indicators with their latest value", 32,
              size=9.5, widths=[182, 52], wrap=True, pad=13)
    t["visual"]["visualContainerObjects"]["visualTooltip"] = [obj(show=True, type="Canvas", section="tt_kpi")]
    v.append(t)
    for i, r in enumerate(tbl("dim_kpi").sort_values("sort_order").itertuples()):
        v.append(live_text(f"s_{r.kpi_id}", xc + wc - 108, Y0 + PILL + i * ROW, 94, 28, "KPI Status Label", f"{r.kpi_name}: traffic-light status", size=9.5, bold=True, tab=33 + i,
                           fill_measure="KPI Colour", text_measure="KPI Text Colour", align="center", filters=[filter_in("dim_kpi[kpi_id]", [r.kpi_id], "kpi")]))
    v.append(textbox("score_key", xc + 10, Y0 + 164 + 8 * ROW, wc - 20, 48, [[("● On track · ▲ Watch · ■ Alert: an icon and a word, never colour alone. Point at a row for its rule.", 9, C["sub"], False)]], tab=45))
    tile = (xc + 14, Y1 - 184, wc - 28, 168)
    v += [live_text("next_head", tile[0] + 12, tile[1] + 14, tile[2] - 24, 30, "Next FY Heading", "Heading of the forecast tile", size=11.0, hex_=C["gold"], bold=True, tab=46),
          number("next", tile[0] + 16, tile[1] + 46, tile[2] - 32, 58, "Next FY Forecast (US$ bn)", None, "Forecast of remittances in the next fiscal year, US$ billion", size=25.0, hex_="#ffffff", tab=47),
          live_text("next_note", tile[0] + 12, tile[1] + 108, tile[2] - 24, 52, "Next FY Note", "Fiscal year and growth of the forecast", hex_=C["nav"], tab=48)]
    return {"name": "overview", "title": "Overview", "visuals": v, "story": True, "defaults": ["fy"], "interactions": no_filter("fy", "kpi0", "kpi1", "kpi2", "peers", "score"),
            "cards": [(X0, Y0, wa + GAP + wb, top), (xa, y2, wa, low), (xb, y2, wb, low), (xc, Y0, wc, CH)], "tiles": [tile],
            "gold": [(X0 + 18, Y0 + 208, 66), (xa + 18, Y1 - 68, 44), (xb + 18, Y1 - 68, 44)]}


def page_corridors() -> dict:
    """Page 2 (Q2 and Q3): map, shares, concentration, Eid heatmap and Eid effects."""
    q, e = RES["q2"], RES["q3"]
    wa, w = 452, 378                                   # a wide map: every host country from the USA to Malaysia, bubbles side by side
    xa, xb, xc = X0, X0 + wa + GAP, X0 + wa + w + 2 * GAP
    wc, top = X1 - xc, 304
    y2 = Y0 + top + GAP
    low, hw, eid_h = Y1 - y2, wa + w + GAP, 250
    y3 = y2 + eid_h + GAP
    v = frame("corridors", "Corridors & Eid", "Q2: which host countries send the most?   Q3: how do Ramadan and Eid move the months?",
              SBP + "; map positions from Natural Earth; Eid dates from the Umm al-Qura calendar (Pakistan may differ by a day).", 830)
    v += kpis(("Top Corridor", "Largest corridor"), ("Top-3 Share %", "Top three corridors"), ("HHI", "Concentration (HHI)"))
    v.append(visual("map", "azureMap", *inn((xa, Y0, wa, top)), {
        "Category": [proj("dim_corridor[map_group]", "Corridor")], "Y": [average("dim_corridor[map_lat]", "Latitude")],
        "X": [average("dim_corridor[map_lon]", "Longitude")], "Series": [proj("dim_corridor[map_legend]", "Colour")],
        "Size": [proj("[Map Remittances (US$ mn)]", "US$ mn")], "Tooltips": [proj("[Map Members]", "Countries (US$ mn)")]},
        {"mapControls": [obj(autoZoom=False, centerLatitude=23.0, centerLongitude=18.0, zoom=0.25, defaultStyle="grayscale_light", showStylePicker=False,
                             showNavigationControls=False, showSelectionControl=False, worldWrap=False)],
         "bubbleLayer": [obj(show=True, sizeByValue=True, minBubbleRadius=3, maxRadius=7, bubbleStrokeWidth=1, mapTransparency=10.0)],
         "legend": [obj(show=False)], "dataPoint": MAP_COL},
        title={"measure": "Title Corridors"}, subtitle="Colours as in the next chart; point at a bubble for its countries",
        alt="Map of host countries; bubble size is remittances to Pakistan in the chosen fiscal year", filters=[filter_in("dim_corridor[map_include]", [True], "map")], tab=10))
    v.append(bars("shares", "hundredPercentStackedColumnChart", *inn((xb, Y0, w, top)), FY_NUM, [("Corridor Remittances (US$ bn)", "US$ bn")], FY_AX, "Share of remittances",
                  f"Since {q['base_fy_label']} Europe's share rose by {q['europe_share_change_pp']:.0f} points; the Gulf's {'fell' if q['gulf_share_change_pp'] < 0 else 'rose'} by {abs(q['gulf_share_change_pp']):.0f}",
                  "100 percent stacked columns of corridor shares per fiscal year", 11, GROUP_COL, [TOP, FY2001, FULL_FY], labels=False,
                  legend=[obj(show=True, position="Right", showTitle=False, fontSize=8.5)], series=("dim_corridor[chart_group]", "Corridor"), xrange=FY_RANGE))
    v.append(line("hhi", *inn((xc, Y0, wc, top)), FY_NUM, [("HHI", "HHI")], FY_AX, "HHI, 0–10,000",
                  f"Concentration (HHI) moved from {q['hhi_base']:,.0f} to {q['hhi_latest']:,.0f}", "Line chart of the corridor concentration index per fiscal year", 12, blue("HHI"), [FY2001, FULL_FY],
                  f"Higher = fewer countries matter. Top three: {q['top3_base_pct']:.0f}% then, {q['top3_latest_pct']:.0f}% now. New corridors reported from July 2018 lower it slightly", start=0, xrange=FY_RANGE))
    v.append(visual("heat", "pivotTable", *inn((xa, y2, hw, low)), {
        "Rows": [proj("dim_date[fy_label]", "Fiscal year")], "Columns": [proj("dim_date[month_short]", "Month")], "Values": [proj("[Heatmap Label]", "Deviation, %")]},
        {"grid": [obj(rowPadding=0, gridVertical=False, gridHorizontal=False)], "values": [obj(fontSize=9.0), gradient("Deviation from Trend %", "Heatmap Label")],
         "subTotals": [obj(rowSubtotals=False, columnSubtotals=False)], "columnHeaders": [obj(fontSize=9.0, autoSizeColumnWidth=False, alignment="Center")], "rowHeaders": [obj(fontSize=9.0)],
         "columnWidth": [obj({"metadata": "_Measures.Heatmap Label"}, value=58.0), obj({"metadata": "dim_date.fy_label"}, value=82.0)],
         "columnFormatting": [obj({"metadata": "_Measures.Heatmap Label"}, alignment="Center")]},
        title="Remittances rise before Eid, and Eid comes about 11 days earlier each year", subtitle="Deviation from trend, %. F = Eid-ul-Fitr, A = Eid-ul-Adha. Blue above trend, red below",
        alt="Heatmap matrix of monthly deviation from trend by fiscal year, with Eid months marked F and A", filters=[filter_cmp("dim_date[fy_end_year]", 2, 2006, "fy2006"), ACTUAL], tab=13))
    eid = bars("eid", "clusteredBarChart", *inn((xc, y2, wc, eid_h)), ("analysis_eid_effects[effect_label]", "30-day window"), [("Eid Effect %", "Effect, %")], None, "Effect of a month inside the window, %",
               {"measure": "Title Eid"}, "Bar chart of the estimated Eid effects on remittances with 95 percent confidence intervals", 14, blue("Eid Effect %"), sub="30-day windows; thin lines = 95% confidence interval",
               sort=[("[Eid Effect %]", "Descending")], tips=[("Eid Effect Low %", "95% low"), ("Eid Effect High %", "95% high")], labels=False)
    eid["visual"]["objects"]["error"] = error_bars("Eid Effect %", "Eid Effect Low %", "Eid Effect High %")
    v.append(eid)
    v.append(bars("profile", "columnChart", *inn((xc, y3, wc, Y1 - y3)), ("dim_date[month_short]", "Month"), [("Deviation from Trend %", "Deviation, %")], None, "Average, %",
                  f"{MONTH[e['raw_peak_month']]} is the highest month, {MONTH[e['raw_trough_month']]} the lowest", "Column chart of the average deviation from trend by calendar month", 15,
                  blue("Deviation from Trend %"), sub="Average deviation from trend since 2005", sort=[("dim_date[month_short]", "Ascending")], labels=False))
    return {"name": "corridors", "title": "Corridors & Eid", "visuals": v, "story": True, "defaults": ["fy"], "interactions": no_filter("fy", "shares", "hhi", "heat", "eid", "profile"),
            "cards": [(xa, Y0, wa, top), (xb, Y0, w, top), (xc, Y0, wc, top), (xa, y2, hw, low), (xc, y2, wc, eid_h), (xc, y3, wc, Y1 - y3)]}


def page_drivers() -> dict:
    """Page 3 (Q4): remittance growth against the rupee and inflation."""
    q = RES["q4"]
    (xa, wa), (xb, wb), (xc, wc) = cols3(481, 481)
    top = 381
    y2, low = Y0 + top + GAP, CH - top - GAP
    gap_pct = 100 * (math.exp(q["gap_main_avg"] / 100) - 1)                    # log points → percent
    v = frame("drivers", "Macro drivers", "Q4: do remittances respond to a weaker rupee and to inflation?", SBP + ", PKR per US$ and consumer prices; notebook 04. Correlation is not causation.", 720)
    v.append(slicer("driver", X1 - 396, 10, 210, 70, "analysis_lag_correlation[driver]", "Macro driver", "Choose PKR depreciation or CPI inflation", default="PKR depreciation", tab=3))
    v.append(slicer("lag", X1 - 170, 10, 170, 70, "param_lag[Lag (months)]", "Lag (months)", "Choose by how many months the driver leads", default=0, tab=4))
    month, growth = ("dim_date[date]", "Month"), "Remittance Growth (log pts)"
    v.append(visual("scatter", "scatterChart", *inn((xa, Y0, wa, top)), {
        "Category": [proj("dim_date[year_month]", "Month")], "X": [proj("[Lagged Driver (log pts)]", "Driver")], "Y": [proj(f"[{growth}]", "Remittance growth")]},
        {"categoryAxis": axis("Driver, 12-month change (log points, about %)"), "valueAxis": axis("Remittance growth, log points"),
         "trend": [obj(show=True, lineColor=color(INK["secondary"]), style="dashed")], "dataPoint": [obj(defaultColor=color(style.PAKISTAN))], "bubbles": [obj(bubbleSize=-15)], "legend": NOLEG},
        title={"measure": "Title Sensitivity"}, subtitle="One dot per month; 12-month changes in log points (about %); dashed line = linear trend",
        alt="Scatter chart of remittance growth against the lagged macro driver with a trend line", filters=[since(2009), ACTUAL], tab=10))
    v.append(bars("lagcorr", "columnChart", *inn((xb, Y0, wb, top)), ("analysis_lag_correlation[lag_months]", "Lag"), [("Lag Correlation r", "Correlation r")], "Months by which the driver leads", "Correlation r",
                  "Correlation at each lag, from 0 to 6 months", "Column chart of the correlation at lags of 0 to 6 months", 11, blue("Lag Correlation r"), sub="Follows the driver slicer; point at a column for the Newey–West p-value",
                  sort=[("analysis_lag_correlation[lag_months]", "Ascending")], tips=[("Lag Correlation p (HAC)", "p-value (HAC)")], categorical=True))
    v.append(line("context", *inn((xa, y2, wa, low)), month, [("PKR Depreciation YoY %", "PKR depreciation"), ("CPI YoY %", "CPI inflation")], "Month", "Change on a year earlier, %",
                  "The rupee and prices moved most in the crisis of 2022–23", "Line chart of rupee depreciation and consumer price inflation, percent on a year earlier", 12,
                  [measure_color("PKR Depreciation YoY %", style.HIGHLIGHT), measure_color("CPI YoY %", INK["secondary"])], [since(2009), filter_cmp("dim_date[date_key]", 4, LAST_MACRO, "macro")],
                  "Context: the two drivers, % on a year earlier", event_lines([EV[1], EV[3]]), LEG, [obj(strokeWidth=2)], TT))
    v.append(line("rolling", *inn((xb, y2, wb, low)), month, [("Rolling Correlation 36M", "36-month r")], "End of the 36-month window", "Correlation r",
                  f"The link is not stable: r runs from {q['rolling_r_min']:.2f} to {q['rolling_r_max']:.2f}", "Line chart of the 36-month rolling correlation", 13, blue("Rolling Correlation 36M"),
                  [since(2009)], "36-month rolling correlation, remittance growth vs PKR depreciation", event_lines([EV[1], EV[3]]), lines=[obj(strokeWidth=2)]))
    v.append(live_text("fy_title", xc + 14, Y0 + 10, wc - 28, 50, "Title Chosen FY", "Fiscal year of the three numbers below", size=13.0, bold=True, tab=20))
    for i, (m, lab) in enumerate([("YoY %", "Remittances, change on the year before"), ("PKR Depreciation YoY %", "PKR depreciation, end of the year"), ("CPI YoY %", "CPI inflation, end of the year")]):
        v.append(number(f"fy{i}", xc + 18, Y0 + 66 + i * 70, wc - 36, 64, m, lab, f"{lab}: single number for the chosen fiscal year", size=19.0, tab=21 + i))
    small = [(" ", 4, C["sub"], False)]
    r = lambda t, k: [(t + ":  ", 10.5, C["note"], False), (f"r = {q[k]:.2f}".replace("-", "−"), 10.5, C["title"], True)]
    v.append(textbox("stable", xc + 12, Y0 + 300, wc - 24, 190, [
        [("Much of the link is one crisis", 13, C["title"], True)], [("Correlation with PKR depreciation, no lag", 10, C["sub"], False)], small,
        r("All months", "fx_r_lag0"), r("Without 2022 and 2023", "fx_r_lag0_excl_2022_23"), r("Before 2020", "fx_r_lag0_pre2020"),
        [(f"Before 2020 it is not significant (p = {q['fx_p_lag0_pre2020']:.2f}).", 10, C["sub"], False)]], tab=25))
    v.append(textbox("crisis", xc + 24, Y0 + 516, wc - 40, 246, [
        [("The crisis window", 13, C["title"], True)], [("July 2022 to September 2023", 10, C["sub"], False)], small,
        [(f"Official inflows were on average about {abs(gap_pct):.0f}% lower than depreciation and inflation would suggest.", 10.5, C["note"], False)], small,
        [("Some money may have moved to informal channels such as hundi. These data cannot prove it.", 10.5, C["note"], False)]], tab=26))
    return {"name": "drivers", "title": "Macro drivers", "visuals": v, "story": True, "defaults": ["fy", "driver", "lag"],
            "interactions": no_filter("fy", "scatter", "lagcorr", "context", "rolling", "driver", "lag") + no_filter("lag", "lagcorr", "rolling", "context", "fy0", "fy1", "fy2")
            + no_filter("driver", "rolling", "context", "fy0", "fy1", "fy2"),
            "cards": [(xa, Y0, wa, top), (xb, Y0, wb, top), (xa, y2, wa, low), (xb, y2, wb, low), (xc, Y0, wc, CH)], "gold": [(xc + 18, Y0 + 522, 190)], "rules": [(xc + 18, Y0 + 286, wc - 36)]}


def page_outlook() -> dict:
    """Page 4 (Q5 and Q6): peers today, IMF outlook to 2031."""
    (xa, wa), (xb, wb), (xc, wc) = cols3(481, 481)
    top = 381
    y2, low = Y0 + top + GAP, CH - top - GAP
    yrs, wb_set, weo = years(2000, LAST_WB), filter_in("dim_metric[dataset]", ["World Bank / OWID"], "wb"), filter_in("dim_metric[dataset]", ["IMF WEO"], "weo")
    growth_only = filter_in("dim_metric[metric_name]", ["Real GDP growth, % (IMF)"], "growth")
    cat, ctry, val = ("dim_year[year]", "Year"), ("dim_country[country]", "Country"), [("Metric Value", "Value")]
    v = frame("outlook", "South Asia & IMF outlook", "Q5: how does Pakistan compare with its neighbours and Egypt?   Q6: what does the IMF expect to 2031?", WB_SRC + "; " + WEO_SRC + ".", 800)
    v.append(slicer("metric", X1 - 456, 10, 220, 70, "dim_metric[metric_name]", "Peer indicator (top row)", "Choose the indicator for the peer comparison", default="Remittances, % of GDP", filters=[wb_set], tab=3))
    v.append(slicer("imf", X1 - 220, 10, 220, 70, "dim_metric[metric_name]", "IMF indicator (second chart)", "Choose the indicator of the second IMF chart", default="CPI inflation, % (IMF)", filters=[weo], tab=4))
    multi = line("multiples", *inn((xa, Y0, wa, top)), cat, val, "Year", {"measure": "Selected Unit"}, {"measure": "Title Multiples"}, "Small multiples: one line chart per country for the selected indicator since 2000",
                 10, ISO_COL, [PEERS] + yrs, lines=[obj(strokeWidth=2)], series=("dim_country[iso3]", "Code"))
    # Power BI rejects one column in both the legend and the small multiples: names make the panels, codes the colours.
    multi["visual"]["query"]["queryState"]["Rows"] = {"projections": [proj(*ctry)]}
    multi["visual"]["objects"]["smallMultiplesLayout"] = [obj(rowCount=2, columnCount=3, gridLineColor=color(C["border"]))]
    v.append(multi)
    v.append(bars("ranked", "barChart", *inn((xb, Y0, wb, top)), ctry, [("Metric Value (peer year)", "Value")], None, {"measure": "Selected Unit"}, {"measure": "Title Peers"},
                  "Ranked bar chart of the six countries on the selected indicator; Pakistan highlighted", 11, FOCUS_COL, [PEERS], {"measure": "Subtitle Peers"},
                  [("[Metric Value (peer year)]", "Descending")], tips=[("Rank (peer year)", "Rank (1 = best)")]))
    six = table("six", *inn((xc, Y0, wc, top)), [("dim_metric[metric_name]", "Indicator"), ("[Pakistan Value (peer year)]", "Pakistan"), ("[Peer Average (peer year)]", "Peers"), ("[Rank (peer year)]", "Rank")],
                "Table of the six indicators: Pakistan, peer average and Pakistan's rank", 12, title="Pakistan against the average of its five peers", size=9.0, widths=[108, 54, 58, 42], wrap=True, pad=3)
    six["visual"]["visualContainerObjects"]["subTitle"] = [obj(show=True, text=measure_expr("Subtitle Six"), titleWrap=True)]
    six["filterConfig"] = {"filters": [wb_set]}
    v.append(six)
    names = {"Pakistan Actual": style.PAKISTAN, "Pakistan Projection": style.PAKISTAN, "South Asia Composite Actual": VIOLET, "South Asia Composite Projection": VIOLET}
    styles = THICK + [obj({"metadata": f"_Measures.{n}"}, lineStyle="dashed" if "Projection" in n else "solid") for n in names]

    def weo_line(name, x, w, filt, tab, what):
        """Pakistan and the composite: actual values solid, projections dashed."""
        labels = [(n, n.replace(" Actual", " (actual)").replace(" Projection", "").replace("Composite", "composite")) for n in names]
        return line(name, *inn((x, y2, w, low)), cat, labels, "WEO year", {"measure": "Selected Unit"}, {"measure": "Title Outlook"},
                    f"Line chart of {what} in Pakistan and the South Asia composite: actual values solid, IMF projections dashed, to 2031", tab, [measure_color(n, h) for n, h in names.items()], years(2010) + [filt],
                    "Blue = Pakistan, violet = South Asia composite. Solid = actual, dashed = IMF projection", event_lines([("2022", "FX crisis", "left"), ("2025.5", "Projections start", "right")], True), NOLEG, styles)
    v.append(weo_line("growth", xa, wa, growth_only, 13, "real GDP growth"))
    v.append(weo_line("second", xb, wb, weo, 14, "the chosen IMF indicator"))
    v.append(bars("avg", "barChart", *inn((xc, y2, wc, low)), ("dim_country[country]", "Economy"), [("WEO Avg 2026-31", "Average 2026–31")], None, "% per year", f"Pakistan is {ordinal(RES['q6']['growth_rank_pak_of6'])} of 6 in projected growth",
                  "Ranked bar chart of projected average growth from 2026 to 2031 by economy", 15, CTRY_COL, [growth_only, filter_in("dim_country[iso3]", ["PAK", "IND", "BGD", "LKA", "NPL", "EGY"], "econ")],
                  "Real GDP growth, average of the IMF projections 2026–2031", [("[WEO Avg 2026-31]", "Descending")]))
    return {"name": "outlook", "title": "South Asia & IMF outlook", "visuals": v, "story": True, "defaults": ["fy", "metric", "imf"],
            "interactions": no_filter("metric", "growth", "second", "avg", "six", "imf") + no_filter("imf", "growth", "avg", "multiples", "ranked", "six", "metric")      # two indicator filters
            + no_filter("six", "multiples", "ranked", "growth", "second", "avg") + no_filter("fy", "multiples", "growth", "second", "avg", "metric", "imf"),                # would leave nothing
            "cards": [(x, y, w, h) for y, h in ((Y0, top), (y2, low)) for x, w in ((xa, wa), (xb, wb), (xc, wc))]}


def page_health() -> dict:
    """Page 5 (Q7 and the forecast)."""
    q, fc, model, cat = RES["q7"], RES["forecast"], "analysis_forecast_accuracy[model]", ("dim_year[year]", "Year")
    (xa, wa), (xb, wb), (xc, wc) = cols3(400, 562)
    top = 381
    y2, low = Y0 + top + GAP, CH - top - GAP
    crises = event_lines([("2009", "Financial crisis", "right"), ("2020", "COVID-19", "left", "above"), ("2023", "FX crisis", "right")], True)
    v = frame("health", "Health index & forecast", "Q7: can about 1,500 indicators become one index?   And where are remittances heading?",
              "World Bank WDI, 2000–2024; " + SBP + "; notebooks 07 and 08. Index and forecast are project calculations, not official figures.", 690)
    v += [number("kpi0", X1 - 592, 18, 116, 62, "Health Index (chosen year)", "Health index", "Economic Health Index in the chosen year, 0 to 100", tab=3),
          number("kpi1", X1 - 472, 18, 152, 62, "Next FY Forecast (US$ bn)", "Next fiscal year", "Forecast for the next fiscal year, US$ billion", tab=4),
          number("kpi2", X1 - 318, 18, 152, 62, "Second FY Forecast (US$ bn)", "The year after", "Forecast for the fiscal year after next, US$ billion", tab=5)]
    v.append(slicer("model", X1 - 152, 10, 152, 70, model, "Forecast model", "Choose SARIMA or Prophet", default=fc["preferred_model"], filters=[filter_in(model, ["SARIMA", "Prophet"], "models")], tab=6))
    v.append(line("ehi", *inn((xa, Y0, wa, top)), cat, [("Economic Health Index", "Index")], "Year", "Index, 0–100", {"measure": "Title EHI"}, "Line chart of the Economic Health Index, 2000 to 2024", 10,
                  blue("Economic Health Index"), years(2000, q["ehi_last_year"]), f"First principal component of {q['n_kept_r095']} growth rates and ratios; higher = more stable, not richer", crises, start=0, end=100, xrange=(2000, 2028)))
    ld = bars("loadings", "barChart", *inn((xb, Y0, wb, top)), ("pca_features[short_name]", "Indicator"), [("Loading", "Loading on PC1")], None, "Loading on PC1", "Debt and unemployment pull the index down; investment and saving push it up",
              "Bar chart of the nine indicators with the largest absolute loading on the first component", 11,
              [obj(defaultColor=color(style.PAKISTAN)), obj({"data": [{"dataViewWildcard": {"matchingOption": 1}}]}, fill={"solid": {"color": measure_expr("Loading Colour")}})],
              [filter_in("pca_loadings[component]", ["PC1"], "pc1"), filter_cmp("pca_loadings[abs_rank]", 4, 9, "top9")],
              f"The nine strongest of {q['n_kept_r095']} indicators (from {q['n_indicators_input']:,}); PC1 explains {q['pc1_var_pct']:.0f}% of the variance. Blue = with the index, red = against it",
              sort=[("[Loading]", "Descending")], labels=False)
    ld["visual"]["objects"]["categoryAxis"] = [obj(show=True, showAxisTitle=False, maxMarginFactor=65, fontSize=9.0)]
    v.append(ld)
    v.append(line("dev", *inn((xc, Y0, wc, top)), cat, [("Development Index", "Index")], "Year", "Index, 0–100", {"measure": "Title Development"}, "Line chart of the long-run development index, 2000 to 2024", 12,
                  one("Development Index", style.OTHER_GREY), years(2000, q["ehi_last_year"]), f"The same method on {q['dev_n_kept']} indicators with amounts: a bigger economy, but also more debt and higher prices",
                  event_lines([("2009", "Financial crisis", "left", "above"), ("2020", "COVID-19", "right")], True), start=0, end=100, xrange=(2000, 2028)))
    ser = {"Actual Remittances (monthly)": ("Actual", style.PAKISTAN, 3, "solid"), "Forecast": ("Forecast", VIOLET, 3, "dashed"), "Forecast Low 80": ("80% low", VIOLET, 1, "solid"),
           "Forecast High 80": ("80% high", VIOLET, 1, "solid"), "Forecast Low 95": ("95% low", style.CONTEXT_GREY, 1, "solid"), "Forecast High 95": ("95% high", style.CONTEXT_GREY, 1, "solid")}
    v.append(line("fan", *inn((xa, y2, wa + GAP + wb, low)), ("dim_date[date]", "Month"), [(m, s[0]) for m, s in ser.items()], "Month", "US$ million per month", {"measure": "Title Forecast"},
                  "Line chart of actual monthly remittances and the forecast to June 2028 with 80 and 95 percent intervals", 13, [measure_color(m, s[1]) for m, s in ser.items()], [since(2021)],
                  "Inner lines = 80% interval, outer lines = 95% interval, widened to match past forecast errors", event_lines([("2026-11-01", "Forecast starts", "left")]), LEG,
                  [obj({"metadata": f"_Measures.{m}"}, strokeWidth=s[2], lineStyle=s[3]) for m, s in ser.items()]))
    best = fc["preferred_model"].lower()
    acc = table("accuracy", *inn((xc, y2, wc, 272)), [(model, "Model"), ("[Model MAPE %]", "Last 24 months"), ("[Model Bias %]", "Bias, %"), ("[Model Rolling MAPE %]", "Rolling test")],
                "Table of the forecast models: mean error on the last 24 months, bias and mean error of the rolling test", 14,
                title=f"{fc['preferred_model']} missed by {fc[f'{best}_mape_pct']:.1f}% in the last 24 months, the smallest error", size=9.0, widths=[82, 64, 52, 62], wrap=True, pad=4)
    acc["visual"]["visualContainerObjects"]["subTitle"] = [obj(show=True, text="Mean absolute error of each model", titleWrap=True)]
    acc["visual"]["query"]["sortDefinition"] = {"sort": [{"field": field("[Model MAPE %]"), "direction": "Ascending"}], "isDefaultSort": False}
    v.append(acc)
    v.append(textbox("acc_note", xc + 24, Y1 - 100, wc - 40, 94, [[(
        f"In {fc['n_rolling_origins']} earlier tests {fc['preferred_model']} missed by {fc[f'{best}_rolling_mape_pct']:.0f}% on average, so the next years are less certain than the last 24 months suggest.", 10, C["note"], False)]], tab=15))
    return {"name": "health", "title": "Health index & forecast", "visuals": v, "story": True, "defaults": ["fy", "model"],
            "interactions": no_filter("fy", "ehi", "dev", "loadings", "fan", "accuracy", "kpi1", "kpi2", "model") + no_filter("model", "accuracy", "kpi0"),
            "cards": [(xa, Y0, wa, top), (xb, Y0, wb, top), (xc, Y0, wc, top), (xa, y2, wa + GAP + wb, low), (xc, y2, wc, low)], "gold": [(xc + 18, Y1 - 94, 78)]}


def page_drill() -> dict:
    """Hidden drill-through target (corridor, country or indicator)."""
    fs = [("dim_corridor[chart_group]", "drill_corridor"), ("dim_country[country]", "drill_country"), ("dim_metric[metric_name]", "drill_indicator")]
    (xa, wa), (xb, wb), (xc, wc) = cols3(425, 425)
    top = 381
    y2, low = Y0 + top + GAP, CH - top - GAP
    v = frame("drill", "Time-series drill-through", "Right-click a corridor, country or indicator on any page and choose Drill through", SBP + "; " + WB_SRC + "; IMF World Economic Outlook, October 2026.", 900)
    v.append(button("back", 18, 710, RAIL - 36, 36, "Back", "Go back to the previous page", {"type": "Back"}, tab=8, dark=True, margin=44))
    v.append(line("monthly", *inn((X0, Y0, CW, top)), ("dim_date[date]", "Month"), [("Corridor Remittances", "US$ mn")], "Month", "US$ million per month", {"measure": "Drill Title"},
                  "Line chart of monthly remittances for the corridor passed to this page", 10, blue("Corridor Remittances"), [since(2000), ACTUAL], "Monthly remittances of the selected corridor. " + RDA,
                  event_lines([(*EV[0][:2], "right")] + EV[1:]), lines=[obj(strokeWidth=2)]))
    v.append(bars("annual", "columnChart", *inn((xa, y2, wa, low)), FY_NUM, [("Corridor Remittances (US$ bn)", "US$ bn")], FY_AX, "US$ billion", "Fiscal-year totals of the selected corridor",
                  "Column chart of fiscal-year remittances for the selected corridor", 11, blue("Corridor Remittances (US$ bn)"), [FY2001, FULL_FY], labels=False, xrange=FY_RANGE))
    v.append(visual("tree", "decompositionTreeVisual", *inn((xb, y2, wb, low)), {
        "Analyze": [proj("[Corridor Remittances (US$ bn)]", "Remittances, US$ bn")],
        "ExplainBy": [proj("dim_corridor[region]", "Region"), closed("dim_corridor[corridor]", "Corridor"), closed("dim_date[fiscal_quarter]", "Fiscal quarter")]},
        title=f"Break {LAST_FY} down by region, corridor and quarter", subtitle="Click + to choose the next split", alt="Decomposition tree of remittances by region, corridor and fiscal quarter",
        filters=[TOP, filter_in("dim_fy[fy_label]", [LAST_FY], "latest")], tab=12, sort=[("[Corridor Remittances (US$ bn)]", "Descending")]))
    ctry = line("country", *inn((xc, y2, wc, low)), ("dim_year[year]", "Year"), [("Indicator or Default", "Value")], "Year", "Value", {"measure": "Title Drill Indicator"},
                "Line chart of the selected indicator, one panel per country; Pakistan blue, peers grey", 13, ISO_COL, [PEERS] + years(2000),
                lines=[obj(strokeWidth=2)], series=("dim_country[iso3]", "Code"))
    ctry["visual"]["query"]["queryState"]["Rows"] = {"projections": [proj("dim_country[country]", "Country")]}              # all peers are grey: the panel title is the name
    ctry["visual"]["objects"]["smallMultiplesLayout"] = [obj(rowCount=2, columnCount=3, gridLineColor=color(C["border"]))]
    v.append(ctry)
    return {"name": "drill", "title": "Time-series drill-through", "visuals": v, "cards": [(X0, Y0, CW, top), (xa, y2, wa, low), (xb, y2, wb, low), (xc, y2, wc, low)], "extra": {
        "type": "Drillthrough", "visibility": "HiddenInViewMode",
        "filterConfig": {"filters": [{"name": n, "field": field(r), "type": "Categorical", "howCreated": "Drillthrough"} for r, n in fs]},
        "pageBinding": {"name": "pb_drill", "type": "Drillthrough", "acceptsFilterContext": "None", "parameters": [{"name": f"p_{n}", "boundFilter": n, "fieldExpr": field(r)} for r, n in fs]}}}


def page_tt_month() -> dict:
    """Report-page tooltip for monthly charts."""
    ms = [("Total Remittances", "Month, US$ mn"), ("YoY %", "Vs a year earlier"), ("Remittances 12M Rolling (US$ bn)", "12-month sum, US$ bn"), ("Top Corridor", "Largest corridor"),
          ("PKR Depreciation YoY %", "PKR depreciation, YoY"), ("CPI YoY %", "CPI inflation, YoY")]
    v = [number(f"t{i}", 14 + (i % 2) * 166, 10 + (i // 2) * 72, 160, 66, m, lab, lab, size=15.0) for i, (m, lab) in enumerate(ms)]
    return {"name": "tt_month", "title": "Tooltip month", "visuals": v, "size": (350, 230), "extra": {
        "type": "Tooltip", "visibility": "HiddenInViewMode", "displayOption": "ActualSize", "pageBinding": {"name": "pb_ttm", "type": "Tooltip"}}}


def page_tt_kpi() -> dict:
    """Report-page tooltip for the scorecard: period, rule and benchmark source."""
    v = [table("rule", 8, 8, 464, 214, [("[KPI Period]", "Period"), ("dim_kpi[rule_text]", "How the light is set"), ("dim_kpi[benchmark_source]", "Benchmark source")],
               "Period, threshold rule and benchmark source", widths=[70, 220, 150], wrap=True, size=9.5)]
    return {"name": "tt_kpi", "title": "Tooltip KPI", "visuals": v, "size": (480, 230), "extra": {
        "type": "Tooltip", "visibility": "HiddenInViewMode", "displayOption": "ActualSize", "pageBinding": {"name": "pb_ttk", "type": "Tooltip"}}}


PAGES = [page_overview, page_corridors, page_drivers, page_outlook, page_health, page_drill, page_tt_month, page_tt_kpi]
