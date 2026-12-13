"""Render the written documents from docs_template/*.md; optionally export the final report to PDF and DOCX.

Documents to hand in go to 5_Report_and_Presentation/, working documents (WORKING below) to Secondary_Files/docs/.

The templates hold no typed results: numbers are placeholders ({{q1.cagr_pct|f1}}) for results.json, as on the web page,
and tables are built here from the same results. Secondary_Files/docs/claim_trace.md lists every number used in the final report with its source.

    python -m src.build_docs            # all Markdown documents (also the step "docs" of src.build_products)
    python -m src.build_docs --files    # also 5_Report_and_Presentation/final_report.pdf and .docx
"""
from __future__ import annotations

import json
import re
import sys

import pandas as pd

from .build_web import FORMATS, PLACEHOLDER
from .build_web import derived as web_derived
from .paths import AUDIT, CLEANED, DOCS, PROCESSED, RAW, RESULTS_JSON, TOOLS, WORK_DOCS

TEMPLATES = TOOLS / "docs_template"
WORKING = {"final_report.md", "course_alignment.md", "claim_trace.md"}              # the final report is handed in as PDF and DOCX
NOTEBOOK = {"q1": "01_q1_trajectory", "q2": "02_q2_corridors", "q3": "03_q3_seasonality", "q4": "04_q4_sensitivity", "q5": "05_q5_peers",
            "q6": "06_q6_outlook", "q7": "07_q7_pca", "forecast": "08_forecast"}
PEERS = {"pak": "Pakistan", "ind": "India", "bgd": "Bangladesh", "lka": "Sri Lanka", "npl": "Nepal", "egy": "Egypt"}
f0, f1, f2, s0, s1, bn = (FORMATS[k] for k in ("f0", "f1", "f2", "s0", "s1", "bn"))


def p_value(p: float) -> str:
    """p-value for running text: never shown as zero."""
    return "below 0.001" if p < 0.001 else f"{p:.3f}" if p < 0.01 else f"{p:.2f}"


DOC_FORMATS = {**FORMATS, "p": p_value, "s2": lambda v: f"{v:+.2f}".replace("-", "−"), "order": lambda v: f"({v[0]},{v[1]},{v[2]})({v[3]},{v[4]},{v[5]})₁₂",
               "lower": lambda v: str(v).lower()}


