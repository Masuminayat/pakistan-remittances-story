"""DAX measures of the Power BI model (source of truth; `build_pbip.py` writes them to TMDL).

Conventions
* Percentages are on a 0–100 scale (same as the processed tables and results.json), formatted with a literal %.
* No DAX time-intelligence functions: dim_date is monthly, so month arithmetic uses dim_date[month_index].
* Remittance totals always use the SBP 'Total' row; corridor measures only ever add up top-level corridors.
* No figures are typed in: constants are limited to codes, an index base year and the Q4 sample start.
"""
from __future__ import annotations

from textwrap import dedent

from . import style

PCT, PP, MN, BN, IDX, DEC2, RS = '0.0"%"', '+0.0;-0.0;0.0', "#,0", "#,0.0", "#,0", "0.00", "#,0.0"
GROWTH = '+0.0"%";-0.0"%";0.0"%"'
M: list[dict] = []


def m(folder: str, name: str, dax: str, fmt: str | None, desc: str, hidden: bool = False) -> None:
    """Register one measure."""
    M.append({"folder": folder, "name": name, "dax": dedent(dax).strip("\n"), "format": fmt, "desc": desc,
              "hidden": hidden})


# ------------------------------------------------------------------------------------------------ 1 remittances
F1 = "1 Remittances"
m(F1, "Total Remittances", """
CALCULATE (
    SUM ( fact_remit_monthly[value_usd_mn] ),
    REMOVEFILTERS ( dim_corridor ),
    fact_remit_monthly[corridor] = "Total"
)""", MN, "SBP workers' remittances, all corridors (Total I+II), US$ million, for the selected period.")
m(F1, "Total Remittances (US$ bn)", "DIVIDE ( [Total Remittances], 1000 )", BN,
  "Total remittances in US$ billion for the selected period.")
m(F1, "Latest FY Key", """
COALESCE (
    CALCULATE ( MAX ( dim_fy[fy_end_year] ), dim_fy[is_complete_remit_fy] = TRUE () ),
    CALCULATE ( MAX ( dim_fy[fy_end_year] ), REMOVEFILTERS ( dim_fy ), dim_fy[is_complete_remit_fy] = TRUE () )
)""", "0", "Latest complete fiscal year in the selection (end year); falls back to the latest complete FY overall.", True)
m(F1, "Latest FY Label", """
VAR k = [Latest FY Key]
RETURN CALCULATE ( MAX ( dim_fy[fy_label] ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k )""", None,
  "Label of the latest complete fiscal year in the selection, e.g. FY2025-26.")
m(F1, "Latest FY Remittances (US$ bn)", """
VAR k = [Latest FY Key]
RETURN
    CALCULATE (
        [Total Remittances (US$ bn)],
        REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
        dim_fy[fy_end_year] = k
    )""", BN, "Remittances in the latest complete fiscal year of the selection, US$ billion.")
m(F1, "Prior FY Remittances (US$ bn)", """
VAR k = [Latest FY Key] - 1
RETURN
    CALCULATE (
        [Total Remittances (US$ bn)],
        REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
        dim_fy[fy_end_year] = k
    )""", BN, "Remittances in the fiscal year before the latest complete one, US$ billion.")
m(F1, "Latest FY YoY %", """
VAR c = [Latest FY Remittances (US$ bn)]
VAR p = [Prior FY Remittances (US$ bn)]
RETURN IF ( NOT ISBLANK ( p ), 100 * DIVIDE ( c - p, p ) )""", GROWTH,
  "Growth of the latest complete fiscal year over the year before, %.")
m(F1, "Remittances Same Months Last Year", """
VAR cur =
    CALCULATETABLE ( VALUES ( dim_date[month_index] ), dim_date[is_actual_remit] = TRUE () )
VAR firstIdx =
    CALCULATE ( MIN ( dim_date[month_index] ), REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ) )
VAR prev =
    SELECTCOLUMNS ( cur, "mi", dim_date[month_index] - 12 )
RETURN
    IF (
        MINX ( prev, [mi] ) >= firstIdx,
        CALCULATE (
            [Total Remittances],
            REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
            TREATAS ( prev, dim_date[month_index] )
        )
    )""", MN, "Total remittances in the same calendar months one year earlier, US$ million (like-for-like base).")
m(F1, "YoY %", """
VAR p = [Remittances Same Months Last Year]
RETURN IF ( NOT ISBLANK ( p ) && NOT ISBLANK ( [Total Remittances] ), 100 * DIVIDE ( [Total Remittances] - p, p ) )""",
  GROWTH, "Change vs the same months a year earlier, %. Works for a month, a fiscal year or year-to-date.")
m(F1, "MoM %", """
VAR i = MAX ( dim_date[month_index] )
VAR p =
    CALCULATE ( [Total Remittances], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_date[month_index] = i - 1 )
RETURN
    IF (
        HASONEVALUE ( dim_date[month_index] ) && NOT ISBLANK ( p ) && NOT ISBLANK ( [Total Remittances] ),
        100 * DIVIDE ( [Total Remittances] - p, p )
    )""", GROWTH, "Change vs the previous month, % (single month only).")
m(F1, "Last Actual Month Index", """
CALCULATE ( MAX ( dim_date[month_index] ), dim_date[is_actual_remit] = TRUE () )""", "0",
  "Month counter of the last month with SBP remittance data in the selection.", True)
m(F1, "Last Actual Month", """
VAR i = [Last Actual Month Index]
RETURN CALCULATE ( MAX ( dim_date[year_month] ), REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_date[month_index] = i )""",
  None, "Last month with SBP remittance data in the selection, e.g. Oct 2026.")
m(F1, "Remittances 12M Rolling", """
VAR i = [Last Actual Month Index]
VAR isFuture = MIN ( dim_date[month_index] ) > i
VAR t =
    CALCULATETABLE (
        VALUES ( fact_remit_monthly[date_key] ),
        REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), REMOVEFILTERS ( dim_corridor ),
        dim_date[month_index] > i - 12 && dim_date[month_index] <= i
    )
RETURN
    IF (
        NOT isFuture && COUNTROWS ( t ) = 12,
        CALCULATE (
            [Total Remittances],
            REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
            dim_date[month_index] > i - 12 && dim_date[month_index] <= i
        )
    )""", MN, "Sum of the 12 months ending at the last actual month in the selection, US$ million.")
m(F1, "Remittances 12M Rolling (US$ bn)", "DIVIDE ( [Remittances 12M Rolling], 1000 )", BN,
  "12-month rolling sum, US$ billion.")
m(F1, "FYTD Remittances", """
VAR i = [Last Actual Month Index]
VAR fy = CALCULATE ( MAX ( dim_date[fy_end_year] ), REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_date[month_index] = i )
RETURN
    CALCULATE (
        [Total Remittances],
        REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
        dim_date[fy_end_year] = fy && dim_date[month_index] <= i
    )""", MN, "Fiscal-year-to-date remittances (from July) up to the last actual month in the selection, US$ million.")
m(F1, "FYTD Prior Year", """
VAR i = [Last Actual Month Index] - 12
VAR fy = CALCULATE ( MAX ( dim_date[fy_end_year] ), REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_date[month_index] = i )
RETURN
    CALCULATE (
        [Total Remittances],
        REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
        dim_date[fy_end_year] = fy && dim_date[month_index] <= i
    )""", MN, "Same fiscal-year-to-date months one year earlier, US$ million.")
m(F1, "FYTD YoY %", "100 * DIVIDE ( [FYTD Remittances] - [FYTD Prior Year], [FYTD Prior Year] )", GROWTH,
  "Growth of fiscal-year-to-date remittances over the same months a year earlier, %.")
