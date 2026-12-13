"""Generate 5_Report_and_Presentation/data_dictionary.md from the processed star schema.

Every column of every processed table must have a description here (a Phase 3 test enforces it), so the
dictionary can never drift silently from the data. Derived-attribute formulas come from `features.DERIVED_DOCS`.
"""
from __future__ import annotations

import pandas as pd

from .features import DERIVED_DOCS
from .paths import AUDIT, DOCS, PROCESSED

TABLES = {
    "dim_date": ("Dimension", "One row per month, Jul 1972–Jun 2028 (covers the forecast horizon). Key: date / date_key."),
    "dim_fy": ("Dimension", "One row per Pakistan fiscal year (Jul–Jun). Key: fy_end_year."),
    "dim_year": ("Dimension", "Calendar years 1960–2031 for annual facts. Key: year."),
    "dim_country": ("Dimension", "Pakistan, peers, aggregates/composites and corridor host countries. Key: iso3."),
    "dim_corridor": ("Dimension", "Every SBP remittance corridor (canonical name) with hierarchy and map location. Key: corridor."),
    "dim_indicator": ("Dimension", "WB WDI (1,498), OWID/derived and IMF WEO indicator metadata. Key: indicator_code."),
    "fact_remit_monthly": ("Fact", "SBP workers' remittances by corridor and month (US$ mn). Grain: month × corridor."),
    "fact_remit_fy": ("Fact", "FY sums of fact_remit_monthly. Grain: fy_end_year × corridor."),
    "fact_remit_concentration_monthly": ("Fact", "Corridor concentration per month (top-level corridors). Grain: month."),
    "fact_remit_concentration_fy": ("Fact", "Corridor concentration per FY. Grain: fy_end_year."),
    "fact_pk_monthly": ("Fact", "Pakistan monthly macro panel: remittances (US$, PKR, real), PKR/USD, CPI. Grain: month."),
    "fact_macro_annual": ("Fact", "WB / OWID / derived annual indicators for PAK, peers and SAS. Grain: iso3 × indicator × year."),
    "fact_weo": ("Fact", "IMF WEO Oct 2026 + PPP-weighted South Asia peer composite. Grain: entity × indicator × year."),
    "fact_forecast": ("Fact", "SARIMA and Prophet monthly forecasts (back-test and final) + actuals. Grain: month × model × run."),
    "fact_pca_scores": ("Fact", "Q7 PCA scores (PC1–PC5), the Economic Health Index and the long-run development index. Grain: year."),
    "pca_loadings": ("Fact", "Q7 loadings of each kept WB indicator on PC1–PC5. Grain: indicator × component."),
    "pca_features": ("Dimension", "Q7 feature-selection log for all 1,498 WB indicators (stage dropped, kept, subset, cluster). Key: indicator_code."),
    "pca_variance": ("Fact", "Q7 explained variance of every principal component (scree plot). Grain: component."),
    "fact_seasonality_monthly": ("Fact", "Q3 deviation of monthly remittances from their 12-month trend (2005+). Grain: month."),
    "fact_rolling_correlation": ("Fact", "Q4 36-month rolling correlation of remittance growth with PKR depreciation. Grain: month."),
    "analysis_eid_effects": ("Fact", "Q3 Eid regression effects for six specifications. Grain: regressor × specification."),
    "analysis_lag_correlation": ("Fact", "Q4 lag correlations with HAC p-values. Grain: driver × specification × lag."),
    "analysis_forecast_accuracy": ("Fact", "Accuracy and bias of the best variant of each forecast family in both tests. Grain: model."),
    "analysis_forecast_candidates": ("Fact", "Accuracy, bias and coverage of all forecast variants in both tests. Grain: candidate."),
    "dim_metric": ("Dimension", "Metric selector for the peer and IMF outlook pages (disconnected). Key: metric_id."),
    "dim_kpi": ("Dimension", "Traffic-light KPIs: bounds, rule text and benchmark source (src/kpi.py). Key: kpi_id."),
}

