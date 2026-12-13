"""Export small, aggregated JSON files for the Plotly.js web story (4_Interactive_Web_Story/data/*.json).

Every file is column-oriented ({"columns": [...], "data": {col: [values]}}) with NaN → null and a `meta` block
(source line, units, generated-from table) so the page never needs to hard-code a number or a caption.
Phase 4–6 outputs (forecast, PCA, seasonality results) are added by later phases through `export_results_json`.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

from . import style
from .common import COUNTRY_NAMES, PEERS
from .paths import AUDIT, PROCESSED, WEB_DATA

SRC_SBP = "Source: State Bank of Pakistan, Workers' Remittances (monthly, US$ mn)."
SRC_WB = "Source: World Bank WDI (2026 release); OWID for GDP per capita PPP (constant 2021 int'l $)."
SRC_WEO = "Source: IMF World Economic Outlook, October 2026 (projections from 2026; country FY bases differ)."


def p(name: str) -> pd.DataFrame:
    """Read a processed star-schema table."""
    return pd.read_parquet(PROCESSED / f"{name}.parquet")


def _clean(v):
    if isinstance(v, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(v).strftime("%Y-%m-%d")
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return None if math.isnan(v) else round(float(v), 4)
    if v is pd.NA or v is None:
        return None
    return v


def to_payload(df: pd.DataFrame, meta: dict) -> dict:
    """Column-oriented JSON payload with cleaned scalars."""
    return {"meta": meta, "columns": list(df.columns),
            "data": {c: [_clean(v) for v in df[c].tolist()] for c in df.columns}}


def write_json(name: str, payload: dict) -> int:
    """Write 4_Interactive_Web_Story/data/<name>.json (compact, UTF-8, LF) and return its size in bytes."""
    path = WEB_DATA / f"{name}.json"
    txt = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    path.write_text(txt, encoding="utf-8", newline="\n")
    return len(txt.encode("utf-8"))


def radar(macro: pd.DataFrame, years: int = 5) -> dict:
    """Min-max scores (0 = weakest of the six countries, 100 = strongest) for the latest year and the last-`years` average.

    Direction comes from dim_metric.higher_is_better: where lower is better the score is inverted (100 - score).
    """
    dm = p("dim_metric").query("dataset == 'World Bank / OWID'")
    d = macro[macro.iso3.isin(PEERS) & macro.indicator_code.isin(dm.indicator_code)][["iso3", "indicator_code", "year", "value"]]
    base = d[(d.indicator_code == "PA.NUS.FCRF") & (d.year == 2000)].set_index("iso3").value
    fx = d.indicator_code == "PA.NUS.FCRF"
    d = d.assign(value=d.value.where(~fx, d.value / d.iso3.map(base) * 100))           # exchange rate → index, 2000 = 100
    last = int(d.groupby(["iso3", "indicator_code"]).year.max().min())                  # latest year that every series has
    rows = []
    for period, lo in ((str(last), last), (f"{last - years + 1}–{last} average", last - years + 1)):
        v = d[d.year.between(lo, last)].groupby(["indicator_code", "iso3"]).value.mean().unstack()
        for x in dm.itertuples():
            raw = v.loc[x.indicator_code, PEERS]
            score = (raw - raw.min()) / (raw.max() - raw.min()) * 100
            if not x.higher_is_better:
                score = 100 - score
            rows += [{"period": period, "metric": x.metric_name, "unit": x.unit, "higher_is_better": bool(x.higher_is_better),
                      "iso3": i, "value": raw[i], "score": score[i]} for i in PEERS]
    return to_payload(pd.DataFrame(rows), {
        "source": SRC_WB, "note": "Min-max score among the six countries: 100 = best, 0 = weakest. Inverted where lower is better "
        "(inflation, external debt, exchange-rate index). Scores compare these six countries only."})


def export() -> dict[str, int]:
    """Build every web JSON from data/processed and return {file: bytes}."""
    out = {}
    pk = p("fact_pk_monthly")
    fr = p("fact_remit_fy")
    fm = p("fact_remit_monthly")
    dc = p("dim_corridor")
    dd = p("dim_date")
    macro = p("fact_macro_annual")
    weo = p("fact_weo")

    # 1. meta: colours, events, names (single source of truth for the page styling)
    out["meta"] = write_json("meta", {
        "country_colors": style.COUNTRY_COLORS, "corridor_colors": style.CORRIDOR_COLORS,
        "corridor_order": style.CORRIDOR_ORDER, "other_grey": style.OTHER_GREY, "loading_colors": {"up": style.PAKISTAN, "down": style.DIVERGING["neg"]}, "context_grey": style.CONTEXT_GREY, "highlight": style.HIGHLIGHT,
        "country_names": {**COUNTRY_NAMES, **style.COUNTRY_NAMES}, "peers": PEERS,
        "events": [{"date": d, "label": l} for d, l in style.EVENTS],
        "last_actual_remit_month": pk.loc[pk.remit_total_usd_mn.notna(), "month"].max().strftime("%Y-%m-%d"),
        "sources": {"sbp": SRC_SBP, "wb": SRC_WB, "weo": SRC_WEO}})

    # 2. monthly Pakistan series (remittances + FX + CPI), 2000 onwards
    cols = ["month", "remit_total_usd_mn", "remit_yoy_pct", "remit_roll12_usd_mn", "remit_dlog12", "pkr_per_usd",
            "pkr_depr_yoy_pct", "fx_dlog12", "cpi_yoy_pct", "cpi_dlog12", "remit_total_pkr_bn", "remit_real_pkr_bn_fy2016", "remit_real_yoy_pct"]
    m = pk[pk.month >= "2000-01-01"][cols].merge(
        dd[["date", "fy_label", "ramadan_days", "eid_fitr_in_month", "eid_adha_in_month"]],
        left_on="month", right_on="date").drop(columns="date")
    out["pk_monthly"] = write_json("pk_monthly", to_payload(m, {"source": SRC_SBP + " SBP PKR/USD and CPI.",
                                                                "unit_remit": "US$ mn", "table": "fact_pk_monthly"}))

    # 3. FY totals + concentration
    tot = fr[fr.corridor == "Total"][["fy_end_year", "value_usd_mn", "is_complete_fy", "yoy_pct"]]
    conc = p("fact_remit_concentration_fy")[["fy_end_year", "top3_share_pct", "hhi", "top_corridor",
                                             "top_corridor_share_pct"]]
    fy = p("dim_fy")[["fy_end_year", "fy_label"]].merge(tot, on="fy_end_year").merge(conc, on="fy_end_year", how="left")
    out["remit_fy"] = write_json("remit_fy", to_payload(fy, {"source": SRC_SBP, "unit": "US$ mn",
                                                             "table": "fact_remit_fy + fact_remit_concentration_fy"}))

    # 4. corridor shares by FY (top-level corridors only; they sum to the cash total)
    sh = fr[fr.is_top_level & (fr.fy_end_year >= 2001)][["fy_end_year", "corridor", "value_usd_mn",
                                                         "share_of_cash_pct", "is_complete_fy", "rank_in_fy"]]
    out["corridors_fy"] = write_json("corridors_fy", to_payload(sh, {
        "source": SRC_SBP, "note": "Malaysia, South Africa, South Korea reported separately from Jul 2018 "
                                   "(previously inside 'Other countries'); country-of-remitter basis from Jul 2019."}))

    # 5. flow map: located corridors (no double counting) with FY values
    loc = dc[dc.map_include][["corridor", "iso3", "lat", "lon", "parent_corridor", "region"]]
    fl = fr[fr.corridor.isin(loc.corridor) & (fr.fy_end_year >= 2001)][["fy_end_year", "corridor", "value_usd_mn",
                                                                        "is_complete_fy"]].merge(loc, on="corridor")
    pak = p("dim_country").set_index("iso3").loc["PAK", ["lat", "lon"]]
    out["flow_map"] = write_json("flow_map", to_payload(fl, {
        "source": SRC_SBP + " Locations: Natural Earth 1:50m label points.",
        "destination": {"iso3": "PAK", "lat": float(pak.lat), "lon": float(pak.lon)},
        "note": "EU and Other GCC drawn as their member countries; 'Other countries' not located."}))

    # 6. Rosling bubble: x = GDP pc PPP (OWID, const 2021 $), y = remittances % GDP (WB), size = remittances US$ (WB)
    piv = macro[macro.indicator_code.isin(["OWID.GDPPC_PPP_2021", "BX.TRF.PWKR.DT.GD.ZS", "BX.TRF.PWKR.CD.DT"])].pivot_table(
        index=["iso3", "year"], columns="indicator_code", values="value").reset_index()
    piv["remit_usd_bn"] = piv.pop("BX.TRF.PWKR.CD.DT") / 1e9
    b = piv.rename(columns={"OWID.GDPPC_PPP_2021": "gdppc_ppp_const2021", "BX.TRF.PWKR.DT.GD.ZS": "remit_gdp_pct"})
    b = b[b.iso3.isin(PEERS) & b.year.between(2000, 2025)].sort_values(["year", "iso3"])
    out["bubble"] = write_json("bubble", to_payload(b, {
        "source": "Sources: OWID (GDP per capita, PPP, constant 2021 int'l $); World Bank WDI (personal remittances, "
                  "% of GDP and US$).", "x_unit": "constant 2021 int'l $ (PPP)",
        "y_unit": "% of GDP", "size_unit": "remittances, US$ billion"}))

    # 7. peer annual panel (Q5 / radar inputs): wide by indicator, incl. SAS
    keep = ["BX.TRF.PWKR.DT.GD.ZS", "FP.CPI.TOTL.ZG", "NY.GDP.PCAP.PP.CD", "DERIVED.DEBT_GDP_PCT",
            "NY.GDP.MKTP.KD.ZG", "PA.NUS.FCRF", "BX.TRF.PWKR.CD.DT", "DT.DOD.DECT.CD", "OWID.GDPPC_PPP_2021"]
    pa = macro[macro.indicator_code.isin(keep) & (macro.year >= 2000)].pivot_table(
        index=["iso3", "year"], columns="indicator_code", values="value").reset_index()
    out["peers_annual"] = write_json("peers_annual", to_payload(pa, {"source": SRC_WB, "table": "fact_macro_annual"}))

    # 8. WEO outlook: peers + composite + official groups, 2015–2031, actual vs projection
    w = weo[(weo.year >= 2015) & weo.indicator_id.isin(["NGDP_RPCH", "PCPIPCH", "GGXCNL_NGDP", "GGXWDG_NGDP",
                                                         "BCA_NGDPD", "PPPPC"])
            & weo.entity_id.isin(PEERS + ["PEER_COMPOSITE", "G505", "G400"])]
    w = w[["entity_id", "indicator_id", "year", "value", "is_projection"]]
    out["weo"] = write_json("weo", to_payload(w, {"source": SRC_WEO, "composite": "PEER_COMPOSITE = IND, BGD, LKA, "
                                                  "NPL weighted by PPP GDP (WEO aggregation method; validated by "
                                                  "reproducing G505 from its 30 members)."}))

    # 9. monthly top-level corridor values (small-multiples / stacked area), Jul 2001 onwards
    mm = fm[fm.is_top_level & (fm.month >= "2001-07-01")][["month", "corridor", "value_usd_mn", "share_of_cash_pct"]]
    out["corridors_monthly"] = write_json("corridors_monthly", to_payload(mm, {"source": SRC_SBP}))

    # 10. reconciliation SBP vs WB
    rec = pd.read_csv(AUDIT / "reconciliation_sbp_wb.csv")
    out["reconciliation"] = write_json("reconciliation", to_payload(
        rec.drop(columns="explanation"), {"source": SRC_SBP + " " + SRC_WB, "explanation": rec.explanation.iloc[0]}))

    # 11–14. Phase 4 outputs (only when the notebooks have run)
    if (PROCESSED / "fact_forecast.parquet").exists():
        ff = p("fact_forecast")
        ff = ff[(ff.run == "forecast") | ((ff.run == "actual") & (ff.month >= "2020-01-01"))].drop(columns="date_key")
        out["forecast"] = write_json("forecast", to_payload(ff, {
            "source": SRC_SBP + " Forecasts: this project (SARIMA and Prophet with Eid regressors), not official.",
            "unit": "US$ mn"}))
    if (PROCESSED / "fact_pca_scores.parquet").exists():
        sc = p("fact_pca_scores")[["year", "ehi_0_100", "dev_index_0_100", "pc1", "pc2"]]
        out["ehi"] = write_json("ehi", to_payload(sc, {
            "source": "World Bank WDI, Pakistan all-indicators file; PCA by this project (Q7).", "unit": "0–100"}))
    if (PROCESSED / "fact_pk_monthly.parquet").exists():
        from .seasonality import design
        rm = p("fact_pk_monthly").set_index("month").remit_total_usd_mn.dropna()
        d = design(rm, "2005-01-01")
        hm = pd.DataFrame({"month": d.index, "deviation_pct": d.y.values})
        hm = hm.merge(dd[["date", "eid_fitr_in_month", "eid_adha_in_month"]], left_on="month", right_on="date").drop(columns="date")
        out["seasonality"] = write_json("seasonality", to_payload(hm, {
            "source": SRC_SBP + " Detrended with a centred 2×12 moving average; Eid dates Umm al-Qura.",
            "unit": "% deviation from 12-month trend"}))
    out["radar"] = write_json("radar", radar(macro))
    if (PROCESSED / "analysis_lag_correlation.parquet").exists():
        lc = p("analysis_lag_correlation").query("is_main_spec")[["driver", "lag_months", "r", "p_hac", "n"]]
        out["lag_correlation"] = write_json("lag_correlation", to_payload(lc, {
            "source": SRC_SBP + " SBP PKR/USD and CPI.", "note": "12-month log changes; Newey–West p-values, 12 lags"}))
        rc = p("fact_rolling_correlation")
        out["rolling_correlation"] = write_json("rolling_correlation", to_payload(
            rc[[c for c in rc.columns if c != "date_key"]], {"source": SRC_SBP + " SBP PKR/USD."}))
        ee = p("analysis_eid_effects").query("is_main_spec").drop(columns=["is_main_spec", "spec"])
        out["eid_effects"] = write_json("eid_effects", to_payload(ee, {
            "source": SRC_SBP + " Regression by this project; Eid dates Umm al-Qura.", "unit": "% effect, 95% interval"}))
        out["model_accuracy"] = write_json("model_accuracy", to_payload(p("analysis_forecast_accuracy"), {
            "source": "Tests by this project: 24-month hold-out and rolling 12-month forecasts; interval widths calibrated on past errors.", "unit": "%"}))
        ld = p("pca_loadings").query("component == 'PC1' and abs_rank <= 10").merge(
            p("pca_features")[["indicator_code", "short_name"]], on="indicator_code").sort_values("abs_rank")
        out["pca_loadings"] = write_json("pca_loadings", to_payload(
            ld[["indicator_code", "short_name", "loading", "abs_rank"]],
            {"source": "World Bank WDI, Pakistan all-indicators file; PCA by this project (Q7).", "unit": "loading on PC1"}))
    from .paths import RESULTS_JSON
    if RESULTS_JSON.exists():
        res = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
        slim = {sec: {k: v["value"] for k, v in d_.items() if k != "figures"} for sec, d_ in res.items() if sec != "_meta"}
        out["results"] = write_json("results", {"meta": {"source": "results.json (single source of every key number)"},
                                                "results": slim})
    return out


if __name__ == "__main__":
    for k, v in export().items():
        print(f"{k:<20} {v/1024:8.1f} KB")