m(F1, "Remittances (PKR bn)", "SUM ( fact_pk_monthly[remit_total_pkr_bn] )", MN,
  "Remittances converted at the monthly average PKR/US$ rate, PKR billion.")
m(F1, "Real Remittances (PKR bn, FY2016 prices)", "SUM ( fact_pk_monthly[remit_real_pkr_bn_fy2016] )", MN,
  "Rupee remittances deflated with the spliced CPI index, PKR billion at FY2015-16 prices.")

# ------------------------------------------------------------------------------------------------ 2 corridors
F2 = "2 Corridors"
m(F2, "Corridor Remittances", """
IF (
    ISFILTERED ( dim_corridor[corridor] ) && HASONEVALUE ( dim_corridor[corridor] ),
    SUM ( fact_remit_monthly[value_usd_mn] ),
    CALCULATE ( SUM ( fact_remit_monthly[value_usd_mn] ), KEEPFILTERS ( fact_remit_monthly[is_top_level] = TRUE () ) )
)""", MN, "Remittances of the selected corridor(s), US$ million. Several corridors add up top-level corridors only, so "
          "groups and their members are never counted twice.")
m(F2, "Corridor Remittances (US$ bn)", "DIVIDE ( [Corridor Remittances], 1000 )", BN, "Corridor remittances, US$ billion.")
m(F2, "Map Remittances (US$ mn)", """
CALCULATE ( SUM ( fact_remit_monthly[value_usd_mn] ), KEEPFILTERS ( dim_corridor[map_include] = TRUE () ) )""", MN,
  "Remittances of located host countries (EU and other GCC shown by member country), US$ million; for the map only.")
m(F2, "Map Members", """
VAR t =
    ADDCOLUMNS (
        CALCULATETABLE ( VALUES ( dim_corridor[corridor] ), KEEPFILTERS ( dim_corridor[map_include] = TRUE () ) ),
        "@v", [Map Remittances (US$ mn)]
    )
VAR f = FILTER ( t, NOT ISBLANK ( [@v] ) )
RETURN CONCATENATEX ( f, dim_corridor[corridor] & " " & FORMAT ( [@v], "#,0" ), ", ", [@v], DESC )""", None,
  "Countries inside one map bubble with their remittances in US$ million; for the map tooltip.")
m(F2, "Corridor Share %", """
VAR total =
    CALCULATE ( SUM ( fact_remit_monthly[value_usd_mn] ), REMOVEFILTERS ( dim_corridor ), fact_remit_monthly[corridor] = "Cash" )
RETURN 100 * DIVIDE ( [Corridor Remittances], total )""", PCT, "Corridor share of cash remittances in the period, %.")
m(F2, "Corridor YoY %", """
VAR cur = CALCULATETABLE ( VALUES ( dim_date[month_index] ), dim_date[is_actual_remit] = TRUE () )
VAR prev = SELECTCOLUMNS ( cur, "mi", dim_date[month_index] - 12 )
VAR p =
    CALCULATE (
        [Corridor Remittances],
        REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
        TREATAS ( prev, dim_date[month_index] )
    )
RETURN IF ( p > 0, 100 * DIVIDE ( [Corridor Remittances] - p, p ) )""", GROWTH,
  "Corridor change vs the same months a year earlier, %.")
TOP = """
VAR t =
    ADDCOLUMNS (
        CALCULATETABLE (
            VALUES ( fact_remit_monthly[corridor] ),
            REMOVEFILTERS ( dim_corridor ),
            fact_remit_monthly[is_top_level] = TRUE ()
        ),
        "@v", CALCULATE ( SUM ( fact_remit_monthly[value_usd_mn] ), REMOVEFILTERS ( dim_corridor ), fact_remit_monthly[is_top_level] = TRUE () )
    )
VAR s = SUMX ( t, [@v] )"""
m(F2, "Top-3 Share %", TOP + "\nRETURN 100 * DIVIDE ( SUMX ( TOPN ( 3, t, [@v], DESC ), [@v] ), s )", PCT,
  "Share of the three largest top-level corridors in the period, %.")
m(F2, "HHI", TOP + "\nRETURN IF ( s > 0, SUMX ( t, POWER ( 100 * DIVIDE ( [@v], s ), 2 ) ) )", IDX,
  "Herfindahl–Hirschman concentration index over top-level corridors (0–10,000); 'Other countries' counts as one corridor.")
m(F2, "Top Corridor", TOP + "\nRETURN MAXX ( TOPN ( 1, t, [@v], DESC ), fact_remit_monthly[corridor] )", None,
  "Largest top-level corridor in the period.")
m(F2, "Corridor Rank", """
VAR cur = [Corridor Remittances]
VAR t =
    ADDCOLUMNS (
        CALCULATETABLE ( VALUES ( fact_remit_monthly[corridor] ), REMOVEFILTERS ( dim_corridor ), fact_remit_monthly[is_top_level] = TRUE () ),
        "@v", CALCULATE ( SUM ( fact_remit_monthly[value_usd_mn] ), REMOVEFILTERS ( dim_corridor ), fact_remit_monthly[is_top_level] = TRUE () )
    )
VAR isTop = SELECTEDVALUE ( dim_corridor[corridor] ) IN SELECTCOLUMNS ( t, "c", fact_remit_monthly[corridor] )
RETURN IF ( isTop && NOT ISBLANK ( cur ), COUNTROWS ( FILTER ( t, [@v] > cur ) ) + 1 )""", "0",
  "Rank of the selected corridor among top-level corridors (1 = largest); blank for totals and sub-regions.")

# ------------------------------------------------------------------------------------------------ 3 Pakistan macro
F3 = "3 Pakistan macro"


def pk_last(col: str) -> str:
    """Value of a fact_pk_monthly column in the last month of the selection that has one."""
    return f"""
VAR k = CALCULATE ( MAX ( fact_pk_monthly[date_key] ), NOT ISBLANK ( fact_pk_monthly[{col}] ) )
RETURN CALCULATE ( MAX ( fact_pk_monthly[{col}] ), fact_pk_monthly[date_key] = k )"""


m(F3, "Avg PKR/USD", "AVERAGE ( fact_pk_monthly[pkr_per_usd] )", "#,0.0",
  "Average of the monthly average PKR per US$ over the period (SBP).")
m(F3, "PKR/USD (last month)", pk_last("pkr_per_usd"), "#,0.0", "Monthly average PKR per US$ in the last month of the selection.")
m(F3, "PKR Depreciation YoY %", pk_last("pkr_depr_yoy_pct"), GROWTH,
  "Rise in PKR per US$ vs a year earlier in the last month of the selection, % (positive = weaker rupee).")
m(F3, "CPI YoY %", pk_last("cpi_yoy_pct"), PCT, "Headline CPI inflation, year on year, last month of the selection, % (SBP, spliced).")
m(F3, "Last Macro Month", """
VAR k = CALCULATE ( MAX ( fact_pk_monthly[date_key] ), NOT ISBLANK ( fact_pk_monthly[cpi_yoy_pct] ) )
RETURN CALCULATE ( MAX ( dim_date[year_month] ), REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_date[date_key] = k )""",
  None, "Last month with CPI data in the selection.")


def annual(table: str, code: str, scale: str = "") -> str:
    """Latest value in the selected years for one indicator; default country Pakistan."""
    key = "entity_id" if table == "fact_weo" else "iso3"
    return f"""
VAR iso = SELECTEDVALUE ( dim_country[iso3], "PAK" )
VAR y =
    CALCULATE ( MAX ( {table}[year] ), REMOVEFILTERS ( dim_country ), {table}[{key}] = iso, {table}[indicator_code] = "{code}", NOT ISBLANK ( {table}[value] ) )
RETURN
    CALCULATE ( MAX ( {table}[value] ), REMOVEFILTERS ( dim_country ), {table}[{key}] = iso, {table}[indicator_code] = "{code}", {table}[year] = y ){scale}"""


