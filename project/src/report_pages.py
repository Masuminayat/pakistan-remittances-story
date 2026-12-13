"""The 12 report pages (+ 2 tooltip pages) of the Power BI report, as PBIR dicts. Assembled by build_report.py.

Rules: native visuals only; Pakistan is always blue; every chart has an insight title, axis titles and alt text; every
page has a source footer; numbers inside static titles are read from results.json or the processed tables.
"""
from __future__ import annotations

import pandas as pd

from . import style
from .paths import PROCESSED
from .pbir import (H, W, average, axis, button, card, color, event_lines, field, filter_cmp, filter_in, gradient, measure_color,
                   measure_expr, measure_fill, obj, proj, rect, series_color, slicer, textbox, visual)
from .results import load

INK = style.INK
NAVY = style.SEQ_BLUE[-1]
RAIL = 168                                     # width of the navigation rail
X0, X1 = RAIL + 16, W - 16                     # content area
CW = X1 - X0
RES = {s: {k: v["value"] for k, v in d.items()} for s, d in load().items() if s != "_meta"}
SBP = "State Bank of Pakistan, Workers' Remittances"
WB_SRC = "World Bank WDI; Our World in Data (GDP per capita, PPP)"
WEO_SRC = ("IMF World Economic Outlook, October 2026; composite = PPP-weighted India, Bangladesh, Sri Lanka, Nepal "
           "(project calculation)")


def tbl(name: str) -> pd.DataFrame:
    """Processed table."""
    return pd.read_parquet(PROCESSED / f"{name}.parquet")


_D = [d for d, _ in style.EVENTS]                # same dates as the notebooks; the Roshan line is explained in the subtitle
EV = [(_D[0], "Global financial crisis", "left"), (_D[1], "COVID-19", "left"), (_D[2], "Roshan Digital Accounts"), (_D[3], "FX crisis", "right")]
RDA = "Line without label: Roshan Digital Accounts, Sep 2020"
EV_YEARS = [("2008", "Global financial crisis", "left"), ("2020", "COVID-19", "left"), ("2022", "FX crisis", "right")]
NAMES = dict(zip(tbl("dim_country").iso3, tbl("dim_country").country))
TOP_LEVEL = list(tbl("dim_corridor").query("is_top_level").corridor)
GROUP_COL = [series_color(c, "dim_corridor[chart_group]", h) for c, h in {**style.CORRIDOR_COLORS, "All other corridors": style.OTHER_GREY}.items()]
MAP_COL = [series_color(c, "dim_corridor[map_legend]", h) for c, h in {**style.CORRIDOR_COLORS, "All other corridors": style.OTHER_GREY}.items()]
CORR_COL = [series_color(c, "dim_corridor[corridor]", style.CORRIDOR_COLORS.get(c, style.OTHER_GREY)) for c in TOP_LEVEL]
CTRY_COL = [series_color(NAMES[k], "dim_country[country]", h) for k, h in style.COUNTRY_COLORS.items()]
ISO_COL = [series_color(k, "dim_country[iso3]", h) for k, h in style.COUNTRY_COLORS.items()]
LAST_WB = int(tbl("fact_macro_annual").query("indicator_code == 'BX.TRF.PWKR.DT.GD.ZS'").year.max())
LAST_FY = tbl("dim_fy").query("is_complete_remit_fy").sort_values("fy_end_year").fy_label.iloc[-1]
TOP = filter_in("dim_corridor[is_top_level]", [True], "top")
PEERS = filter_in("dim_country[role]", ["Pakistan", "Peer"], "peers")
ACTUAL = filter_in("dim_date[is_actual_remit]", [True], "actual")
FULL_FY = filter_in("dim_fy[is_complete_remit_fy]", [True], "complete")
FY2001 = filter_cmp("dim_fy[fy_end_year]", 2, 2001, "fy2001")
FY_RANGE = (2000.5, 2026.5)                                                    # complete remittance FYs 2001-2026: no empty axis to 2030
FY_ASC = [("dim_fy[fy_label]", "Ascending")]
NOLEG, LEG = [obj(show=False)], [obj(show=True, position="Top", showTitle=False)]
LEG_R = [obj(show=True, position="Right", showTitle=False, fontSize=8.0)]
VALUES = [obj(show=True, fontSize=9.0)]
THICK = [obj(strokeWidth=3)]
FY_NUM, FY_AX = ("dim_fy[fy_end_year]", "Fiscal year"), "Fiscal year ending in June"
TT = {"visualTooltip": [obj(show=True, type="Canvas", section="tt_month")]}
VIOLET = style.COUNTRY_COLORS["PEER_COMPOSITE"]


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


def frame(title: str, question: str, source: str, width: int = CW) -> list[dict]:
    """Parts shared by every page: rail, page navigator, header, source footer."""
    state = lambda s: {"id": s}
    nav = visual("nav", "pageNavigator", 8, 92, RAIL - 16, 590, objects={
        "layout": [obj(orientation=1, cellPadding=4)],
        "pages": [obj(showHiddenPages=False, showTooltipPages=False)],
        "text": [obj(show=True), obj(state("default"), fontColor=color("#ffffff"), fontSize=9.0, horizontalAlignment="left", leftMargin=8),
                 obj(state("selected"), show=True, fontColor=color(NAVY), bold=True)],
        "fill": [obj(state("default"), show=True, fillColor=color(NAVY), transparency=0.0),
                 obj(state("hover"), show=True, fillColor=color(style.SEQ_BLUE[-3]), transparency=0.0),
                 obj(state("selected"), show=True, fillColor=color("#ffffff"), transparency=0.0)],
        "outline": [obj(show=False)]}, alt="Page navigation", z=3000, tab=900, frame=False)
    return [
        rect("rail", 0, 0, RAIL, H, NAVY),
        textbox("brand", 6, 10, RAIL - 12, 78, [[("Pakistan's Remittances", 12, "#ffffff", True)],
                                                [("and South Asia, 2000–2031", 9, style.SEQ_BLUE[1], False)]], z=3000, tab=901),
        nav,
        textbox("header", X0 - 6, 2, width, 66, [[(title, 17, INK["primary"], True)], [(question, 10, INK["secondary"], False)]], tab=1),
        textbox("source", X0 - 6, 688, CW, 30, [[("Source: " + source, 8, INK["secondary"], False)]], tab=800)]