def md_table(head: list[str], rows: list[list]) -> str:
    """Markdown table; every column after the first is right-aligned when the first row holds a number there."""
    num = [i > 0 and re.match(r"^[−+]?[\d,.]+\S*$", str(rows[0][i])) is not None for i in range(len(head))]
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---:" if n else "---" for n in num) + "|"]
    return "\n".join(lines + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def derived(res: dict) -> dict:
    """Counts and tables for the documents, all computed from results.json, the processed tables or the logs."""
    v = {s: {k: x["value"] for k, x in d.items()} for s, d in res.items() if s != "_meta"}
    q2, q3, q5, q6, q7, fc, kpi = (v[k] for k in ("q2", "q3", "q5", "q6", "q7", "forecast", "kpi"))
    from .kpi import WORDS
    from .pbi_measures import measures
    manifest = pd.read_csv(RAW / "MANIFEST.csv")
    gap = pd.read_csv(AUDIT / "reconciliation_sbp_wb.csv").gap_vs_cy_pct.abs().max()
    names = pd.read_parquet(PROCESSED / "pca_features.parquet").set_index("indicator_code").indicator_name
    k = pd.read_parquet(PROCESSED / "dim_kpi.parquet").sort_values("sort_order")
    unit = {"% of GDP": "%", "%": "%", "% YoY": "%", "index 0–10,000": ""}
    year = q5["latest_year"]

    weo = pd.read_parquet(PROCESSED / "fact_weo.parquet")
    lka = weo[(weo.entity_id == "LKA") & (weo.indicator_id == "PCPIPCH") & (weo.year == year)].value.iloc[0]
    cpi = pd.read_parquet(CLEANED / "pk_cpi_monthly.parquet").set_index("month")
    cpi_gap = ((cpi.cpi_index_fy2016 / cpi.cpi_index_fy2016.shift(12) - 1) * 100 - cpi.cpi_yoy_pct).abs().max()
    corridors = md_table(["Corridor", "US$ billion", f"Share in {q2['latest_fy_label']}, %"],
                         [[q2[f"rank{i}_corridor"], bn(q2[f"rank{i}_usd_mn"]), f1(q2[f"rank{i}_share_pct"])] for i in range(1, 6)])
    eid = md_table(["30-day period", "Effect, %", "95% interval, %", "p-value"],
                   [[label, s1(q3[f"{i}_effect_pct"]), f"{s1(q3[f'{i}_effect_low_pct'])} to {s1(q3[f'{i}_effect_high_pct'])}", p_value(q3[f"{i}_p_value"])]
                    for i, label in (("pre_fitr", "Before Eid-ul-Fitr"), ("post_fitr", "After Eid-ul-Fitr"),
                                     ("pre_adha", "Before Eid-ul-Adha"), ("post_adha", "After Eid-ul-Adha"))])
    peers = md_table([f"{year}", "Remittances, % of GDP", "Inflation, %", "GDP per person, PPP*", "External debt, % of GDP", "GDP growth, %"],
                     [[n, f1(q5[f"remit_gdp_{i}_{year}"]), f1(q5[f"inflation_{i}_{year}"]), f0(q5[f"gdppc_ppp_{i}_{year}"]),
                       f1(q5[f"extdebt_gdp_{i}_{year}"]), f1(q5[f"growth_{i}_{year}"])] for i, n in PEERS.items()]
                     + [["**Pakistan's rank of 6**"] + [int(q5[f"{m}_pak_rank_{year}"]) for m in ("remit_gdp", "inflation", "gdppc_ppp", "extdebt_gdp", "growth")]])
    outlook = md_table(["Average 2026–2031", "GDP growth, %", "Inflation, %", "Fiscal balance, % of GDP", "Government debt, % of GDP"],
                       [[n, f1(q6[f"growth_avg2026_31_{i}"]), f1(q6[f"inflation_avg2026_31_{i}"]), f1(q6[f"fiscal_balance_avg2026_31_{i}"]),
                         f1(q6[f"gov_debt_avg2026_31_{i}"])] for i, n in {**PEERS, "peer_composite": "South Asia composite"}.items()])
    accuracy = md_table(["Model", "Error (MAPE), %", "Bias, %", "Months too low", "RMSE, US$ million", "Error in the rolling test, %"],
                        [[label, f1(fc[f"{m}_mape_pct"]), s1(fc[f"{m}_bias_pct"]), int(fc[f"{m}_too_low"]), f0(fc[f"{m}_rmse_usd_mn"]), f1(fc[f"{m}_rolling_mape_pct"])]
                         for m, label in (("sarima", "SARIMA"), ("ets", "ETS"), ("prophet", "Prophet"), ("seasonal_naive", "Seasonal naive (benchmark)"))])
    bands = md_table(["Months inside the band", "80% band, as the model gives it", "95% band, as the model gives it", "Width multiplied by (80% / 95%)"],
                     [[label, f"{f0(fc[f'{m}_rolling_coverage80_pct'])}%", f"{f0(fc[f'{m}_rolling_coverage95_pct'])}%",
                       f"{f1(fc[f'{m}_band_factor80'])} / {f1(fc[f'{m}_band_factor95'])}"] for m, label in (("sarima", "SARIMA"), ("prophet", "Prophet"))])
    funnel = md_table(["Step", "Indicators left"],
                      [["World Bank file for Pakistan", f0(q7["n_indicators_input"])], ["At least 80% of the years 2000–2024 present", f0(q7["n_after_coverage"])],
                       ["No gaps at the start or the end", f0(q7["n_after_edge"])], ["Not almost constant", f0(q7["n_after_nzv"])],
                       ["No amounts: only percentages, ratios, rates and values per person", f0(q7["n_after_scale_free"])],
                       ["Only macroeconomic balances and growth rates", f0(q7["n_after_macro"])],
                       ["No pair with a correlation above 0.95", f0(q7["n_kept_r095"])], ["Compact subset", len(q7["compact_subset"])]])
    subset = "\n".join(f"- {names[c]} (`{c}`)" for c in q7["compact_subset"])
    score = md_table(["KPI", "Latest value", "Period", "Status"],
                     [[r.kpi_name, f"{f1(kpi[f'{r.kpi_id}_value']) if r.kpi_id != 'hhi' else f0(kpi['hhi_value'])}{unit[r.unit] if r.unit in unit else ''}",
                       kpi[f"{r.kpi_id}_period"], WORDS[kpi[f"{r.kpi_id}_status"]]] for r in k.itertuples()])
    rules = md_table(["KPI", "Rule", "Source of the limit"], [[r.kpi_name, r.rule_text, r.benchmark_source] for r in k.itertuples()])
    out = {**web_derived(res), "corridor_table": corridors, "eid_table": eid, "peer_table": peers, "outlook_table": outlook, "accuracy_table": accuracy, "band_table": bands,
           "funnel_table": funnel, "subset_list": subset, "kpi_table": score, "kpi_rules": rules,
           "n_raw": int((~manifest.filename.str.endswith(".txt")).sum()), "n_audit": len(pd.read_csv(AUDIT / "audit_findings.csv")),
           "n_missing_log": len(pd.read_csv(AUDIT / "missing_value_log.csv")), "n_tables": len(pd.read_csv(AUDIT / "row_counts_processed.csv")),
           "n_measures": len(measures()), "sbp_wb_gap": gap, "lka_inflation_imf": lka, "r2_pct": 100 * q3["r_squared"],
           "growth_gap_abs": abs(q6["growth_gap_pak_vs_composite_proj_pp"]), "pca_years": q7["ehi_last_year"] - q7["ehi_first_year"] + 1, "max_components": q7["ehi_last_year"] - q7["ehi_first_year"],
           "cpi_join_gap": cpi_gap, "n_subset": len(q7["compact_subset"]),
           "n_reconciled": len(pd.read_csv(AUDIT / "reconciliation_powerbi.csv"))}
    return {key: x if isinstance(x, dict) else {"value": x, "unit": "", "source": "build_tools/build_docs.py"} for key, x in out.items()}


def render(template: str, results: dict) -> str:
    """Fill the placeholders as plain Markdown; unknown keys or formats stop the build."""
    out = PLACEHOLDER.sub(lambda m: str(DOC_FORMATS[m.group(3) or "text"](results[m.group(1)][m.group(2)]["value"])), template)
    left = re.findall(r"\{\{.*?\}\}", out)
    if left:
        raise ValueError(f"placeholders not understood: {left}")
    return out


def claim_trace(template: str, results: dict) -> str:
    """One row for each number in the final report: shown value, key in results.json, notebook."""
    rows, seen = [], set()
    for m in PLACEHOLDER.finditer(template):
        section, key, fmt = m.group(1), m.group(2), m.group(3) or "text"
        if (section, key, fmt) in seen or (section == "derived" and "\n" in str(results[section][key]["value"])):
            continue
        seen.add((section, key, fmt))
        x = results[section][key]
        where = f"`notebooks/{NOTEBOOK[section]}.ipynb`" if section in NOTEBOOK else "`src/kpi.py`" if section == "kpi" else "`build_tools/build_docs.py`, `build_tools/build_web.py`"
        rows.append([DOC_FORMATS[fmt](x["value"]), f"`{section}.{key}`", where, str(x.get("source") or "").replace("|", "∣")])
    return ("# Where each number in the final report comes from\n\n_Generated by `python -m src.build_docs`. Do not edit by hand._\n\n"
            "Every number in the text of `final_report.md` is read from `results.json` under the key shown here. The notebook computes it from "
            "the raw data. The tables in the report use the same file.\n\n"
            + md_table(["Shown in the report", "Key in results.json", "Computed in", "Data or method"], rows) + "\n")


def load_results() -> dict:
    res = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    return {**res, "derived": derived(res)}


def documents() -> dict[str, str]:
    """Every generated document: file name → text."""
    res = load_results()
    out = {f.name: render(f.read_text(encoding="utf-8"), res) for f in sorted(TEMPLATES.glob("*.md"))}
    out["claim_trace.md"] = claim_trace((TEMPLATES / "final_report.md").read_text(encoding="utf-8"), res)
    return out


def target(name: str):
    """Where a generated document is stored."""
    return (WORK_DOCS if name in WORKING else DOCS) / name


def build() -> list[str]:
    docs = documents()
    for name, text in docs.items():
        target(name).write_text(text, encoding="utf-8", newline="\n")
    return list(docs)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print("  " + ", ".join(build()))
    if "--files" in sys.argv:
        from .export_report import write_docx, write_pdf
        print(f"  {write_pdf()}\n  {write_docx()}")