# ------------------------------------------------------------------------------------------------ 4 annual and peers
F4 = "4 Annual and peers"
WB = "latest year in the selection; Pakistan unless one country is selected."
m(F4, "Remittances % GDP", annual("fact_macro_annual", "BX.TRF.PWKR.DT.GD.ZS"), PCT,
  "Personal remittances received, % of GDP (World Bank), " + WB)
m(F4, "WB Remittances (US$ bn)", annual("fact_macro_annual", "BX.TRF.PWKR.CD.DT", " / 1e9"), BN,
  "Personal remittances received, US$ billion (World Bank), " + WB)
m(F4, "Debt % GDP", annual("fact_macro_annual", "DERIVED.DEBT_GDP_PCT"), PCT,
  "External debt stocks, % of GDP (derived from World Bank series), " + WB)
m(F4, "External Debt (US$ bn)", annual("fact_macro_annual", "DT.DOD.DECT.CD", " / 1e9"), BN,
  "External debt stocks, US$ billion (World Bank), " + WB)
m(F4, "Inflation % (annual)", annual("fact_macro_annual", "FP.CPI.TOTL.ZG"), PCT, "Annual average CPI inflation, % (World Bank), " + WB)
m(F4, "GDP Growth % (annual)", annual("fact_macro_annual", "NY.GDP.MKTP.KD.ZG"), PCT, "Real GDP growth, % (World Bank), " + WB)
m(F4, "GDP per Capita PPP", annual("fact_macro_annual", "OWID.GDPPC_PPP_2021"), "#,0",
  "GDP per capita, PPP, constant 2021 international $ (OWID / World Bank), " + WB)

METRIC = """
VAR code = IF ( ISCROSSFILTERED ( dim_metric ), SELECTEDVALUE ( dim_metric[indicator_code] ), "BX.TRF.PWKR.DT.GD.ZS" )
VAR isIdx = SELECTEDVALUE ( dim_metric[metric_id] ) = "fx_idx"
"""
m(F4, "Metric Value", METRIC + """
VAR iso = SELECTEDVALUE ( dim_country[iso3], "PAK" )
VAR y =
    CALCULATE ( MAX ( fact_macro_annual[year] ), REMOVEFILTERS ( dim_country ), fact_macro_annual[iso3] = iso, fact_macro_annual[indicator_code] = code )
VAR v =
    CALCULATE ( MAX ( fact_macro_annual[value] ), REMOVEFILTERS ( dim_country ), fact_macro_annual[iso3] = iso, fact_macro_annual[indicator_code] = code, fact_macro_annual[year] = y )
VAR base =
    CALCULATE ( MAX ( fact_macro_annual[value] ), REMOVEFILTERS ( dim_country ), REMOVEFILTERS ( dim_year ), fact_macro_annual[iso3] = iso, fact_macro_annual[indicator_code] = code, fact_macro_annual[year] = 2000 )
RETURN IF ( isIdx, 100 * DIVIDE ( v, base ), v )""", "#,0.0",
  "Value of the metric chosen in the metric slicer for the selected country (default Pakistan), latest year in the "
  "selection. The exchange-rate metric is an index with 2000 = 100.")
m(F4, "Pakistan Value", """CALCULATE ( [Metric Value], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "PAK" )""", "#,0.0",
  "Selected metric for Pakistan.")
m(F4, "Peer Average", """
AVERAGEX (
    CALCULATETABLE ( VALUES ( dim_country[iso3] ), REMOVEFILTERS ( dim_country ), dim_country[role] = "Peer" ),
    CALCULATE ( [Metric Value], ALLEXCEPT ( dim_country, dim_country[iso3] ) )
)""", "#,0.0", "Simple average of the selected metric over the five peers (IND, BGD, LKA, NPL, EGY).")
m(F4, "Pakistan vs Peer Gap", "[Pakistan Value] - [Peer Average]", "+#,0.0;-#,0.0;0.0",
  "Pakistan minus the simple peer average, in the unit of the selected metric.")
m(F4, "Rank among Peers", """
VAR up = SELECTEDVALUE ( dim_metric[higher_is_better], TRUE () )
VAR iso = SELECTEDVALUE ( dim_country[iso3], "PAK" )
VAR t =
    ADDCOLUMNS (
        CALCULATETABLE ( VALUES ( dim_country[iso3] ), REMOVEFILTERS ( dim_country ), dim_country[role] IN { "Pakistan", "Peer" } ),
        "@v", CALCULATE ( [Metric Value], ALLEXCEPT ( dim_country, dim_country[iso3] ) )
    )
VAR mine = MAXX ( FILTER ( t, dim_country[iso3] = iso ), [@v] )
RETURN
    IF (
        NOT ISBLANK ( mine ),
        COUNTROWS ( FILTER ( t, NOT ISBLANK ( [@v] ) && IF ( up, [@v] > mine, [@v] < mine ) ) ) + 1
    )""", "0", "Rank of the selected country (default Pakistan) among the six economies on the selected metric; 1 = best, using the "
              "direction stored in dim_metric.")

# ------------------------------------------------------------------------------------------------ 5 IMF outlook
F5 = "5 IMF outlook"
WEO = """
VAR code = SELECTEDVALUE ( dim_metric[indicator_code], "WEO.NGDP_RPCH" )
VAR iso = SELECTEDVALUE ( dim_country[iso3], "PAK" )
"""
m(F5, "WEO Value", WEO + """
VAR y =
    CALCULATE ( MAX ( fact_weo[year] ), REMOVEFILTERS ( dim_country ), fact_weo[entity_id] = iso, fact_weo[indicator_code] = code, NOT ISBLANK ( fact_weo[value] ) )
RETURN
    CALCULATE ( MAX ( fact_weo[value] ), REMOVEFILTERS ( dim_country ), fact_weo[entity_id] = iso, fact_weo[indicator_code] = code, fact_weo[year] = y )""",
  "#,0.0", "IMF WEO October 2026 value of the selected metric (actual or projection), latest year in the selection.")
m(F5, "WEO Last Actual Year", WEO + """
RETURN
    CALCULATE (
        MAX ( fact_weo[year] ), REMOVEFILTERS ( dim_country ), REMOVEFILTERS ( dim_year ),
        fact_weo[entity_id] = iso, fact_weo[indicator_code] = code, fact_weo[is_projection] = FALSE (), NOT ISBLANK ( fact_weo[value] )
    )""", "0", "Last year that the IMF reports as actual for the selected metric and economy.")
m(F5, "WEO Actual", "IF ( MAX ( dim_year[year] ) <= [WEO Last Actual Year], [WEO Value] )", "#,0.0",
  "Selected WEO metric, actual years only (solid line).")
m(F5, "WEO Projection", "IF ( MAX ( dim_year[year] ) >= [WEO Last Actual Year], [WEO Value] )", "#,0.0",
  "Selected WEO metric, projected years (dashed line); starts at the last actual year so that the lines join.")
m(F5, "WEO Avg 2026-31", WEO + """
RETURN
    CALCULATE (
        AVERAGE ( fact_weo[value] ), REMOVEFILTERS ( dim_country ), REMOVEFILTERS ( dim_year ),
        fact_weo[entity_id] = iso, fact_weo[indicator_code] = code, dim_year[weo_projection_window] = TRUE ()
    )""", "#,0.0", "Average of the selected WEO metric over the 2026–2031 window.")
m(F5, "WEO Pakistan vs Composite (pp)", """
CALCULATE ( [WEO Value], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "PAK" )
    - CALCULATE ( [WEO Value], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "PEER_COMPOSITE" )""", PP,
  "Pakistan minus the PPP-weighted South Asia peer composite, percentage points.")