def reset(page: str) -> dict:
    """Reset button: applies the page's bookmark, which restores the default slicers."""
    return button("reset", X1 - 74, 14, 74, 34, "Reset", "Reset the slicers on this page",
                  {"type": "Bookmark", "bookmark": f"bm_{page}"}, tab=9)


def no_filter(source: str, *targets: str) -> list[dict]:
    """Interactions switched off (e.g. a one-year slicer must not cut a trend chart to one point)."""
    return [{"source": source, "target": t, "type": "NoFilter"} for t in targets]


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
    wide = {"maxMarginFactor": 50} if kind == "barChart" else {}                  # room for long category names
    xa = {"start": float(xrange[0]), "end": float(xrange[1])} if xrange else {}           # stop a continuous axis at the last year
    o = {"categoryAxis": axis(xt, **({"axisType": "Categorical"} if categorical else {}), **wide, **xa), "valueAxis": axis(yt), "legend": legend,
         "dataPoint": colours}
    if labels:
        o["labels"] = VALUES
    if refs:
        o["xAxisReferenceLine"] = refs
    return visual(name, kind, x, y, w, h, roles, o, title=title, subtitle=sub, alt=alt, tab=tab, filters=filters, sort=sort)


def table(name, x, y, w, h, cols: list, alt, tab=0, title=None, size=9.0, widths=None, wrap=False, status=False) -> dict:
    """Plain table. cols = [(field, label)]."""
    vals = [obj(fontSize=size, wordWrap=wrap)] + ([measure_fill("KPI Status Label", "KPI Colour")] if status else [])
    o = {"values": vals, "total": [obj(totals=False)], "columnHeaders": [obj(fontSize=size, wordWrap=wrap)]}
    if widths:
        refs = [proj(r)["queryRef"] for r, _ in cols]
        o["columnWidth"] = [obj({"metadata": q}, value=float(v)) for q, v in zip(refs, widths)]
    return visual(name, "tableEx", x, y, w, h, {"Values": [proj(r, lab) for r, lab in cols]}, o, title=title, alt=alt, tab=tab)


# ------------------------------------------------------------------------------------------------------- pages
def page_home() -> dict:
    """Page 1: headline KPIs, rolling trend, corridor ranking, traffic lights."""
    cw, gap = 206, 12
    v = frame("Executive overview", "How large are Pakistan's remittances, and where does the economy stand now?",
              SBP + "; SBP exchange rates and CPI; World Bank WDI; IMF WEO October 2026.")
    for i, (m, lab) in enumerate([("Latest FY Remittances (US$ bn)", f"Remittances, US$ bn ({LAST_FY})"), ("Latest FY YoY %", "Growth on the year before"),
                                  ("Remittances % GDP", f"Remittances, % of GDP ({LAST_WB})"), ("PKR/USD (last month)", "PKR per US$, latest month"),
                                  ("CPI YoY %", "CPI inflation, latest month")]):
        v.append(card(f"kpi{i}", X0 + i * (cw + gap), 72, cw, 84, m, lab, f"{lab}: single number", tab=10 + i))
    v.append(line("trend", X0, 168, 640, 514, ("dim_date[date]", "Month"), [("Remittances 12M Rolling (US$ bn)", "12-month sum, US$ bn")], "Month",
                  "US$ billion, sum of 12 months", {"measure": "Title Headline"}, "Line chart of the 12-month rolling sum of remittances since 2000, US$ billion, with event markers",
                  20, blue("Remittances 12M Rolling (US$ bn)"), [since(2000)], "12-month rolling sum of workers' remittances. " + RDA, event_lines(EV), container=TT))
    v.append(bars("corridors", "barChart", X0 + 652, 168, 428, 262, ("dim_corridor[corridor]", "Corridor"), [("Latest FY Corridor (US$ bn)", "US$ bn")], None, "US$ billion",
                  {"measure": "Title Top Corridor"}, "Bar chart of remittances by corridor in the latest fiscal year, US$ billion", 21, CORR_COL,
                  [filter_in("dim_corridor[corridor]", ["Saudi Arabia", "UAE", "UK", "EU", "Other GCC", "USA", "Australia"], "big")], sort=[("[Latest FY Corridor (US$ bn)]", "Descending")]))
    v.append(table("lights", X0 + 652, 442, 428, 240, [("dim_kpi[kpi_name]", "Indicator"), ("[KPI Display]", "Latest"), ("[KPI Period]", "Period"), ("[KPI Status Label]", "Status")],
                   "Table of eight macro indicators with their traffic-light status", 22, {"measure": "Title Scorecard"}, status=True))
    return {"name": "home", "title": "Home", "visuals": v}


