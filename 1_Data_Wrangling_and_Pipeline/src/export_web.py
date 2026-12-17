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


def eid_comparisons() -> pd.DataFrame:
    """One pair of monthly SBP totals per festival and complete event FY, as in Power BI."""
    profile = p("fact_eid_profile").query("month_offset == 0")
    dates = p("dim_date")
    amounts = p("fact_pk_monthly").set_index("month").remit_total_usd_mn
    rows = []
    for name, flag in (("Eid-ul-Fitr", "eid_fitr_in_month"), ("Eid-ul-Adha", "eid_adha_in_month")):
        years = profile[profile.festival == name].set_index("fy_end_year").event_count
        for year, count in years.items():
            events = dates.loc[dates[flag] & (dates.fy_end_year == year), "date"].sort_values()
            if len(events) != count:
                raise ValueError(f"Inconsistent event calendar for {name} in {year}")
            row = dict(fy_end_year=year, festival=name, eid_month=events.dt.strftime("%b %Y").str.cat(sep=" / "))
            for offset, key in ((2, "earlier"), (1, "later")):
                months = events - pd.DateOffset(months=offset)
                values = amounts.loc[months]
                if values.isna().any():
                    raise ValueError(f"Missing amounts for {name} in {year}")
                row[key + "_months"] = months.dt.strftime("%b %Y").str.cat(sep=" / ")
                row[key + "_usd_mn"] = values.mean()
            row["rose"] = row["later_usd_mn"] > row["earlier_usd_mn"]
            rows.append(row)
    return pd.DataFrame(rows).sort_values("fy_end_year", kind="stable")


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
    conc = p("fact_remit_concentration_fy")[["fy_end_year", "top3_share_pct", "top_corridor",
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

    # 7. peer annual panel (Q5): wide by indicator, incl. SAS
    keep = ["BX.TRF.PWKR.DT.GD.ZS", "FP.CPI.TOTL.ZG", "NY.GDP.PCAP.PP.CD", "DERIVED.DEBT_GDP_PCT",
            "NY.GDP.MKTP.KD.ZG", "PA.NUS.FCRF", "BX.TRF.PWKR.CD.DT", "DT.DOD.DECT.CD", "OWID.GDPPC_PPP_2021"]
    pa = macro[macro.indicator_code.isin(keep) & (macro.year >= 2000)].pivot_table(
        index=["iso3", "year"], columns="indicator_code", values="value").reset_index()
    out["peers_annual"] = write_json("peers_annual", to_payload(pa, {"source": SRC_WB, "table": "fact_macro_annual"}))

    # Growth in the two economies shown on the outlook chart.
    w = weo[(weo.year >= 2001) & (weo.indicator_id == "NGDP_RPCH") & weo.entity_id.isin(["PAK","PEER_COMPOSITE"])]
    out["weo"] = write_json("weo", to_payload(w[["entity_id", "indicator_id", "year", "value", "is_projection"]],
        {"source": SRC_WEO, "neighbours": "India, Bangladesh, Sri Lanka and Nepal"}))

    # Phase 4 outputs (only when the notebooks have run)
    if (PROCESSED / "fact_forecast.parquet").exists():
        ff = p("fact_forecast")
        from .results import get
        test = ff[(ff.run == "backtest") & (ff.model == get("forecast", "preferred_model"))]
        out["backtest"] = write_json("backtest", to_payload(test[["month", "actual_usd_mn", "yhat_usd_mn"]], {
            "source": SRC_SBP + " Project predictions on the held-out months.", "unit": "US$ mn"}))
        ff = ff[(ff.run == "forecast") & (ff.model == get("forecast", "preferred_model"))][["month","yhat_usd_mn","lo80_usd_mn","hi80_usd_mn"]]
        out["forecast"] = write_json("forecast", to_payload(ff, {
            "source": SRC_SBP + " Forecasts: this project (preferred model with Eid dates), not official.",
            "unit": "US$ mn"}))
    if (PROCESSED / "fact_pca_scores.parquet").exists():
        sc = p("fact_pca_scores")[["year", "ehi_0_100"]]
        out["ehi"] = write_json("ehi", to_payload(sc, {
            "source": "World Bank WDI, Pakistan all-indicators file; PCA by this project (Q7).", "unit": "0–100"}))
    out["eid"] = write_json("eid", to_payload(eid_comparisons(), {
        "source": SRC_SBP + " Umm al-Qura calendar.",
        "note": "Compare full months two and one before Eid. Average repeated events within each fiscal year."}))
    return out


if __name__ == "__main__":
    for k, v in export().items():
        print(f"{k:<20} {v/1024:8.1f} KB")