m(F5, "Government Debt % GDP (latest actual)", """
VAR y =
    CALCULATE (
        MAX ( fact_weo[year] ), REMOVEFILTERS ( dim_country ), REMOVEFILTERS ( dim_year ),
        fact_weo[entity_id] = "PAK", fact_weo[indicator_code] = "WEO.GGXWDG_NGDP", fact_weo[is_projection] = FALSE (), NOT ISBLANK ( fact_weo[value] )
    )
RETURN
    CALCULATE (
        MAX ( fact_weo[value] ), REMOVEFILTERS ( dim_country ), REMOVEFILTERS ( dim_year ),
        fact_weo[entity_id] = "PAK", fact_weo[indicator_code] = "WEO.GGXWDG_NGDP", fact_weo[year] = y
    )""", PCT, "Pakistan general government gross debt, % of GDP, latest year the IMF reports as actual.")

# ------------------------------------------------------------------------------------------------ 6 traffic lights
F6 = "6 Scorecard (traffic lights)"
ALLF = ("REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), REMOVEFILTERS ( dim_year ), REMOVEFILTERS ( dim_country ), "
        "REMOVEFILTERS ( dim_corridor )")
COMMON_Y = """
VAR gy =
    MAXX (
        FILTER (
            CALCULATETABLE ( VALUES ( fact_weo[year] ), %s ),
            VAR yy = fact_weo[year]
            RETURN
                CALCULATE ( COUNTROWS ( fact_weo ), %s, fact_weo[year] = yy, fact_weo[indicator_code] = "WEO.NGDP_RPCH", fact_weo[entity_id] IN { "PAK", "PEER_COMPOSITE" }, fact_weo[is_projection] = FALSE (), NOT ISBLANK ( fact_weo[value] ) ) = 2
        ),
        fact_weo[year]
    )""" % (ALLF, ALLF)
m(F6, "KPI Value", f"""
VAR k = SELECTEDVALUE ( dim_kpi[kpi_id] )
{COMMON_Y.strip()}
RETURN
    SWITCH (
        k,
        "remit_growth", CALCULATE ( [Latest FY YoY %], {ALLF} ),
        "remit_gdp", CALCULATE ( [Remittances % GDP], {ALLF} ),
        "pkr_depr", CALCULATE ( [PKR Depreciation YoY %], {ALLF} ),
        "cpi", CALCULATE ( [CPI YoY %], {ALLF} ),
        "gdp_growth", CALCULATE ( MAX ( fact_weo[value] ), {ALLF}, fact_weo[entity_id] = "PAK", fact_weo[indicator_code] = "WEO.NGDP_RPCH", fact_weo[year] = gy ),
        "gov_debt", [Government Debt % GDP (latest actual)],
        "ext_debt", CALCULATE ( [Debt % GDP], {ALLF} ),
        "hhi", VAR fy = CALCULATE ( [Latest FY Key], {ALLF} ) RETURN CALCULATE ( [HHI], {ALLF}, dim_fy[fy_end_year] = fy )
    )""", "#,0.0", "Latest actual value of the scorecard KPI in context (not affected by period or country slicers).")
m(F6, "KPI Period", f"""
VAR k = SELECTEDVALUE ( dim_kpi[kpi_id] )
{COMMON_Y.strip()}
RETURN
    SWITCH (
        k,
        "remit_growth", CALCULATE ( [Latest FY Label], {ALLF} ),
        "hhi", CALCULATE ( [Latest FY Label], {ALLF} ),
        "pkr_depr", CALCULATE ( [Last Macro Month], {ALLF} ),
        "cpi", CALCULATE ( [Last Macro Month], {ALLF} ),
        "gdp_growth", FORMAT ( gy, "0" ),
        "remit_gdp", FORMAT ( CALCULATE ( MAX ( fact_macro_annual[year] ), {ALLF}, fact_macro_annual[iso3] = "PAK", fact_macro_annual[indicator_code] = "BX.TRF.PWKR.DT.GD.ZS" ), "0" ),
        "ext_debt", FORMAT ( CALCULATE ( MAX ( fact_macro_annual[year] ), {ALLF}, fact_macro_annual[iso3] = "PAK", fact_macro_annual[indicator_code] = "DERIVED.DEBT_GDP_PCT" ), "0" ),
        "gov_debt", FORMAT ( CALCULATE ( MAX ( fact_weo[year] ), {ALLF}, fact_weo[entity_id] = "PAK", fact_weo[indicator_code] = "WEO.GGXWDG_NGDP", fact_weo[is_projection] = FALSE () ), "0" )
    )""", None, "Period of the latest actual KPI value.")
m(F6, "KPI Status", """
VAR v = [KPI Value]
VAR gl = SELECTEDVALUE ( dim_kpi[good_min] )
VAR gh = SELECTEDVALUE ( dim_kpi[good_max] )
VAR wl = SELECTEDVALUE ( dim_kpi[warn_min] )
VAR wh = SELECTEDVALUE ( dim_kpi[warn_max] )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( v ), BLANK (),
        ( ISBLANK ( gl ) || v >= gl ) && ( ISBLANK ( gh ) || v <= gh ), "good",
        ( ISBLANK ( wl ) || v >= wl ) && ( ISBLANK ( wh ) || v <= wh ), "warning",
        "critical"
    )""", None, "Traffic-light status of the KPI in context: good, warning or critical, from the bounds in dim_kpi.")
m(F6, "KPI Status Label", """
SWITCH ( [KPI Status], "good", "● On track", "warning", "▲ Watch", "critical", "■ Alert" )""", None,
  "Status as icon + word, so the meaning never depends on colour alone.")
m(F6, "KPI Colour", "@STATUS_COLOUR@", None, "Status colour (hex) for conditional formatting; colours from src/style.py.")
m(F6, "KPI Display", """
VAR v = [KPI Value]
VAR d = SELECTEDVALUE ( dim_kpi[decimals], 1 )
VAR u = SELECTEDVALUE ( dim_kpi[unit] )
RETURN IF ( NOT ISBLANK ( v ), FORMAT ( v, IF ( d = 0, "#,0", "#,0.0" ) ) & IF ( LEFT ( u, 1 ) = "%", "%" ) )""", None,
  "KPI value as formatted text for cards.")
m(F6, "KPI Rule", "SELECTEDVALUE ( dim_kpi[rule_text] )", None, "Threshold rule in words (tooltip).")
m(F6, "KPI Benchmark Source", "SELECTEDVALUE ( dim_kpi[benchmark_source] )", None, "Where the benchmark comes from (tooltip).")
for kid, nm in [("remit_growth", "Remittance Growth"), ("remit_gdp", "Remittances % GDP"), ("pkr_depr", "PKR Depreciation"),
                ("cpi", "Inflation"), ("gdp_growth", "GDP Growth"), ("gov_debt", "Government Debt"),
                ("ext_debt", "External Debt"), ("hhi", "Concentration")]:
    m(F6, f"{nm} Status", f'CALCULATE ( [KPI Status], REMOVEFILTERS ( dim_kpi ), dim_kpi[kpi_id] = "{kid}" )', None,
      f"Traffic-light status of the '{nm}' KPI.")
m(F6, "KPIs On Track", """COUNTROWS ( FILTER ( VALUES ( dim_kpi[kpi_id] ), [KPI Status] = "good" ) ) + 0""", "0", "Number of KPIs with status good.")
m(F6, "KPIs On Watch", """COUNTROWS ( FILTER ( VALUES ( dim_kpi[kpi_id] ), [KPI Status] = "warning" ) ) + 0""", "0", "Number of KPIs with status warning.")
m(F6, "KPIs On Alert", """COUNTROWS ( FILTER ( VALUES ( dim_kpi[kpi_id] ), [KPI Status] = "critical" ) ) + 0""", "0", "Number of KPIs with status critical.")

