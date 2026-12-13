"""Reconcile Power BI (DAX engine output) with results.json and the processed tables.

1. Open 3_Core_Analytical_Dashboard/power_bi_project/DS360_Remittances.pbip, refresh, run Secondary_Files/power_bi_checks/*.dax (Power BI Modeling MCP or DAX query view).
2. The returned rows are stored unchanged in Secondary_Files/power_bi_checks/engine_output.json.
3. `python -m src.pbi_reconcile` compares them with the pipeline → Secondary_Files/audit_logs/reconciliation_powerbi.csv.
"""
from __future__ import annotations

import json

import pandas as pd

from .kpi import METRICS
from .paths import AUDIT, PBI_CHECKS, PROCESSED
from .results import load

ENGINE = PBI_CHECKS / "engine_output.json"
REL_TOL = 1e-5                                      # results.json is rounded to 6 decimals


def expected() -> dict:
    """Pipeline value for every key of the DAX queries."""
    r = {s: {k: v["value"] for k, v in d.items()} for s, d in load().items() if s != "_meta"}
    p = lambda n: pd.read_parquet(PROCESSED / f"{n}.parquet")
    fy, pca, mac = p("fact_remit_fy"), p("fact_pca_scores").set_index("year"), p("fact_macro_annual")
    tot = fy[fy.corridor == "Total"].set_index("fy_end_year")
    q1, q2, q4, q5, q6, fc, k = (r[x] for x in ["q1", "q2", "q4", "q5", "q6", "forecast", "kpi"])
    e = {"total_fy2001": q1["first_fy_usd_mn"], "total_fy2023": tot.value_usd_mn[2023], "total_fy2026": q1["latest_fy_usd_mn"],
         "yoy_fy2021": q1["covid_fy_growth_pct"], "yoy_fy2023": q1["fx_crisis_fy_growth_pct"],
         "hhi_fy2001": q2["hhi_base"], "hhi_fy2026": q2["hhi_latest"], "top3_fy2001": q2["top3_base_pct"],
         "top3_fy2026": q2["top3_latest_pct"], "roll12_latest": q1["roll12_latest_usd_mn"], "fytd": q1["fytd_current_usd_mn"],
         "fytd_growth": q1["fytd_growth_pct"]}
    for c in ["Saudi Arabia", "UAE", "UK", "EU", "Other GCC", "USA"]:
        s = c.lower().replace(" ", "_")
        e[f"share_{c}_fy2001"], e[f"share_{c}_fy2026"] = q2[f"share_{s}_base_pct"], q2[f"share_{s}_latest_pct"]
    g = mac[(mac.iso3 == "PAK") & (mac.indicator_code == "BX.TRF.PWKR.DT.GD.ZS")].set_index("year").value
    e.update({f"remit_gdp_{y}": g[y] for y in (2000, 2015, 2025)} | {f"ehi_{y}": pca.ehi_0_100[y] for y in (2000, 2012, 2024)}
             | {f"dev_{y}": pca.dev_index_0_100[y] for y in (2000, 2012, 2024)} | {"sarima_bias": fc["sarima_bias_pct"], "sarima_mape": fc["sarima_mape_pct"]})
    for lag in range(7):
        e[f"r_PKR depreciation_lag{lag}"], e[f"r_CPI inflation_lag{lag}"] = q4[f"fx_r_lag{lag}"], q4[f"cpi_r_lag{lag}"]
    for mid, *_, ds, _u, _h, _d in METRICS:
        if ds != "IMF WEO":
            e[f"rank_{mid}"], e[f"pak_{mid}"] = q5[f"{mid}_pak_rank_2025"], q5[f"{mid}_pak_2025"]
    for mid, name in [("weo_growth", "growth"), ("weo_inflation", "inflation"), ("weo_debt", "gov_debt"),
                      ("weo_fiscal", "fiscal_balance"), ("weo_ca", "current_account")]:
        for ent in ("PAK", "PEER_COMPOSITE"):
            e[f"weo_{mid}_{ent}"] = q6[f"{name}_avg2026_31_{ent.lower()}"]
    for md in ("SARIMA", "Prophet"):
        for y in (2027, 2028):
            e[f"fc_{md}_fy{y}"] = fc[f"{md.lower()}_fy{y}_usd_mn"] / 1000
    # the numbers that the five report pages show through their own measures (chosen fiscal year = latest)
    best = fc["preferred_model"].lower()
    e.update({"page_next_fy": fc[f"{best}_fy2027_usd_mn"] / 1000, "page_second_fy": fc[f"{best}_fy2028_usd_mn"] / 1000, "page_hero": q1["latest_fy_usd_mn"] / 1000,
              "page_growth": k["remit_growth_value"], "page_share_uae": q2["share_uae_latest_pct"], "page_peer_rank": q5["remit_gdp_pak_rank_2025"],
              "page_peer_value": q5["remit_gdp_pak_2025"], "page_rolling_sarima": fc["sarima_rolling_mape_pct"],
              "page_column_fy2001": q1["first_fy_usd_mn"] / 1000, "page_column_fy2025": tot.value_usd_mn[2025] / 1000})
    for key, v in k.items():
        e["kpi_" + key.removesuffix("_value")] = v
    return e


def reconcile() -> pd.DataFrame:
    """One row per check; raises if a key is missing on either side."""
    dax, exp = json.loads(ENGINE.read_text(encoding="utf-8"))["values"], expected()
    assert set(dax) == set(exp), sorted(set(dax) ^ set(exp))
    rows = []
    for k in sorted(exp):
        a, b = dax[k], exp[k]
        num = not isinstance(b, str)
        ok = abs(a - b) <= max(abs(b) * REL_TOL, 1e-5) if num else a == b
        rows.append({"check": k, "power_bi": round(a, 6) if num else a, "pipeline": round(float(b), 6) if num else b,
                     "abs_diff": round(abs(a - b), 8) if num else "", "match": bool(ok)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    d = reconcile()
    d.to_csv(AUDIT / "reconciliation_powerbi.csv", index=False, encoding="utf-8", lineterminator="\n")
    print(f"{d.match.sum()} of {len(d)} checks match")
    print(d[~d.match].to_string())
