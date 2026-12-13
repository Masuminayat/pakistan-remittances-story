"""Render the 'Key findings' block of PROJECT_BRAIN.md from reports/results.json (numbers are never typed by hand).

    python -m src.findings            # print the markdown
    python -m src.findings --write    # replace the block between the markers in ../PROJECT_BRAIN.md
"""
from __future__ import annotations

import sys

import pandas as pd

from .paths import PROJECT
from .results import load

START, END = "<!-- findings:start -->", "<!-- findings:end -->"


def render() -> str:
    """Markdown bullets, one per question, every number read from results.json."""
    r = {s: {k: v["value"] for k, v in d.items()} for s, d in load().items() if s != "_meta"}
    q1, q2, q3, q4, q5, q6, q7, fc = (r[k] for k in ["q1", "q2", "q3", "q4", "q5", "q6", "q7", "forecast"])
    L = q5["latest_year"]
    lines = [
        f"- **Q1 trajectory:** {q1['first_fy_label']} US$ {q1['first_fy_usd_mn']/1000:.1f} bn → {q1['latest_fy_label']} "
        f"US$ {q1['latest_fy_usd_mn']/1000:.1f} bn (×{q1['growth_multiple']:.0f}, CAGR {q1['cagr_pct']:.1f}%); declines only in "
        f"{', '.join(q1['decline_fys'])}; FY2020-21 {q1['covid_fy_growth_pct']:+.1f}%, FY2022-23 {q1['fx_crisis_fy_growth_pct']:+.1f}%; "
        f"WB % of GDP {q1['wb_remit_gdp_2000_pct']:.1f}% (2000) → {q1['wb_remit_gdp_latest_pct']:.1f}% ({q1['wb_remit_gdp_latest_year']}).",
        f"- **Q2 corridors ({q2['latest_fy_label']}):** {q2['rank1_corridor']} {q2['rank1_share_pct']:.1f}%, {q2['rank2_corridor']} "
        f"{q2['rank2_share_pct']:.1f}%, {q2['rank3_corridor']} {q2['rank3_share_pct']:.1f}% (top-3 {q2['top3_latest_pct']:.0f}%); HHI "
        f"{q2['hhi_latest']:,.0f} (peak {q2['hhi_peak']:,.0f} in {q2['hhi_peak_fy']}); since {q2['base_fy_label']} Europe "
        f"{q2['europe_share_change_pp']:+.0f} pp, Gulf {q2['gulf_share_change_pp']:+.0f} pp.",
        f"- **Q3 seasonality/Eid:** month in the 30 days before Eid-ul-Fitr (≈ Ramadan) {q3['pre_fitr_effect_pct']:+.1f}% "
        f"(CI {q3['pre_fitr_effect_low_pct']:+.1f} to {q3['pre_fitr_effect_high_pct']:+.1f}), before Eid-ul-Adha "
        f"{q3['pre_adha_effect_pct']:+.1f}%; after Eid {q3['post_fitr_effect_pct']:+.1f}% / {q3['post_adha_effect_pct']:+.1f}% "
        f"(timing shift); R² {q3['r_squared']:.2f}; robust across 6 specs.",
        f"- **Q4 sensitivity:** remittance growth vs PKR depreciation r = {q4['fx_r_lag0']:.2f} (HAC p = {q4['fx_p_hac_lag0']:.4f}), "
        f"excl. 2022–23 r = {q4['fx_r_lag0_excl_2022_23']:.2f}, pre-2020 r = {q4['fx_r_lag0_pre2020']:.2f} (n.s.); CPI n.s. "
        f"(HAC p = {q4['cpi_p_hac_lag0']:.2f}); FX-gap window Jul 2022–Sep 2023 on average {q4['gap_main_avg']:.0f} log pts "
        f"(p = {q4['gap_main_avg_p']:.4f}), wider window {q4['gap_wide_avg']:.0f} (p = {q4['gap_wide_avg_p']:.4f}); annual PAK r = {q4['annual_pak_r_depr']:.2f}.",
        f"- **Q5 peers ({L}):** remittances {q5[f'remit_gdp_pak_{L}']:.1f}% of GDP (rank #{q5[f'remit_gdp_pak_rank_{L}']} of 6; "
        f"Nepal {q5[f'remit_gdp_npl_{L}']:.1f}%); income rank #{q5[f'gdppc_ppp_pak_rank_{L}']}, growth #{q5[f'growth_pak_rank_{L}']}, "
        f"currency #{q5[f'fx_idx_pak_rank_{L}']}; external debt US$ {q5['ext_debt_usd_bn_pak']:.0f} bn "
        f"({q5[f'extdebt_gdp_pak_{L}']:.0f}% of GDP).",
        f"- **Q6 IMF outlook 2026–31:** PAK growth {q6['growth_avg2026_31_pak']:.1f}% vs South Asia composite "
        f"{q6['growth_avg2026_31_peer_composite']:.1f}%; inflation {q6['inflation_avg2026_31_pak']:.1f}% vs "
        f"{q6['inflation_avg2026_31_peer_composite']:.1f}%; gov. debt {q6['gov_debt_pak_2026']:.0f}% → {q6['gov_debt_pak_2031']:.0f}% of GDP; "
        f"PAK slower than composite in {q6['growth_years_below_composite']} of {q6['growth_actual_years_compared']} years since 2005; "
        f"missing: {', '.join(q6['missing_projection_cells'])}.",
        f"- **Q7 PCA:** {q7['n_indicators_input']:,} → {q7['n_kept_r095']} indicators → compact subset of {len(q7['compact_subset'])} "
        f"(max |r| {q7['compact_subset_max_r']:.2f}); PC1 {q7['pc1_var_pct']:.0f}% of variance; health index highest in "
        f"{q7['ehi_peak_year']}, lowest in {q7['ehi_low_year']} (weakest years {', '.join(map(str, q7['ehi_lowest_years']))}; rose in "
        f"{q7['ehi_years_up']} of 24 years); all anchors and all {q7['ehi_n_debt_inflation']} debt/inflation measures load the right way; "
        f"long-run development index (levels, {q7['dev_n_kept']} indicators) rose in {q7['dev_years_up']} of 24 years.",
        f"- **Forecast:** back-test MAPE SARIMA {fc['sarima_mape_pct']:.1f}%, Prophet {fc['prophet_mape_pct']:.1f}%, ETS {fc['ets_mape_pct']:.1f}%, naive "
        f"{fc['seasonal_naive_mape_pct']:.1f}%; bias SARIMA {fc['sarima_bias_pct']:+.1f}% (first version {fc['first_version_bias_pct']:+.1f}%), Prophet "
        f"{fc['prophet_bias_pct']:+.1f}%; rolling 12-month MAPE SARIMA {fc['sarima_rolling_mape_pct']:.1f}%, Prophet "
        f"{fc['prophet_rolling_mape_pct']:.1f}% → preferred {fc['preferred_model']}; FY2026-27 US$ {fc['sarima_fy2027_usd_mn']/1000:.1f} bn "
        f"(Prophet {fc['prophet_fy2027_usd_mn']/1000:.1f}), FY2027-28 US$ {fc['sarima_fy2028_usd_mn']/1000:.1f} bn "
        f"(Prophet {fc['prophet_fy2028_usd_mn']/1000:.1f}).",
    ]
    return "\n".join([START, f"_Generated by `python -m src.findings` from `reports/results.json` "
                             f"({load()['_meta']['generated']}). Do not edit by hand._", *lines, END])


def write() -> None:
    """Replace (or append) the findings block in PROJECT_BRAIN.md."""
    brain = PROJECT.parent / "PROJECT_BRAIN.md"
    s = brain.read_text(encoding="utf-8")
    block = render()
    if START in s:
        s = s[:s.index(START)] + block + s[s.index(END) + len(END):]
    else:
        s = s.replace("_(filled in Phase 4 from `reports/results.json` only)_", block)
    brain.write_text(s, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    write() if "--write" in sys.argv else print(render())