# ------------------------------------------------------------------------------------------------ 7 seasonality
F7 = "7 Seasonality and Eid"
m(F7, "Deviation from Trend %", "AVERAGE ( fact_seasonality_monthly[deviation_pct] )", GROWTH,
  "Remittances relative to their 12-month centred trend, % (average when several months are selected).")
m(F7, "Eid Marker", """
VAR f = CALCULATE ( COUNTROWS ( dim_date ), dim_date[eid_fitr_in_month] = TRUE () ) > 0
VAR a = CALCULATE ( COUNTROWS ( dim_date ), dim_date[eid_adha_in_month] = TRUE () ) > 0
RETURN IF ( HASONEVALUE ( dim_date[date_key] ), IF ( f, "F" ) & IF ( a, "A" ) )""", None,
  "F = Eid-ul-Fitr falls in the month, A = Eid-ul-Adha (Umm al-Qura dates).")
m(F7, "Heatmap Label", """
VAR d = [Deviation from Trend %]
VAR e = [Eid Marker]
RETURN IF ( NOT ISBLANK ( d ), FORMAT ( d, "+0;-0;0" ) & IF ( LEN ( e ) > 0, " " & e ) )""", None,
  "Deviation from trend (%) with the Eid marker, for the heatmap matrix.")
m(F7, "Eid Effect %", "CALCULATE ( MAX ( analysis_eid_effects[effect_pct] ), KEEPFILTERS ( analysis_eid_effects[is_main_spec] = TRUE () ) )", GROWTH,
  "Regression effect of a month entirely inside the Eid window, % (main specification).")
m(F7, "Eid Effect Low %", "CALCULATE ( MAX ( analysis_eid_effects[effect_low_pct] ), KEEPFILTERS ( analysis_eid_effects[is_main_spec] = TRUE () ) )", GROWTH,
  "Lower 95% confidence limit of the Eid effect.")
m(F7, "Eid Effect High %", "CALCULATE ( MAX ( analysis_eid_effects[effect_high_pct] ), KEEPFILTERS ( analysis_eid_effects[is_main_spec] = TRUE () ) )", GROWTH,
  "Upper 95% confidence limit of the Eid effect.")

# ------------------------------------------------------------------------------------------------ 8 sensitivity
F8 = "8 Macro sensitivity"
m(F8, "Selected Lag", "SELECTEDVALUE ( param_lag[Lag (months)], 0 )", "0", "Months by which the macro driver leads remittances (lag slicer).")
m(F8, "Remittance Growth (log pts)", "AVERAGE ( fact_pk_monthly[remit_dlog12] )", BN,
  "12-month log change of US$ remittances × 100 (≈ %).")
m(F8, "Lagged Driver (log pts)", """
VAR i = MAX ( dim_date[month_index] ) - [Selected Lag]
VAR d = SELECTEDVALUE ( analysis_lag_correlation[driver], "PKR depreciation" )
RETURN
    IF (
        HASONEVALUE ( dim_date[month_index] ),
        CALCULATE (
            IF ( d = "PKR depreciation", MAX ( fact_pk_monthly[fx_dlog12] ), MAX ( fact_pk_monthly[cpi_dlog12] ) ),
            REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ),
            dim_date[month_index] = i
        )
    )""", BN, "12-month log change × 100 of the selected driver, the chosen number of months earlier.")
m(F8, "Correlation at Selected Lag", """
VAR k = [Selected Lag]
VAR startIdx = 2009 * 12 + 8
VAR t =
    FILTER (
        ADDCOLUMNS (
            CALCULATETABLE ( VALUES ( dim_date[month_index] ), dim_date[month_index] - k >= startIdx ),
            "@y", CALCULATE ( MAX ( fact_pk_monthly[remit_dlog12] ) ),
            "@x", [Lagged Driver (log pts)]
        ),
        NOT ISBLANK ( [@y] ) && NOT ISBLANK ( [@x] )
    )
VAR n = COUNTROWS ( t )
VAR mx = AVERAGEX ( t, [@x] )
VAR my = AVERAGEX ( t, [@y] )
VAR sxy = SUMX ( t, ( [@x] - mx ) * ( [@y] - my ) )
VAR sxx = SUMX ( t, POWER ( [@x] - mx, 2 ) )
VAR syy = SUMX ( t, POWER ( [@y] - my, 2 ) )
RETURN IF ( n >= 12, DIVIDE ( sxy, SQRT ( sxx * syy ) ) )""", DEC2,
  "Pearson r between remittance growth and the lagged driver, calculated live for the selected period (sample from Aug 2009, as in notebook 04).")
m(F8, "Lag Correlation r", "CALCULATE ( MAX ( analysis_lag_correlation[r] ), KEEPFILTERS ( analysis_lag_correlation[is_main_spec] = TRUE () ) )", DEC2,
  "Correlation at each lag, main specification (notebook 04).")
m(F8, "Lag Correlation p (HAC)", "CALCULATE ( MAX ( analysis_lag_correlation[p_hac] ), KEEPFILTERS ( analysis_lag_correlation[is_main_spec] = TRUE () ) )", "0.000",
  "Newey–West p-value at each lag, main specification (notebook 04).")
m(F8, "Rolling Correlation 36M", "AVERAGE ( fact_rolling_correlation[rolling_r_36m] )", DEC2,
  "36-month rolling correlation of remittance growth with PKR depreciation.")

# ------------------------------------------------------------------------------------------------ 9 EHI
F9 = "9 Economic Health Index"
EH = """
VAR y = CALCULATE ( MAX ( fact_pca_scores[year] ), NOT ISBLANK ( fact_pca_scores[{c}] ) )
RETURN CALCULATE ( MAX ( fact_pca_scores[{c}] ), fact_pca_scores[year] = y )"""
m(F9, "Economic Health Index", EH.format(c="ehi_0_100"), "0.0",
  "Macro stability of Pakistan, 0–100: PC1 of growth rates, inflation and ratios; higher = healthier. Latest year in the selection. It does not measure living standards.")
m(F9, "Development Index", EH.format(c="dev_index_0_100"), "0.0",
  "Long-run development index, 0–100: PC1 of all screened indicators with levels. Mostly a time trend, so it is not called health.")
m(F9, "Loading Colour", f'IF ( [Loading] < 0, "{style.DIVERGING["neg"]}", "{style.PAKISTAN}" )', None, "Bar colour: blue pushes the index up, red pushes it down.", True)
m(F9, "Explained Variance %", "SUM ( pca_variance[explained_variance_pct] )", PCT, "Variance explained by the principal component(s) in context, %.")
m(F9, "Cumulative Variance %", "MAX ( pca_variance[cumulative_variance_pct] )", PCT, "Cumulative variance explained up to the component in context, %.")
m(F9, "Loading", "SUM ( pca_loadings[loading] )", "0.000", "Loading of the indicator on the component in context.")
m(F9, "Indicators Kept", "CALCULATE ( COUNTROWS ( pca_features ), KEEPFILTERS ( pca_features[kept_final] = TRUE () ) )", MN,
  "Macro balances that enter the PCA of the health index after all screens.")
m(F9, "Indicators Screened", "COUNTROWS ( pca_features )", MN, "World Bank indicators available for Pakistan before screening.")

# ------------------------------------------------------------------------------------------------ 10 forecast
F10 = "A Forecast"
m(F10, "Forecast Model", """
SELECTEDVALUE (
    analysis_forecast_accuracy[model],
    CALCULATE ( MAX ( analysis_forecast_accuracy[model] ), REMOVEFILTERS ( analysis_forecast_accuracy ), analysis_forecast_accuracy[is_preferred] = TRUE () )
)""", None, "Model chosen in the slicer; by default the one with the lowest error and bias together.")
m(F10, "Actual Remittances (monthly)", """
IF ( MAX ( dim_date[month_index] ) <= CALCULATE ( [Last Actual Month Index], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ) ), [Total Remittances] )""",
  MN, "Actual monthly remittances for the forecast chart, US$ million.")