COLUMNS = {
    # keys / generic
    "date": "First day of the month (YYYY-MM-01).", "date_key": "Integer month key YYYYMM (relationship key to dim_date).",
    "month": "First day of the month (YYYY-MM-01); joins dim_date.date.", "year": "Calendar year.",
    "fy_end_year": "Pakistan fiscal year identified by its ending calendar year (FY2025-26 → 2026).",
    "fy_label": "Pakistan fiscal-year label, e.g. FY2025-26 (Jul 2025–Jun 2026).",
    "iso3": "ISO 3166-1 alpha-3 code (or aggregate id: SAS, PEER_COMPOSITE, G505, G400, G200, G001).",
    "corridor": "Canonical SBP corridor name (raw spelling variants mapped, see raw_names).",
    "level": "Hierarchy level: total, cash, encashment, group, country, sub-region.",
    "is_top_level": "True for corridors that sum exactly to the SBP cash total (no double counting).",
    "value_usd_mn": "Workers' remittances, US$ million.", "value": "Indicator value (unit in dim_indicator).",
    "indicator_code": "Indicator code (WB code, OWID.*, DERIVED.*, or WEO.<id>); joins dim_indicator.",
    "sort_order": "Display order.", "color_hex": "Fixed display colour from src/style.py (Pakistan #257de0 everywhere).",
    "lat": "Latitude of the Natural Earth 1:50m label point.", "lon": "Longitude of the Natural Earth 1:50m label point.",
    # dim_date
    "quarter_num": "Calendar quarter 1–4.", "quarter": "Calendar quarter label Q1–Q4.", "month_num": "Calendar month 1–12.",
    "month_name": "Month name.", "month_short": "Three-letter month.", "year_month": "Label 'Mon YYYY'.",
    "fiscal_month_num": "Month within the Pakistan FY (Jul = 1 … Jun = 12).", "fiscal_quarter": "FQ1 (Jul–Sep) … FQ4 (Apr–Jun).",
    "ramadan_days": "Days of Ramadan in the month (Umm al-Qura calendar via hijridate; Pakistan sighting may differ ±1 day).",
    "ramadan_share": "ramadan_days / days in month.",
    "eid_fitr_in_month": "Month contains Eid-ul-Fitr (1 Shawwal).", "eid_fitr_date": "Eid-ul-Fitr date if in this month.",
    "month_before_eid_fitr": "The month immediately before the Eid-ul-Fitr month.",
    "days_to_next_eid_fitr": "Days from the 1st of the month to the next Eid-ul-Fitr.",
    "eid_adha_in_month": "Month contains Eid-ul-Adha (10 Dhu al-Hijja).", "eid_adha_date": "Eid-ul-Adha date if in this month.",
    "month_before_eid_adha": "The month immediately before the Eid-ul-Adha month.",
    "days_to_next_eid_adha": "Days from the 1st of the month to the next Eid-ul-Adha.",
    "eid_any_in_month": "Either Eid falls in the month.", "month_before_any_eid": "Month before either Eid month.",
    "break_new_corridors_jul2018": "From Jul 2018 SBP reports Malaysia, South Africa, South Korea separately (series break).",
    "break_remitter_basis_jul2019": "From Jul 2019 corridors are by country of remitter (methodology break).",
    "rda_included_sep2020": "From Sep 2020 Roshan Digital Account inflows are part of the data (event flag).",
    "is_actual_remit": "Month has published SBP remittance data (≤ Oct 2026).",
    "is_forecast_horizon": "Month lies after the last actual (forecast window, to Jun 2028).",
    # dim_fy / dim_year
    "fy_start": "First month of the FY.", "fy_end": "Last month of the FY.",
    "remit_months": "Number of months with SBP remittance data in the FY.",
    "is_complete_remit_fy": "FY has all 12 months of remittance data.", "decade": "Decade label.",
    "weo_projection_window": "Year lies in the WEO Oct 2026 projection window 2026–2031.",
    # dim_country
    "country": "Display name.", "role": "Pakistan / Peer / Aggregate / Host corridor.",
    "imf_region": "IMF WEO analytical group (from the WEO Country Group Composition sheet).",
    "wb_region": "World Bank region (PAK from WB metadata; SAS membership verified in the audit).",
    "wb_region_note": "Note on the WB region (PAK is not in the WB SAS aggregate).", "is_pakistan": "True for Pakistan.",
    # dim_corridor
    "parent_corridor": "Parent group for members (EU, Other GCC, UAE); blank for top level.",
    "first_month": "First month with data.", "last_month": "Last month with data.",
    "raw_names": "Raw SBP spellings mapped to this canonical name.",
    "corridor_group": "Parent if any, else the corridor itself.",
    "chart_group": "Legend label: the corridor if it has its own colour, else 'All others' (drawn in one grey).",
    "chart_order": "Legend order of chart_group.",
    "region": "Broad host region (GCC, Europe, North America, Asia-Pacific, Africa, Other).",
    "map_group": "Bubble on the dashboard map: EU members together, other Gulf states together, every other country alone.",
    "map_legend": "Colour group of the map bubble (same colours as chart_group).",
    "map_lon": "Longitude of the map bubble (EU: Germany; Other GCC: Kuwait).", "map_lat": "Latitude of the map bubble (EU: Germany; Other GCC: Kuwait).",
    "short_name": "Indicator name without the World Bank's long standard phrases (chart label).",
    "map_include": "Drawn on the flow map (non-overlapping located set: top-level countries + EU/Other GCC members).",
    # dim_indicator
    "indicator_name": "Indicator name.", "unit": "Unit of measure.", "dataset": "Dataset of origin.",
    "definition": "Definition / source note.", "source_organization": "Publishing organisation.",
    # facts
    "value_flag": "ok / negligible_to_zero ('…' in SBP file recoded to 0).",
    "is_revised": "SBP marks the month as revised ('R').",
    "n_months": "Months summed into the FY value.", "is_complete_fy": "FY has all 12 months.",
    "rank_in_fy": "Rank of the top-level corridor in the FY (1 = largest).",
    "n_corridors": "Number of top-level corridors in the period.",
    "top_corridor": "Largest top-level corridor.", "top_corridor_share_pct": "Share of the largest corridor (%).",
    "pkr_per_usd": "PKR per US$, monthly average (SBP).", "pkr_per_usd_eop": "PKR per US$, end of month (SBP).",
    "cpi_yoy_pct": "Pakistan national CPI, year-on-year % (spliced 2007-08 / 2015-16 bases at Jul 2016).",
    "cpi_mom_pct": "Pakistan national CPI, month-on-month %.",
    "cpi_index_fy2016": "Chain-linked CPI index, FY2015-16 = 100 (from MoM changes).",
    "cpi_base": "CPI base year of the published figure (2007-08 or 2015-16).",
    "remit_total_usd_mn": "SBP total workers' remittances, US$ million.",
    "remit_yoy_pct": "YoY % of total remittances.", "remit_mom_pct": "MoM % of total remittances.",
    "remit_roll12_usd_mn": "12-month rolling sum of total remittances.", "remit_fytd_usd_mn": "FYTD total remittances.",
    "remit_real_yoy_pct": "YoY % of real (CPI-deflated) PKR remittances.",
    "source": "Dataset of origin.", "is_derived": "Computed in the pipeline from other indicators.",
    "entity_id": "Country ISO-3 or group id (joins dim_country.iso3).", "entity_type": "country / group / composite.",
    "indicator_id": "IMF WEO indicator id.", "is_projection": "Value is an IMF projection (per series LATEST_ACTUAL rule).",
    "is_projection_inherited": "Projection flag inherited from the country's GDP series (WEO leaves it blank for PPP series).",
    # fact_forecast
    "model": "SARIMA, Prophet, Seasonal naive (benchmark) or Actual.",
    "run": "backtest (fit before the 24-month hold-out), forecast (fit on all data) or actual.",
    "actual_usd_mn": "Actual SBP total remittances, US$ million (where available).",
    "yhat_usd_mn": "Point forecast (median, back-transformed from logs), US$ million.",
    "lo80_usd_mn": "Lower bound of the 80% interval, US$ million.", "hi80_usd_mn": "Upper bound of the 80% interval, US$ million.",
    "lo95_usd_mn": "Lower bound of the 95% interval, US$ million.", "hi95_usd_mn": "Upper bound of the 95% interval, US$ million.",
    # PCA
    "pc1": "Score on principal component 1 (standardised indicators).", "pc2": "Score on PC2.", "pc3": "Score on PC3.",
    "pc4": "Score on PC4.", "pc5": "Score on PC5.",
    "ehi_0_100": "Economic Health Index: PC1 of scale-free macro balances, sign set by six anchors (higher = healthier), 0–100 over 2000–2024.",
    "dev_index_0_100": "Long-run development index: PC1 of all screened indicators with levels, 0–100; mostly a time trend, not health.",
    "component": "Principal component (PC1–PC5).", "loading": "Loading (eigenvector weight) of the indicator on the component.",
    "explained_variance_pct": "Share of total variance explained by the component, %.",
    "abs_rank": "Rank of |loading| within the component (1 = largest).",
    "coverage_pct": "Share of non-missing years 2000–2024, %.",
    "stage_dropped": "Pipeline stage at which the indicator was dropped (blank = kept).",
    "kept_final": "Indicator kept after pruning (enters the PCA).", "in_compact_subset": "Indicator is in the compact uncorrelated subset.",
    "in_dev_index": "Indicator enters the PCA of the long-run development index.",
    "cluster": "Ward hierarchical-clustering family of the kept indicator.",
    "month_index": "Consecutive month counter, year × 12 + month (used for month arithmetic in DAX).",
    "bias_pct": "Mean percentage error on the hold-out, %; negative = forecasts too low.", "mean_error_usd_mn": "Mean error (forecast − actual) on the hold-out, US$ mn.",
    "too_low": "Hold-out months with a forecast below the actual value.", "score": "Mean over both tests of MAPE + |mean % error|; the lowest wins.",
    "coverage80_raw_pct": "Hold-out months inside the model's own (not calibrated) 80% interval, %.", "coverage95_raw_pct": "Hold-out months inside the model's own (not calibrated) 95% interval, %.",
    "candidate": "Forecast variant.", "family": "Model family: SARIMA, ETS, Prophet or Seasonal naive.", "is_family_best": "Variant with the lowest score in its family.",
    **{f"{t}_{k}": f"{d}, {w}." for t, w in (("holdout", "24-month hold-out"), ("rolling", "rolling test (12 months ahead, every 3 months since Dec 2017)"))
       for k, d in (("mape_pct", "Mean absolute percentage error, %"), ("rmse_usd_mn", "Root mean squared error, US$ mn"), ("bias_pct", "Mean percentage error, % (negative = too low)"),
                    ("mean_error_usd_mn", "Mean error, US$ mn"), ("too_low", "Forecasts below the actual value"), ("n", "Forecast months"),
                    ("coverage80_pct", "Share inside the model's own 80% interval, %"), ("coverage95_pct", "Share inside the model's own 95% interval, %"))},
    "component_num": "Principal component number (1 = largest variance).",
    "cumulative_variance_pct": "Cumulative explained variance up to this component, %.",
    "deviation_pct": "Remittances: deviation from the centred 2×12 moving-average trend, 100·ln units ≈ %.",
    "rolling_r_36m": "Pearson r of 12-month log changes (remittances vs PKR/US$) over the 36 months ending here.",
    "regressor": "Holiday regressor: share of the month inside the window before (pre_) / after (post_) the Eid.",
    "effect_label": "Readable name of the holiday regressor.", "spec": "Specification (sample start / window / transformation).",
    "effect_pct": "Effect of a month entirely inside the window, % (exp(β/100) − 1).",
    "effect_low_pct": "Lower 95% confidence limit of effect_pct (HAC).", "effect_high_pct": "Upper 95% confidence limit of effect_pct (HAC).",
    "p_value": "Two-sided p-value (Newey–West HAC, 12 lags).", "is_main_spec": "True for the specification quoted in the text.",
    "driver": "Macro driver correlated with remittance growth.", "lag_months": "Months by which the driver leads remittances (0–6).",
    "r": "Pearson correlation.", "slope": "OLS slope (log points of remittance growth per log point of the driver).",
    "p_hac": "p-value of the slope with Newey–West (HAC, 12 lags) standard errors.", "n": "Number of observations.",
    "significant_5pct": "p_hac below 0.05.", "mape_pct": "Mean absolute percentage error on the 24-month hold-out, %.",
    "rmse_usd_mn": "Root mean squared error on the hold-out, US$ mn.", "coverage80_pct": "Hold-out months inside the calibrated 80% interval, %.",
    "coverage95_pct": "Hold-out months inside the calibrated 95% interval, %.", "is_preferred": "Model with the lowest score.",
    "metric_id": "Metric identifier.", "metric_name": "Metric display name.",
    "higher_is_better": "Ranking direction: True = the highest value ranks first.",
    "kpi_id": "KPI identifier.", "kpi_name": "KPI display name.", "good_min": "Lower bound of the 'good' band (blank = none).",
    "good_max": "Upper bound of the 'good' band (blank = none).", "warn_min": "Lower bound of the 'warning' band (blank = none).",
    "warn_max": "Upper bound of the 'warning' band (blank = none).", "rule_text": "Threshold rule in words.",
    "why_it_matters": "One-line reason the KPI is on the scorecard.", "benchmark_source": "Source of the benchmark.",
    "decimals": "Decimals used when displaying the KPI.",
    "interpretability": "Heuristic interpretability score used to break near-duplicate ties (higher = easier to read).",
}