def page_scorecard() -> dict:
    """Page 2: eight traffic-light cards + rule table."""
    v = frame("Macroeconomic scorecard", "Which indicators are on track, which need watching, and against what benchmark?",
              "SBP; World Bank WDI; IMF WEO October 2026. Benchmarks: SBP inflation target, IMF (2013) debt benchmarks, peers, Pakistan's own history.")
    cw, ch, gap = 261, 118, 12
    for i, r in enumerate(tbl("dim_kpi").sort_values("sort_order").itertuples()):
        x, y = X0 + (i % 4) * (cw + gap), 72 + (i // 4) * (ch + gap)
        a = card(f"v_{r.kpi_id}", x, y, cw, 82, "KPI Display", r.kpi_name, f"{r.kpi_name}: latest value", size=22, tab=10 + 2 * i)
        b = card(f"s_{r.kpi_id}", x, y + 82, cw, 36, "KPI Status Label", None, f"{r.kpi_name}: traffic-light status", size=12, tab=11 + 2 * i, colour="KPI Colour")
        for z in (a, b):
            z["filterConfig"] = {"filters": [filter_in("dim_kpi[kpi_id]", [r.kpi_id], "kpi")]}
            z["visual"]["visualContainerObjects"]["visualTooltip"] = [obj(show=True, type="Canvas", section="tt_kpi")]
        v += [a, b]
    v.append(table("rules", X0, 336, CW, 346, [("dim_kpi[kpi_name]", "Indicator"), ("[KPI Display]", "Latest"), ("[KPI Period]", "Period"), ("[KPI Status Label]", "Status"),
                                               ("dim_kpi[rule_text]", "How the light is set"), ("dim_kpi[why_it_matters]", "Why it matters")],
                   "Table of the eight indicators with value, period, status, threshold rule and reason", 40, {"measure": "Title Scorecard"},
                   widths=[165, 60, 80, 80, 410, 250], wrap=True, status=True))
    cards = [z["name"] for z in v if z["name"].startswith(("v_", "s_"))]
    return {"name": "scorecard", "title": "Scorecard", "visuals": v, "interactions": no_filter("rules", *cards)}


def page_trajectory() -> dict:
    """Page 3 (Q1)."""
    n = RES["q1"]["n_fy_declines"]
    v = frame("Long-term trajectory", "Q1: How have remittances evolved since 2000, in US dollars and relative to GDP?",
              SBP + " (fiscal years, Jul–Jun); World Bank WDI (calendar years).")
    cat = ("dim_fy[fy_label]", "Fiscal year")
    v.append(bars("fy_total", "columnChart", X0, 72, 640, 306, cat, [("Total Remittances (US$ bn)", "US$ bn")], "Fiscal year (Jul–Jun)", "US$ billion", {"measure": "Title Headline"},
                  "Column chart of remittances per fiscal year since FY2000-01, US$ billion", 10, blue("Total Remittances (US$ bn)"), [FY2001, FULL_FY], sort=FY_ASC, labels=False))
    v.append(line("pct_gdp", X0 + 652, 72, 428, 306, ("dim_year[year]", "Year"), [("Remittances % GDP", "% of GDP")], "Calendar year", "% of GDP", {"measure": "Title % GDP"},
                  "Line chart of remittances as a percentage of GDP since 2000", 11, blue("Remittances % GDP"), years(2000, LAST_WB), refs=event_lines(EV_YEARS, True), start=0))
    v.append(bars("growth", "columnChart", X0, 390, 640, 292, cat, [("YoY %", "Growth, %")], "Fiscal year (Jul–Jun)", "Growth, %", f"Remittances fell in only {n} fiscal years",
                  "Column chart of yearly growth of remittances, percent", 12, blue("YoY %"), [FY2001, FULL_FY], "Bars below zero are years of decline", FY_ASC, labels=False))
    v.append(line("rolling", X0 + 652, 390, 428, 292, ("dim_date[date]", "Month"), [("Remittances 12M Rolling (US$ bn)", "US$ bn")], "Month", "US$ billion, 12 months",
                  "The 12-month sum shows the turning points by month", "Line chart of the 12-month rolling sum of remittances since 2015", 13,
                  blue("Remittances 12M Rolling (US$ bn)"), [since(2015)], RDA, refs=event_lines(EV[1:]), container=TT))
    return {"name": "trajectory", "title": "Long-term trend", "visuals": v, "story": True}


def page_corridors() -> dict:
    """Page 4 (Q2)."""
    q = RES["q2"]
    v = frame("Source countries and corridors", "Q2: Which host countries send the most, and has the mix become less concentrated?",
              SBP + " by corridor; map positions from Natural Earth. One bubble for the EU (drawn at Germany) and one for the other Gulf states (at Kuwait).", 720)
    v.append(slicer("fy", X0 + 800, 2, 190, 68, "dim_fy[fy_label]", "Fiscal year", "Fiscal year for the map and the breakdown", default=LAST_FY, filters=[FULL_FY], tab=8))
    v.append(reset("corridors"))
    v.append(visual("map", "azureMap", X0, 72, 534, 308, {"Category": [proj("dim_corridor[map_group]", "Corridor")], "Y": [average("dim_corridor[map_lat]", "Latitude")],
                                                        "X": [average("dim_corridor[map_lon]", "Longitude")], "Series": [proj("dim_corridor[map_legend]", "Colour")],
                                                        "Size": [proj("[Map Remittances (US$ mn)]", "US$ mn")], "Tooltips": [proj("[Map Members]", "Countries (US$ mn)")]},
                    {"mapControls": [obj(autoZoom=False, centerLatitude=27.0, centerLongitude=18.0, zoom=0.2, defaultStyle="grayscale_light", showStylePicker=False,
                                         showNavigationControls=False, showSelectionControl=False, worldWrap=False)],
                     "bubbleLayer": [obj(show=True, sizeByValue=True, minBubbleRadius=3, maxRadius=10, bubbleStrokeWidth=1, mapTransparency=10.0)],
                     "legend": [obj(show=False)], "dataPoint": MAP_COL},
                    title={"measure": "Title Corridors"}, subtitle="Colours as in the chart below; point at a bubble for its countries", alt="Map of host countries; bubble size is remittances to Pakistan in the selected fiscal year",
                    filters=[filter_in("dim_corridor[map_include]", [True], "map")], tab=10))
    v.append(visual("tree", "decompositionTreeVisual", X0 + 546, 72, 534, 400, {"Analyze": [proj("[Corridor Remittances (US$ bn)]", "Remittances, US$ bn")],
                                                                             "ExplainBy": [proj("dim_corridor[region]", "Region"), closed("dim_corridor[corridor]", "Corridor"), closed("dim_date[fiscal_quarter]", "Fiscal quarter")]},
                    title="Break the total down by region, corridor and quarter", subtitle="Click + to choose the next split",
                    alt="Decomposition tree of remittances by region, corridor and fiscal quarter", filters=[TOP], tab=11,
                    sort=[("[Corridor Remittances (US$ bn)]", "Descending")]))
    cat = FY_NUM
    v.append(bars("shares", "hundredPercentStackedColumnChart", X0, 392, 534, 290, cat, [("Corridor Remittances (US$ bn)", "US$ bn")], FY_AX, "Share of remittances",
                  f"Since {q['base_fy_label']} Europe's share rose by {q['europe_share_change_pp']:.0f} points; the Gulf's {'fell' if q['gulf_share_change_pp'] < 0 else 'rose'} by {abs(q['gulf_share_change_pp']):.0f}",
                  "100 percent stacked columns of corridor shares per fiscal year", 12, GROUP_COL, [TOP, FY2001, FULL_FY], labels=False, legend=LEG, series=("dim_corridor[chart_group]", "Corridor"), xrange=FY_RANGE))
    v.append(line("hhi", X0 + 546, 484, 534, 198, cat, [("HHI", "HHI")], FY_AX, "HHI, 0–10,000",
                  f"Concentration (HHI) moved from {q['hhi_base']:,.0f} to {q['hhi_latest']:,.0f}", "Line chart of the corridor concentration index per fiscal year", 13, blue("HHI"), [FY2001, FULL_FY],
                  "Higher = more dependent on a few host countries. New corridors reported from July 2018 lower it slightly", start=0, xrange=FY_RANGE))
    return {"name": "corridors", "title": "Corridors and map", "visuals": v, "story": True, "interactions": no_filter("fy", "shares", "hhi"), "defaults": ["fy"]}


def page_seasonality() -> dict:
    """Page 5 (Q3)."""
    q = RES["q3"]
    v = frame("Seasonality and Eid effects", "Q3: When in the year do remittances peak, and how much of it is Ramadan and Eid?",
              SBP + "; Eid dates from the Umm al-Qura calendar (Pakistan may differ by a day). Trend = centred 12-month average.")
    v.append(visual("heat", "pivotTable", X0, 72, 640, 610, {"Rows": [proj("dim_date[fy_label]", "Fiscal year")], "Columns": [proj("dim_date[month_short]", "Month")], "Values": [proj("[Heatmap Label]", "Deviation, %")]},
                    {"grid": [obj(rowPadding=3)], "values": [obj(fontSize=10.0), gradient("Deviation from Trend %", "Heatmap Label")], "subTotals": [obj(rowSubtotals=False, columnSubtotals=False)],
                     "columnHeaders": [obj(fontSize=10.0)], "rowHeaders": [obj(fontSize=10.0)]},
                    title="Remittances rise before Eid, and Eid comes about 11 days earlier each year", subtitle="Deviation from trend, %. F = Eid-ul-Fitr, A = Eid-ul-Adha. Blue above trend, red below",
                    alt="Heatmap matrix of monthly deviation from trend by fiscal year, with Eid months marked F and A", filters=[filter_cmp("dim_date[fy_end_year]", 2, 2006, "fy2006"), ACTUAL], tab=10))
    v.append(bars("profile", "columnChart", X0 + 652, 72, 428, 296, ("dim_date[month_name]", "Month"), [("Deviation from Trend %", "Deviation, %")], "Calendar month", "Average deviation, %",
                  f"On the fixed calendar, {q['raw_peak_month']} is highest and {q['raw_trough_month']} lowest", "Column chart of the average deviation from trend by calendar month", 11,
                  blue("Deviation from Trend %"), sub="Average of all years since 2005", sort=[("dim_date[month_name]", "Ascending")], labels=False))
    win = ("analysis_eid_effects[effect_label]", "30-day window")
    v.append(bars("eid", "barChart", X0 + 652, 380, 428, 178, win, [("Eid Effect %", "Effect, %")], None, "Effect of a month inside the window, %", {"measure": "Title Eid"},
                  "Bar chart of the estimated Eid effects on remittances", 12, blue("Eid Effect %"), sort=[("[Eid Effect %]", "Descending")], tips=[("Eid Effect Low %", "95% low"), ("Eid Effect High %", "95% high")]))
    v.append(table("eid_ci", X0 + 652, 570, 428, 112, [win, ("[Eid Effect %]", "Effect"), ("[Eid Effect Low %]", "95% low"), ("[Eid Effect High %]", "95% high")],
                   "Table of the Eid effects with 95 percent confidence limits", 13, size=8.0))
    return {"name": "seasonality", "title": "Seasonality and Eid", "visuals": v, "story": True}


def page_sensitivity() -> dict:
    """Page 6 (Q4)."""
    v = frame("Macro sensitivity", "Q4: Do remittances respond to rupee depreciation and inflation?", "SBP (remittances, PKR/US$, CPI); notebook 04. Correlation is not causation.", 620)
    v.append(slicer("driver", X0 + 636, 2, 200, 68, "analysis_lag_correlation[driver]", "Macro driver", "Choose PKR depreciation or CPI inflation", default="PKR depreciation", tab=7))
    v.append(slicer("lag", X0 + 846, 2, 144, 68, "param_lag[Lag (months)]", "Lag (months)", "Choose by how many months the driver leads", default=0, tab=8))
    v.append(reset("sensitivity"))
    month, growth = ("dim_date[date]", "Month"), "Remittance Growth (log pts)"
    v.append(visual("scatter", "scatterChart", X0, 72, 534, 340, {"Category": [proj("dim_date[year_month]", "Month")], "X": [proj("[Lagged Driver (log pts)]", "Driver")], "Y": [proj(f"[{growth}]", "Remittance growth")]},
                    {"categoryAxis": axis("Driver, 12-month change (log points, about %)"), "valueAxis": axis("Remittance growth, log points"),
                     "trend": [obj(show=True, lineColor=color(INK["secondary"]), style="dashed")], "dataPoint": [obj(defaultColor=color(style.PAKISTAN))], "bubbles": [obj(bubbleSize=-15)], "legend": NOLEG},
                    title={"measure": "Title Sensitivity"}, subtitle="One dot per month; 12-month changes in log points (about %); dashed line = linear trend", alt="Scatter chart of remittance growth against the lagged macro driver with a trend line",
                    filters=[since(2009), ACTUAL], tab=10))
    v.append(bars("lagcorr", "columnChart", X0 + 546, 72, 534, 340, ("analysis_lag_correlation[lag_months]", "Lag"), [("Lag Correlation r", "Correlation r")], "Months by which the driver leads", "Correlation r",
                  "Correlation at each lag, from 0 to 6 months", "Column chart of the correlation at lags of 0 to 6 months", 11, blue("Lag Correlation r"), sub="Follows the driver slicer; hover for Newey–West p-values",
                  sort=[("analysis_lag_correlation[lag_months]", "Ascending")], tips=[("Lag Correlation p (HAC)", "p-value (HAC)")], categorical=True))
    v.append(line("rolling", X0, 424, 534, 258, month, [("Rolling Correlation 36M", "36-month r")], "End of the 36-month window", "Correlation r",
                  "The link with depreciation is not stable: from "f"{RES['q4']['rolling_r_min']:.2f} to {RES['q4']['rolling_r_max']:.2f}", "Line chart of the 36-month rolling correlation", 12, blue("Rolling Correlation 36M"),
                  [since(2009)], "36-month rolling correlation, remittance growth vs PKR depreciation", event_lines([EV[1], EV[3]]), lines=[obj(strokeWidth=2)]))
    v.append(line("lines", X0 + 546, 424, 534, 258, month, [(growth, "Remittance growth"), ("Lagged Driver (log pts)", "Driver (lagged)")], "Month", "Log points",
                  "Remittance growth and the selected driver over time", "Line chart of remittance growth and the selected macro driver", 13,
                  blue(growth) + [measure_color("Lagged Driver (log pts)", style.FOCUS_PEER)], [since(2009), ACTUAL], refs=event_lines([EV[3]]), legend=LEG, lines=[obj(strokeWidth=2)]))
    return {"name": "sensitivity", "title": "Macro sensitivity", "visuals": v, "story": True, "defaults": ["driver", "lag"],
            "interactions": no_filter("lag", "lagcorr", "rolling") + no_filter("driver", "rolling")}


def page_peers() -> dict:
    """Page 7 (Q5)."""
    yrs = years(2000, LAST_WB)
    v = frame("South Asia peer comparison", "Q5: How does Pakistan compare with its neighbours and Egypt?", WB_SRC + ". External debt % of GDP and the exchange-rate index are project calculations.", 480)
    v.append(slicer("metric", X0 + 490, 2, 220, 68, "dim_metric[metric_name]", "Indicator", "Choose the indicator to compare", default="Remittances, % of GDP", filters=[filter_in("dim_metric[dataset]", ["World Bank / OWID"], "wb")], tab=6))
    v.append(slicer("country", X0 + 718, 2, 150, 68, "dim_country[country]", "Countries", "Choose countries for the trend charts", single=False, filters=[PEERS], tab=7))
    v.append(slicer("year", X0 + 876, 2, 114, 68, "dim_year[year]", "Year", "Choose the year for the ranking", default=LAST_WB, filters=yrs, tab=8))
    v.append(reset("peers"))
    cat, ctry, val = ("dim_year[year]", "Year"), ("dim_country[country]", "Country"), [("Metric Value", "Value")]
    multi = line("multiples", X0, 72, 640, 340, cat, val, "Year", {"measure": "Selected Unit"}, {"measure": "Title Multiples"}, "Small multiples: one line chart per country for the selected indicator since 2000",
                 10, ISO_COL, [PEERS] + yrs, lines=[obj(strokeWidth=2)], series=("dim_country[iso3]", "Code"))
    # Power BI rejects one column in both the legend and the small multiples: names make the panels, codes the colours.
    multi["visual"]["query"]["queryState"]["Rows"] = {"projections": [proj(*ctry)]}
    multi["visual"]["objects"]["smallMultiplesLayout"] = [obj(rowCount=2, columnCount=3)]
    v.append(multi)
    v.append(bars("ranked", "barChart", X0 + 652, 72, 428, 340, ctry, val, None, {"measure": "Selected Metric"}, {"measure": "Title Peers"}, "Ranked bar chart of the six countries on the selected indicator", 11, CTRY_COL,
                  [PEERS] + yrs, "Year chosen in the slicer; Pakistan in blue", [("[Metric Value]", "Descending")], tips=[("Rank among Peers", "Rank (1 = best)")]))
    slope = line("slope", X0, 424, 640, 258, cat, val, "Year", {"measure": "Selected Unit"}, {"measure": "Title Slope"}, "Slope chart from 2000 to the latest year for the six countries", 12, CTRY_COL,
                 [PEERS, filter_in("dim_year[year]", [2000, LAST_WB], "ends")], lines=[obj(strokeWidth=2, showMarker=True)], legend=LEG, sort=[("dim_year[year]", "Ascending")], categorical=True, series=ctry)
    v.append(slope)
    cw = 135
    for i, (m, lab) in enumerate([("Rank among Peers", "Rank, 1 = best"), ("Pakistan Value", "Pakistan"), ("Peer Average", "Average of peers")]):
        v.append(card(f"c{i}", X0 + 652 + i * (cw + 11.5), 424, cw, 92, m, lab, f"{lab} for the selected indicator and year", size=20, tab=13 + i))
    six = table("six", X0 + 652, 528, 428, 154, [("dim_metric[metric_name]", "All indicators"), ("[Pakistan Value]", "Pakistan"), ("[Peer Average]", "Peers"), ("[Rank among Peers]", "Rank")],
                "Table of the six indicators: Pakistan, peer average and Pakistan's rank in the selected year", 16, size=8.0, widths=[200, 70, 70, 50])
    six["filterConfig"] = {"filters": [filter_in("dim_metric[dataset]", ["World Bank / OWID"], "wb")]}
    v.append(six)
    return {"name": "peers", "title": "Peer comparison", "visuals": v, "story": True, "defaults": ["metric", "year", "country"],
            "interactions": no_filter("year", "multiples", "slope") + no_filter("country", "ranked", "c0", "c1", "c2", "six") + no_filter("metric", "six")
            + no_filter("six", "multiples", "ranked", "slope", "c0", "c1", "c2")}   # two indicator filters would leave nothing


def page_outlook() -> dict:
    """Page 8 (Q6)."""
    names = {"Pakistan Actual": style.PAKISTAN, "Pakistan Projection": style.PAKISTAN, "South Asia Composite Actual": VIOLET, "South Asia Composite Projection": VIOLET}
    weo, cat = filter_in("dim_metric[dataset]", ["IMF WEO"], "weo"), ("dim_year[year]", "Year")
    v = frame("IMF outlook 2026–2031", "Q6: What does the IMF expect for Pakistan and South Asia over the next five years?", WEO_SRC + ".", 750)
    v.append(slicer("metric", X0 + 770, 2, 220, 68, "dim_metric[metric_name]", "IMF indicator", "Choose the IMF indicator", default="Real GDP growth, % (IMF)", filters=[weo], tab=8))
    v.append(reset("outlook"))
    styles = THICK + [obj({"metadata": f"_Measures.{n}"}, lineStyle="dashed" if "Projection" in n else "solid") for n in names]
    v.append(line("lines", X0, 72, CW, 306, cat, [(n, n.replace(" Actual", " (actual)").replace(" Projection", "").replace("Composite", "composite")) for n in names], "WEO year", {"measure": "Selected Unit"}, {"measure": "Title Outlook"},
                  "Line chart of Pakistan and the South Asia composite: actual values solid, IMF projections dashed, to 2031", 10, [measure_color(n, h) for n, h in names.items()], years(2010) + [weo],
                  "Blue = Pakistan, violet = South Asia composite. Solid = actual, dashed = IMF projection", event_lines([("2020", "COVID-19", "left"), ("2022", "FX crisis", "right"), ("2025.5", "Projections start", "right")], True), NOLEG, styles))
    # one name per line: a label at the end of each projection instead of a legend with every country twice
    v[-1]["visual"]["objects"]["seriesLabels"] = [obj(show=True, seriesPosition="Right")] + [obj({"metadata": f"_Measures.{n}"}, show="Projection" in n) for n in names]
    v.append(bars("avg", "barChart", X0, 390, 534, 292, ("dim_country[country]", "Economy"), [("WEO Avg 2026-31", "Average 2026–31")], None, "Average 2026–2031, %", "Projected average, 2026–2031 (IMF projections)",
                  "Ranked bar chart of the projected 2026 to 2031 average by economy", 11, CTRY_COL, [weo, filter_in("dim_country[iso3]", ["PAK", "IND", "BGD", "LKA", "NPL", "EGY", "PEER_COMPOSITE", "G505", "G400"], "econ")], None, [("[WEO Avg 2026-31]", "Descending")]))
    v.append(bars("gap", "columnChart", X0 + 546, 390, 534, 292, cat, [("WEO Pakistan vs Composite (pp)", "Gap, points")], "WEO year (2026 onward: projections)", "Pakistan minus composite",
                  {"measure": "Title Outlook Gap"}, "Column chart of the yearly gap between Pakistan and the composite", 12, blue("WEO Pakistan vs Composite (pp)"), years(2010) + [weo], labels=False,
                  refs=event_lines([("2025.5", "Projections start", "right")], True)))
    return {"name": "outlook", "title": "IMF outlook", "visuals": v, "story": True, "defaults": ["metric"]}


def page_ehi() -> dict:
    """Page 9 (Q7)."""
    q, cat = RES["q7"], ("dim_year[year]", "Year")
    crises = event_lines([("2009", "Global financial crisis", "right"), ("2020", "COVID-19", "left"), ("2023", "FX crisis", "left")], True)
    v = frame("Economic Health Index", "Q7: Can about 1,500 World Bank indicators be reduced to one readable index?",
              "World Bank WDI, all indicators for Pakistan, 2000–2024; notebook 07. Project calculation, not an official measure; it shows macro stability, not living standards.")
    v.append(line("ehi", X0, 72, 534, 292, cat, [("Economic Health Index", "Index")], "Year", "Index, 0–100", {"measure": "Title EHI"}, "Line chart of the Economic Health Index, 2000 to 2024", 10,
                  blue("Economic Health Index"), years(2000, q["ehi_last_year"]), f"PC1 of {q['n_kept_r095']} growth rates and ratios, 0–100; higher = healthier", crises, start=0, end=100))
    v.append(line("dev", X0 + 546, 72, 534, 292, cat, [("Development Index", "Index")], "Year", "Index, 0–100", {"measure": "Title Development"}, "Line chart of the long-run development index, 2000 to 2024", 11,
                  one("Development Index", style.OTHER_GREY), years(2000, q["ehi_last_year"]), f"PC1 of {q['dev_n_kept']} indicators, amounts included: bigger economy, but also more debt and higher prices", crises, start=0, end=100))
    v.append(bars("scree", "columnChart", X0, 376, 400, 306, ("pca_variance[component]", "Component"), [("Explained Variance %", "Variance, %")], "Principal component", "Variance explained, %", {"measure": "Title PCA"},
                  "Scree plot: variance explained by the first ten components", 12, blue("Explained Variance %"), [filter_cmp("pca_variance[component_num]", 4, 10, "pc10")], sort=[("pca_variance[component]", "Ascending")],
                  tips=[("Cumulative Variance %", "Cumulative, %")]))
    ld = bars("loadings", "barChart", X0 + 412, 376, 668, 306, ("pca_features[short_name]", "Indicator"), [("Loading", "Loading on PC1")], None, "Loading on PC1", "Debt and unemployment pull the index down; investment and saving push it up",
              "Bar chart of the nine indicators with the largest absolute loading on the first component", 13,
              [obj(defaultColor=color(style.PAKISTAN)), obj({"data": [{"dataViewWildcard": {"matchingOption": 1}}]}, fill={"solid": {"color": measure_expr("Loading Colour")}})],
              [filter_in("pca_loadings[component]", ["PC1"], "pc1"), filter_cmp("pca_loadings[abs_rank]", 4, 9, "top9")], "Nine strongest drivers. Blue = moves with the index, red = against it; co-movement, not a cause", sort=[("[Loading]", "Descending")], labels=False)
    ld["visual"]["objects"]["categoryAxis"] = [obj(show=True, showAxisTitle=False, maxMarginFactor=50, fontSize=8.0)]
    v.append(ld)
    return {"name": "ehi", "title": "Health index (PCA)", "visuals": v, "story": True}


def page_forecast() -> dict:
    """Page 10."""
    fc, model = RES["forecast"], "analysis_forecast_accuracy[model]"
    ser = {"Actual Remittances (monthly)": ("Actual", style.PAKISTAN, 3, "solid"), "Forecast": ("Forecast", VIOLET, 3, "dashed"), "Forecast Low 80": ("80% low", VIOLET, 1, "solid"),
           "Forecast High 80": ("80% high", VIOLET, 1, "solid"), "Forecast Low 95": ("95% low", style.CONTEXT_GREY, 1, "solid"), "Forecast High 95": ("95% high", style.CONTEXT_GREY, 1, "solid")}
    month = ("dim_date[date]", "Month")
    v = frame("Forecast to June 2028", "Where are monthly remittances heading, and how sure can we be?", SBP + "; forecasts by this project (SARIMA and Prophet with Eid regressors), not official projections.", 750)
    v.append(slicer("model", X0 + 790, 4, 200, 62, model, "Forecast model", "Choose SARIMA or Prophet", default=fc["preferred_model"], filters=[filter_in(model, ["SARIMA", "Prophet"], "models")], tab=8))
    v.append(reset("forecast"))
    v.append(line("fan", X0, 72, CW, 350, month, [(m, s[0]) for m, s in ser.items()], "Month", "US$ million per month", {"measure": "Title Forecast"},
                  "Line chart of actual monthly remittances and the forecast to June 2028 with 80 and 95 percent intervals", 10, [measure_color(m, s[1]) for m, s in ser.items()], [since(2021)],
                  "Inner lines = 80% interval, outer lines = 95% interval, widened to match past forecast errors", event_lines([("2026-11-01", "Forecast starts", "left")]), LEG,
                  [obj({"metadata": f"_Measures.{m}"}, strokeWidth=s[2], lineStyle=s[3]) for m, s in ser.items()]))
    v.append(bars("fy", "columnChart", X0, 434, 360, 248, ("dim_fy[fy_label]", "Fiscal year"), [("Total Remittances (US$ bn)", "Actual"), ("Forecast FY (US$ bn)", "Forecast")], "Fiscal year", "US$ billion",
                  "Fiscal-year totals: actual and forecast months", "Stacked columns of fiscal-year totals, actual and forecast parts", 11, blue("Total Remittances (US$ bn)") + [measure_color("Forecast FY (US$ bn)", VIOLET)],
                  [filter_cmp("dim_fy[fy_end_year]", 2, 2023, "fy2023")], sort=FY_ASC, legend=LEG))
    t0 = int(tbl("fact_forecast").query("run == 'backtest'").date_key.min())
    v.append(line("backtest", X0 + 372, 434, 360, 248, month, [("Actual Remittances (monthly)", "Actual"), ("Backtest Forecast", "Model")], "Month", "US$ million", {"measure": "Title Backtest"},
                  "Line chart of actual values and model predictions over the 24-month test", 12, blue("Actual Remittances (monthly)") + [measure_color("Backtest Forecast", VIOLET)],
                  [filter_cmp("dim_date[date_key]", 2, t0, "window"), ACTUAL], legend=LEG, lines=[obj(strokeWidth=2)]))
    best = fc["preferred_model"].lower()
    v.append(bars("mape", "barChart", X0 + 744, 434, 336, 248, (model, "Model"), [("Model MAPE %", "Error, %")], None, "Mean absolute error, % (24 months)",
                  f"{fc['preferred_model']} has the lowest error, {fc[f'{best}_mape_pct']:.1f}%, with a bias of {fc[f'{best}_bias_pct']:+.1f}%", "Bar chart of the test error of the four models", 13,
                  one("Model MAPE %", VIOLET), tips=[("Model Bias %", "Bias, %")], sort=[("[Model MAPE %]", "Ascending")]))
    return {"name": "forecast", "title": "Forecast", "visuals": v, "defaults": ["model"], "interactions": no_filter("model", "mape")}


def page_drill() -> dict:
    """Page 11: hidden drill-through target (corridor, country or indicator)."""
    fs = [("dim_corridor[corridor]", "drill_corridor"), ("dim_country[country]", "drill_country"), ("dim_metric[metric_name]", "drill_indicator")]
    v = frame("Time-series drill-through", "Right-click a corridor, country or indicator on any page and choose Drill through", SBP + "; " + WB_SRC + "; IMF WEO October 2026.", 900)
    v.append(button("back", X1 - 90, 14, 90, 34, "← Back", "Go back to the previous page", {"type": "Back"}, tab=8))
    v.append(line("monthly", X0, 72, CW, 300, ("dim_date[date]", "Month"), [("Corridor Remittances", "US$ mn")], "Month", "US$ million per month", {"measure": "Drill Title"},
                  "Line chart of monthly remittances for the corridor passed to this page", 10, blue("Corridor Remittances"), [since(2000)], "Monthly remittances of the selected corridor. " + RDA, event_lines([(*EV[0][:2], "right")] + EV[1:]), lines=[obj(strokeWidth=2)]))
    v.append(bars("annual", "columnChart", X0, 384, 534, 298, FY_NUM, [("Corridor Remittances (US$ bn)", "US$ bn")], FY_AX, "US$ billion", "Fiscal-year totals of the selected corridor",
                  "Column chart of fiscal-year remittances for the selected corridor", 11, blue("Corridor Remittances (US$ bn)"), [FY2001, FULL_FY], labels=False, xrange=FY_RANGE))
    v.append(line("country", X0 + 546, 384, 534, 298, ("dim_year[year]", "Year"), [("Indicator or Default", "Value")], "Year", "Indicator value", {"measure": "Title Drill Indicator"},
                  "Line chart of the selected indicator for the selected country", 12, CTRY_COL, [PEERS] + years(2000), legend=LEG, lines=[obj(strokeWidth=2)], series=("dim_country[country]", "Country")))
    return {"name": "drill", "title": "Time-series drill-through", "visuals": v, "extra": {
        "type": "Drillthrough", "visibility": "HiddenInViewMode",
        "filterConfig": {"filters": [{"name": n, "field": field(r), "type": "Categorical", "howCreated": "Drillthrough"} for r, n in fs]},
        "pageBinding": {"name": "pb_drill", "type": "Drillthrough", "acceptsFilterContext": "None", "parameters": [{"name": f"p_{n}", "boundFilter": n, "fieldExpr": field(r)} for r, n in fs]}}}


def page_about() -> dict:
    """Page 12."""
    head = lambda t: [(t, 14, INK["primary"], True)]
    body = lambda t: [(t, 11, INK["secondary"], False)]
    gap = [("\u00a0", 4, INK["secondary"], False)]
    v = frame("About and data sources", "Where the numbers come from, how they were made and what they cannot tell you",
              "see the list on this page. Full method: data dictionary and notebooks in the project repository.")
    boxes = {
        "sources": (X0, 72, 330, "Data sources", ["State Bank of Pakistan: workers' remittances by corridor (monthly, from July 1972), PKR per US$ and consumer prices.",
                    "World Bank, World Development Indicators: eight indicators for Pakistan and peers, and every indicator available for Pakistan.",
                    "International Monetary Fund, World Economic Outlook, October 2026: history and projections to 2031.", "Our World in Data: inflation and GDP per capita (World Bank data).", "Natural Earth: map positions of host countries."]),
        "methods": (X0 + 546, 72, 330, "How it was built", ["Python cleans every raw file and writes one star schema; this report only reads those tables.",
                    "Eid effects: regression with month dummies and moving-holiday windows. Forecasts: SARIMA and Prophet, tested on the last 24 months and on earlier starting points.",
                    "Economic Health Index: principal component analysis of growth rates and ratios; its direction is set by six indicators such as growth, inflation and debt.",
                    "South Asia composite: IMF weighting method for India, Bangladesh, Sri Lanka and Nepal. The World Bank South Asia aggregate does not include Pakistan."]),
        "limits": (X0, 414, 200, "Limits", ["Only formal channels are recorded; hawala and hundi are not.", "Correlations do not prove causes. Projections and forecasts are uncertain.",
                   "SBP changed its corridor list in July 2018 and its method in July 2019, so long corridor comparisons need care."]),
        "team": (X0 + 546, 414, 200, "Team and course", ["Group: Jihad bil Data", "Zaheem Sajid, Masum Abbas, Asfaar Maham Ghazi",
                 "DS-360 Data Visualization, Air University Islamabad, Fall 2026. Instructor: Dr. Faiza Qamar"])}
    for i, (n, (x, y, h, t, ps)) in enumerate(boxes.items()):
        v.append(textbox(n, x, y, 534, h, [head(t)] + [z for p in ps for z in (gap, body(p))], tab=10 + i))
    v.append(card("asof", X0, 626, CW, 56, "Data As Of", None, "Latest months covered by the data", size=13, tab=20))
    return {"name": "about", "title": "About and sources", "visuals": v}


def page_tt_month() -> dict:
    """Report-page tooltip for monthly charts."""
    ms = [("Total Remittances", "Month, US$ mn"), ("YoY %", "Vs a year earlier"), ("Remittances 12M Rolling (US$ bn)", "12-month sum, US$ bn"), ("Top Corridor", "Largest corridor"),
          ("PKR Depreciation YoY %", "PKR depreciation, YoY"), ("CPI YoY %", "CPI inflation, YoY")]
    v = [card(f"t{i}", 4 + (i % 2) * 158, 4 + (i // 2) * 78, 154, 74, m, lab, lab, size=15) for i, (m, lab) in enumerate(ms)]
    return {"name": "tt_month", "title": "Tooltip month", "visuals": v, "size": (320, 240), "extra": {
        "type": "Tooltip", "visibility": "HiddenInViewMode", "displayOption": "ActualSize", "pageBinding": {"name": "pb_ttm", "type": "Tooltip"}}}


def page_tt_kpi() -> dict:
    """Report-page tooltip for the traffic-light cards: rule + benchmark source."""
    v = [table("rule", 4, 4, 392, 192, [("dim_kpi[rule_text]", "How the light is set"), ("dim_kpi[benchmark_source]", "Benchmark source")], "Threshold rule and benchmark source", widths=[200, 165], wrap=True)]
    return {"name": "tt_kpi", "title": "Tooltip KPI", "visuals": v, "size": (400, 200), "extra": {
        "type": "Tooltip", "visibility": "HiddenInViewMode", "displayOption": "ActualSize", "pageBinding": {"name": "pb_ttk", "type": "Tooltip"}}}


PAGES = [page_home, page_scorecard, page_trajectory, page_corridors, page_seasonality, page_sensitivity, page_peers, page_outlook, page_ehi,
         page_forecast, page_drill, page_about, page_tt_month, page_tt_kpi]