for nm, col, d in [("Forecast", "yhat_usd_mn", "Point forecast"), ("Forecast Low 80", "lo80_usd_mn", "Lower 80% limit"),
                   ("Forecast High 80", "hi80_usd_mn", "Upper 80% limit"), ("Forecast Low 95", "lo95_usd_mn", "Lower 95% limit"),
                   ("Forecast High 95", "hi95_usd_mn", "Upper 95% limit")]:
    m(F10, nm, f"""
VAR md = [Forecast Model]
RETURN CALCULATE ( SUM ( fact_forecast[{col}] ), fact_forecast[model] = md, fact_forecast[run] = "forecast" )""", MN,
      f"{d} of the selected model, US$ million" + ("." if nm == "Forecast" else "; meaningful for a single month only (limits do not add up)."))
m(F10, "Backtest Forecast", """
VAR md = [Forecast Model]
RETURN CALCULATE ( SUM ( fact_forecast[yhat_usd_mn] ), fact_forecast[model] = md, fact_forecast[run] = "backtest" )""", MN,
  "Hold-out prediction of the selected model, US$ million.")
m(F10, "Actual + Forecast (US$ bn)", "DIVIDE ( [Total Remittances] + [Forecast], 1000 )", BN,
  "Actual months plus point forecasts for the remaining months, US$ billion (fiscal-year totals).")
m(F10, "Forecast MAPE %", """
VAR md = [Forecast Model]
RETURN CALCULATE ( MAX ( analysis_forecast_accuracy[mape_pct] ), REMOVEFILTERS ( analysis_forecast_accuracy ), analysis_forecast_accuracy[model] = md )""",
  PCT, "Mean absolute percentage error of the selected model on the 24-month hold-out, %.")

# ------------------------------------------------------------------------------------------------ 11 dynamic titles
F11 = "B Dynamic titles"
m(F11, "Title Headline", """
"Workers' remittances reached US$ " & FORMAT ( [Latest FY Remittances (US$ bn)], "0.0" ) & " bn in " & [Latest FY Label] & " ("
    & FORMAT ( [Latest FY YoY %], "+0.0;-0.0" ) & "% on the year before)\"""", None, "Headline for the overview page.")
m(F11, "Title Corridors", """
[Top Corridor] & " is the largest corridor; the top three send " & FORMAT ( [Top-3 Share %], "0" ) & "% of remittances (HHI "
    & FORMAT ( [HHI], "#,0" ) & ")\"""", None, "Insight title for the corridor page; follows the period slicer.")
m(F11, "Title Peers", """
"Pakistan ranks #" & CALCULATE ( [Rank (peer year)], REMOVEFILTERS ( dim_country ) ) & " of 6 countries (1 = best)\"""", None,
  "Insight title for the ranked peer chart; follows the metric and fiscal-year slicers.")
m(F11, "Title Sensitivity", """
IF ( [Selected Lag] = 0, "With no lag", "When the driver leads by " & [Selected Lag] & IF ( [Selected Lag] = 1, " month", " months" ) ) & ", remittance growth and "
    & SELECTEDVALUE ( analysis_lag_correlation[driver], "PKR depreciation" ) & " have r = " & FORMAT ( [Correlation at Selected Lag], "0.00" )""", None,
  "Insight title for the sensitivity page; follows the lag and driver slicers.")
m(F11, "Title Forecast", """
VAR fy = CALCULATE ( MAX ( dim_fy[fy_end_year] ), REMOVEFILTERS ( dim_fy ) )
RETURN
    [Forecast Model] & " projects US$ "
        & FORMAT ( CALCULATE ( [Actual + Forecast (US$ bn)], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = fy ), "0.0" )
        & " bn for " & CALCULATE ( MAX ( dim_fy[fy_label] ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = fy )
        & " (hold-out error " & FORMAT ( [Forecast MAPE %], "0.0" ) & "%)\"""", None, "Insight title for the forecast page.")
m(F11, "Title Scorecard", """
[KPIs On Track] & " of " & COUNTROWS ( ALL ( dim_kpi ) ) & " indicators are on track, " & [KPIs On Watch] & " need watching and "
    & [KPIs On Alert] & " are on alert\"""", None, "Insight title for the scorecard page.")


# ------------------------------------------------------------------------------------------------ 12 report helpers
F12 = "C Report helpers"
m(F12, "Latest FY Corridor (US$ bn)", """
VAR k = [Latest FY Key]
RETURN
    CALCULATE ( [Corridor Remittances (US$ bn)], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k )""", BN,
  "Corridor remittances in the latest complete fiscal year of the selection, US$ billion.")
m(F12, "Title Top Corridor", """
VAR k = [Latest FY Key]
RETURN
    CALCULATE ( [Top Corridor] & " leads; top three corridors = " & FORMAT ( [Top-3 Share %], "0" ) & "%", REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k )
        & " (" & [Latest FY Label] & ")\"""", None, "Insight title for the corridor ranking on the overview page.")
for ent, lab in [("PAK", "Pakistan"), ("PEER_COMPOSITE", "South Asia Composite")]:
    for part in ("Actual", "Projection"):
        m(F12, f"{lab} {part}", f"""CALCULATE ( [WEO {part}], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "{ent}" )""", "#,0.0",
          f"Selected IMF WEO metric for {lab}, {'actual years (solid line)' if part == 'Actual' else 'projected years (dashed line)'}.")
m(F12, "Title Outlook", """
VAR p = CALCULATE ( [WEO Avg 2026-31], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "PAK" )
VAR c = CALCULATE ( [WEO Avg 2026-31], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "PEER_COMPOSITE" )
RETURN
    SELECTEDVALUE ( dim_metric[metric_name], "Real GDP growth, % (IMF)" ) & ": Pakistan averages " & FORMAT ( p, "0.0" ) & " in 2026-31, the South Asia composite "
        & FORMAT ( c, "0.0" )""", None, "Insight title for the IMF outlook page; follows the metric slicer.")
m(F12, "Title EHI", """
VAR hi = MAXX ( TOPN ( 1, ALL ( fact_pca_scores ), fact_pca_scores[ehi_0_100], DESC ), fact_pca_scores[year] )
VAR lo = MAXX ( TOPN ( 1, ALL ( fact_pca_scores ), fact_pca_scores[ehi_0_100], ASC ), fact_pca_scores[year] )
RETURN "Economic health peaked in " & hi & " and was lowest in " & lo""", None,
  "Insight title for the Economic Health Index chart.")
m(F12, "Title Development", """
VAR t = ALL ( fact_pca_scores[year], fact_pca_scores[dev_index_0_100] )
VAR ups =
    COUNTROWS (
        FILTER (
            t,
            VAR y = fact_pca_scores[year]
            VAR prior_year = FILTER ( t, fact_pca_scores[year] = y - 1 )
            RETURN NOT ISEMPTY ( prior_year ) && fact_pca_scores[dev_index_0_100] > MAXX ( prior_year, fact_pca_scores[dev_index_0_100] )
        )
    )
RETURN "Long-run development rose in " & ups & " of " & COUNTROWS ( t ) - 1 & " years: a trend, not health\"""", None,
  "Insight title for the development index chart.")
m(F12, "Title PCA", """
[Indicators Kept] & " of " & FORMAT ( [Indicators Screened], "#,0" ) & " indicators kept; PC1 explains "
    & FORMAT ( CALCULATE ( [Explained Variance %], pca_variance[component_num] = 1 ), "0" ) & "% of their variance\"""", None,
  "Insight title for the scree chart.")