def describe(col: str) -> str | None:
    """Description of a column: explicit entry, else the derived-attribute formula, else None."""
    if col in COLUMNS:
        return COLUMNS[col]
    for k, v in DERIVED_DOCS.items():
        if col == k or col in [x.strip() for x in k.split("/")]:
            return v
    return None


def write_dictionary() -> int:
    """Write 5_Report_and_Presentation/data_dictionary.md and return the number of tables documented."""
    lines = ["# Data dictionary: processed star schema (`data/processed/`)", "",
             "Generated by `build_tools/data_dictionary.py` from the actual tables (do not edit by hand). Every table is "
             "stored as CSV and Parquet. Relationships (Power BI, single direction, one-to-many):", "",
             "- dim_date[date_key] → fact_remit_monthly, fact_pk_monthly, fact_remit_concentration_monthly",
             "- dim_fy[fy_end_year] → fact_remit_fy, fact_remit_concentration_fy",
             "- dim_corridor[corridor] → fact_remit_monthly, fact_remit_fy",
             "- dim_country[iso3] → fact_macro_annual[iso3], fact_weo[entity_id]",
             "- dim_indicator[indicator_code] → fact_macro_annual, fact_weo",
             "- dim_year[year] → fact_macro_annual, fact_weo, fact_pca_scores",
             "- dim_date[date_key] → fact_forecast; pca_features[indicator_code] → pca_loadings", ""]
    for name, (kind, desc) in TABLES.items():
        df = pd.read_parquet(PROCESSED / f"{name}.parquet")
        lines += [f"## {name} ({kind})", "", desc, "", f"Rows: {len(df):,} · Columns: {df.shape[1]}", "",
                  "| Column | Type | Non-null % | Example | Description |", "|---|---|---|---|---|"]
        for c in df.columns:
            s = df[c]
            ex = s.dropna().iloc[0] if s.notna().any() else ""
            ex = str(ex)[:28].replace("|", "/")
            lines.append(f"| `{c}` | {s.dtype} | {s.notna().mean()*100:.0f} | {ex} | {describe(c) or '**MISSING**'} |")
        lines.append("")
    lines += ["## Derived-attribute formulas", ""] + [f"- **{k}**: {v}" for k, v in DERIVED_DOCS.items()]
    (DOCS / "data_dictionary.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    counts = [{"table": n, "layer": "processed", "rows": len(pd.read_parquet(PROCESSED / f"{n}.parquet")),
               "cols": pd.read_parquet(PROCESSED / f"{n}.parquet").shape[1]} for n in TABLES]
    pd.DataFrame(counts).to_csv(AUDIT / "row_counts_processed.csv", index=False, lineterminator="\n")
    return len(TABLES)