m(F12, "Title % GDP", """
VAR f = CALCULATE ( [Remittances % GDP], REMOVEFILTERS ( dim_country ), REMOVEFILTERS ( dim_year ), dim_country[iso3] = "PAK", dim_year[year] = 2000 )
VAR l = CALCULATE ( [Remittances % GDP], REMOVEFILTERS ( dim_country ), REMOVEFILTERS ( dim_year ), dim_country[iso3] = "PAK" )
RETURN "Remittances grew from " & FORMAT ( f, "0.0" ) & "% to " & FORMAT ( l, "0.0" ) & "% of GDP since 2000\"""", None,
  "Insight title for the remittances-to-GDP chart.")
m(F12, "Title Eid", """
VAR b = CALCULATE ( [Eid Effect %], REMOVEFILTERS ( analysis_eid_effects ), analysis_eid_effects[regressor] = "pre_fitr" )
VAR a = CALCULATE ( [Eid Effect %], REMOVEFILTERS ( analysis_eid_effects ), analysis_eid_effects[regressor] = "post_fitr" )
RETURN "Remittances run " & FORMAT ( b, "+0;-0" ) & "% before Eid-ul-Fitr and " & FORMAT ( a, "+0;-0" ) & "% after it\"""", None,
  "Insight title for the Eid effect chart.")
m(F12, "Forecast Band 95 Width", "[Forecast High 95] - [Forecast Low 95]", MN, "Width of the 95% interval, US$ million (single month).", True)
m(F12, "Indicator Value", """
VAR code = SELECTEDVALUE ( dim_indicator[indicator_code] )
RETURN
    IF (
        NOT ISBLANK ( code ) && HASONEVALUE ( dim_country[iso3] ) && HASONEVALUE ( dim_year[year] ),
        COALESCE ( MAX ( fact_macro_annual[value] ), MAX ( fact_weo[value] ) )
    )""", "#,0.00", "Value of one indicator for one country and year (World Bank, OWID or IMF); for the drill-through page.")
m(F12, "Drill Title", """
VAR c = IF ( ISFILTERED ( dim_corridor[chart_group] ), SELECTEDVALUE ( dim_corridor[chart_group], "several corridors" ), "all corridors" )
VAR k = IF ( ISFILTERED ( dim_country[country] ), SELECTEDVALUE ( dim_country[country], "several countries" ), "Pakistan and peers" )
RETURN "Time series for " & c & " | " & k""", None, "Title of the drill-through page: shows the corridor and country passed to it.")
m(F12, "Data As Of", """
"Remittances to " & CALCULATE ( [Last Actual Month], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ) ) & "; CPI and exchange rate to "
    & CALCULATE ( [Last Macro Month], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ) )""", None, "Latest data months, for the info panel.")

m(F12, "Forecast FY (US$ bn)", "DIVIDE ( [Forecast], 1000 )", BN, "Sum of the monthly point forecasts in the period, US$ billion.")
m(F12, "Model Bias %", "MAX ( analysis_forecast_accuracy[bias_pct] )", "+0.0;-0.0;0.0", "Mean percentage error of the model in context on the hold-out, %; negative = forecasts too low.")
m(F12, "Model MAPE %", "MAX ( analysis_forecast_accuracy[mape_pct] )", PCT, "Hold-out error of the model in context, %.")
m(F12, "Indicator or Default", """
IF ( SELECTEDVALUE ( dim_metric[dataset], "World Bank / OWID" ) = "IMF WEO", [WEO Value], [Metric Value] )""", "#,0.0",
  "Indicator passed by drill-through (default: remittances, % of GDP) for the country and year in context.")
m(F12, "Title Drill Indicator", """SELECTEDVALUE ( dim_metric[metric_name], "Remittances, % of GDP" )""", None,
  "Title of the indicator chart on the drill-through page.")
m(F12, "Selected Metric", """SELECTEDVALUE ( dim_metric[metric_name], "Remittances, % of GDP" )""", None, "Name and unit of the selected indicator, for axis titles and subtitles.")
m(F12, "Selected Unit", """
VAR u = SELECTEDVALUE ( dim_metric[unit], "% of GDP" )
RETURN SWITCH ( u, "annual %", "% per year", "constant 2021 int'l $", "Intl. $ (2021)", "LCU per US$, 2000 = 100", "2000 = 100", u )""", None,
  "Short unit of the selected indicator, for axis titles.")
m(F12, "Title Multiples", """[Selected Metric] & ", country by country (same scale)\"""", None, "Title of the small multiples; follows the metric slicer.")
m(F12, "Title Slope", """
VAR y = CALCULATE ( MAX ( fact_macro_annual[year] ), REMOVEFILTERS (), fact_macro_annual[indicator_code] = "BX.TRF.PWKR.DT.GD.ZS" )
RETURN [Selected Metric] & ": change from 2000 to " & y""", None, "Title of the slope chart; follows the metric slicer.")
m(F12, "Title Outlook Gap", """
VAR p = CALCULATE ( [WEO Avg 2026-31], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "PAK" )
VAR c = CALCULATE ( [WEO Avg 2026-31], REMOVEFILTERS ( dim_country ), dim_country[iso3] = "PEER_COMPOSITE" )
RETURN
    "Pakistan is projected " & FORMAT ( ABS ( p - c ), "0.0" ) & IF ( p < c, " below", " above" ) & " the composite on average\"""", None,
  "Insight title for the outlook gap chart; follows the metric slicer.")
m(F12, "Title Backtest", """
VAR t = FILTER ( ADDCOLUMNS ( VALUES ( dim_date[date_key] ), "@a", [Actual Remittances (monthly)], "@f", [Backtest Forecast] ), NOT ISBLANK ( [@f] ) && NOT ISBLANK ( [@a] ) )
RETURN
    [Forecast Model] & " was too low in " & COUNTROWS ( FILTER ( t, [@f] < [@a] ) ) + 0 & " of the last " & COUNTROWS ( t ) & " known months\"""", None,
  "Insight title for the hold-out test chart.")


# ------------------------------------------------------------------------------------------------ 13 five-page design
F13 = "D Page design"
COMPLETE = "CALCULATE ( MAX ( dim_fy[fy_end_year] ), REMOVEFILTERS ( dim_fy ), dim_fy[is_complete_remit_fy] = TRUE () )"
FY_ROWS = """
VAR t =
    ADDCOLUMNS (
        CALCULATETABLE ( VALUES ( dim_fy[fy_end_year] ), REMOVEFILTERS ( dim_fy ), dim_fy[is_complete_remit_fy] = TRUE (), dim_fy[fy_end_year] >= 2001 ),
        "@v", VAR y = dim_fy[fy_end_year] RETURN CALCULATE ( [Total Remittances (US$ bn)], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = y ),
        "@l", VAR y = dim_fy[fy_end_year] RETURN CALCULATE ( MAX ( dim_fy[fy_label] ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = y )
    )"""
for part, op, txt in [("Chosen", "=", "only the fiscal year chosen in the sidebar"), ("Other", "<>", "every other complete fiscal year")]:
    m(F13, f"{part} FY Total (US$ bn)", f"""
VAR y = CALCULATE ( MAX ( dim_date[fy_end_year] ), REMOVEFILTERS ( dim_fy ) )
RETURN IF ( y {op} [Latest FY Key] && y <= {COMPLETE}, CALCULATE ( [Total Remittances (US$ bn)], REMOVEFILTERS ( dim_fy ) ) )""", BN,
      f"Remittances per fiscal year, US$ billion: {txt}. The chart keeps all years while one of them is highlighted.")
m(F13, "Hero Label", """"Workers' remittances, " & [Latest FY Label]""", None, "Label above the large number; follows the fiscal-year slicer.")
m(F13, "Hero Record", FY_ROWS + """
VAR best = TOPN ( 1, t, [@v], DESC )
VAR v = [Latest FY Remittances (US$ bn)]
RETURN IF ( v >= MAXX ( best, [@v] ), "the highest year on record", FORMAT ( DIVIDE ( v, MAXX ( best, [@v] ) ), "0%" ) & " of the record in " & MAXX ( best, [@l] ) )""", None,
  "One line under the large number: is the chosen fiscal year the record?")
m(F13, "Growth Chip", """
VAR g = [Latest FY YoY %]
VAR k = [Latest FY Key] - 1
RETURN IF ( g >= 0, "▲ ", "▼ " ) & FORMAT ( g, "+0.0;-0.0" ) & "% on " & CALCULATE ( MAX ( dim_fy[fy_label] ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k )""", None,
  "Growth on the year before as arrow, number and year; follows the fiscal-year slicer.")
m(F13, "Hero Note", FY_ROWS + """
VAR first_y = MINX ( t, dim_fy[fy_end_year] )
VAR f = FILTER ( t, dim_fy[fy_end_year] = first_y )
VAR falls = FILTER ( t, VAR y = dim_fy[fy_end_year] VAR v = [@v] RETURN y > first_y && v < MAXX ( FILTER ( t, dim_fy[fy_end_year] = y - 1 ), [@v] ) )
VAR last_fall = MAXX ( falls, dim_fy[fy_end_year] )
RETURN
    FORMAT ( DIVIDE ( [Latest FY Remittances (US$ bn)], MAXX ( f, [@v] ) ), "0" ) & "× the " & MAXX ( f, [@l] ) & " level. Declines came only in "
        & CONCATENATEX ( FILTER ( falls, dim_fy[fy_end_year] < last_fall ), [@l], ", ", dim_fy[fy_end_year], ASC )
        & " and " & MAXX ( FILTER ( falls, dim_fy[fy_end_year] = last_fall ), [@l] ) & ".\"""", None, "Note beside the gold bar on the overview page.")
m(F13, "Title FY Totals", FY_ROWS + """
VAR pairs = FILTER ( t, VAR y = dim_fy[fy_end_year] RETURN NOT ISEMPTY ( FILTER ( t, dim_fy[fy_end_year] = y - 1 ) ) )
VAR ups = FILTER ( pairs, VAR y = dim_fy[fy_end_year] VAR v = [@v] RETURN v > MAXX ( FILTER ( t, dim_fy[fy_end_year] = y - 1 ), [@v] ) )
RETURN "Growth in " & COUNTROWS ( ups ) & " of " & COUNTROWS ( pairs ) & " years\"""", None, "Insight title for the fiscal-year columns on the overview page.")
m(F13, "Corridor Share % (chosen FY)", """
VAR k = [Latest FY Key]
RETURN CALCULATE ( [Corridor Share %], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k )""", PCT,
  "Corridor share of remittances in the fiscal year chosen in the sidebar, %.")
m(F13, "Title Money", """
VAR k = [Latest FY Key]
RETURN "Where the money comes from: " & CALCULATE ( [Top Corridor], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k ) & " leads\"""", None,
  "Insight title for the corridor bars on the overview page.")
m(F13, "Subtitle Corridor Share", """"Share of " & [Latest FY Label] & ", %\"""", None, "Subtitle of the corridor bars: the fiscal year shown.")
m(F13, "KPI Text Colour", f"""IF ( [KPI Status] = "critical", "{style.INK["surface"]}", "{style.INK["primary"]}" )""", None,
  "Text colour on the status pills: white on red, dark on green and amber (contrast).", True)
m(F13, "Title Scorecard Short", """
"Macro scorecard: " & [KPIs On Track] & " on track, " & [KPIs On Watch] & " to watch, " & [KPIs On Alert] & " on alert\"""", None, "Insight title for the scorecard card.")
for nm, n in [("Next FY", 1), ("Second FY", 2)]:
    m(F13, f"{nm} Forecast (US$ bn)", f"""
VAR k = {COMPLETE} + {n}
RETURN CALCULATE ( [Actual + Forecast (US$ bn)], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k )""", '"US$ "#,0.0" bn"',
      f"Known months plus point forecasts for fiscal year {n} after the latest complete one, US$ billion.")
m(F13, "Next FY Heading", """"Next year · " & [Forecast Model] & " forecast\"""", None, "Heading of the forecast tile.")
m(F13, "Next FY Note", f"""
VAR k = {COMPLETE}
VAR b = CALCULATE ( [Total Remittances (US$ bn)], REMOVEFILTERS ( dim_date ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k )
RETURN
    CALCULATE ( MAX ( dim_fy[fy_label] ), REMOVEFILTERS ( dim_fy ), dim_fy[fy_end_year] = k + 1 ) & ", "
        & FORMAT ( 100 * DIVIDE ( [Next FY Forecast (US$ bn)] - b, b ), "+0.0;-0.0" ) & "% · monthly ranges on page 5\"""", None, "Fiscal year and growth under the forecast tile.")
m(F13, "Peer Year", """
VAR w = CALCULATE ( MAX ( fact_macro_annual[year] ), REMOVEFILTERS (), fact_macro_annual[indicator_code] = "BX.TRF.PWKR.DT.GD.ZS" )
RETURN MIN ( [Latest FY Key], w )""", "0", "World Bank year for the peer ranking: the year in which the chosen fiscal year ends, or the latest year with data.")
for nm, src, fmt in [("Metric Value (peer year)", "Metric Value", "#,0.0"), ("Pakistan Value (peer year)", "Pakistan Value", "#,0.0"),
                     ("Peer Average (peer year)", "Peer Average", "#,0.0"), ("Rank (peer year)", "Rank among Peers", "0")]:
    m(F13, nm, f"""
VAR y = [Peer Year]
RETURN CALCULATE ( [{src}], REMOVEFILTERS ( dim_year ), dim_year[year] = y )""", fmt, f"[{src}] in [Peer Year].")
m(F13, "Subtitle Peers", """[Selected Metric] & ", " & [Peer Year] & ". Follows the fiscal-year box\"""", None, "Subtitle of the ranked peer chart: indicator and year.")
m(F13, "Subtitle Six", """"All six indicators, " & [Peer Year] & ". Rank 1 = best of six\"""", None, "Subtitle of the indicator table on the peer page.")
m(F13, "Health Index (chosen year)", """
VAR y = MIN ( [Latest FY Key], MAXX ( ALL ( fact_pca_scores ), fact_pca_scores[year] ) )
VAR v = MAXX ( FILTER ( ALL ( fact_pca_scores ), fact_pca_scores[year] = y ), fact_pca_scores[ehi_0_100] )
RETURN FORMAT ( v, "0" ) & " (" & y & ")\"""", None, "Economic Health Index (0-100) in the year the chosen fiscal year ends, or the latest index year.")
m(F13, "Title Chosen FY", """"In " & [Latest FY Label] & " (change the year in the sidebar)\"""", None, "Heading of the three numbers on the macro page.")
m(F13, "Model Rolling MAPE %", "MAX ( analysis_forecast_accuracy[rolling_mape_pct] )", PCT, "Mean error of the model in context over all rolling tests, %.")


def measures() -> list[dict]:
    """All measures with the status colours filled in from src/style.py."""
    from . import style
    s = style.STATUS
    colour = (f'SWITCH ( [KPI Status], "good", "{s["good"]}", "warning", "{s["warning"]}", "critical", "{s["critical"]}", '
              f'"{style.OTHER_GREY}" )')
    out = [dict(x, dax=x["dax"].replace("@STATUS_COLOUR@", colour)) for x in M]
    names = [x["name"] for x in out]
    assert len(names) == len(set(names)), "duplicate measure name"
    return out
