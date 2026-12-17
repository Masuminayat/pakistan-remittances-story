"""Phase 3: integrate the cleaned tables into a star schema for Power BI and the web (data/processed, CSV + Parquet).

Dimensions: dim_date (monthly), dim_fy, dim_year, dim_country, dim_corridor, dim_indicator
Facts:      fact_remit_monthly, fact_remit_fy, fact_remit_concentration_monthly, fact_remit_concentration_fy,
            fact_pk_monthly, fact_macro_annual, fact_weo
Later phases add fact_forecast, fact_pca_scores, pca_loadings.
Reconciliation: 1_Data_Wrangling_and_Pipeline/logs/reconciliation_sbp_wb.csv (SBP workers' remittances vs WB personal remittances for Pakistan).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import features as F
from . import style
from .common import COUNTRY_NAMES, PEERS, SOUTH_ASIA_PEERS, log_missing, write_table
from .paths import AUDIT, CLEANED, PROCESSED, RAW

DATE_START, DATE_END = pd.Timestamp("1972-07-01"), pd.Timestamp("2028-06-01")   # covers 18-month forecast horizon
LAST_ACTUAL_REMIT = pd.Timestamp("2026-10-01")

CORRIDOR_ISO3 = {"USA": "USA", "UK": "GBR", "Saudi Arabia": "SAU", "UAE": "ARE", "Dubai": "ARE", "Abu Dhabi": "ARE",
                 "Sharjah": "ARE", "UAE other emirates": "ARE", "Bahrain": "BHR", "Kuwait": "KWT", "Qatar": "QAT",
                 "Oman": "OMN", "Germany": "DEU", "France": "FRA", "Netherlands": "NLD", "Spain": "ESP", "Italy": "ITA",
                 "Greece": "GRC", "Sweden": "SWE", "Denmark": "DNK", "Ireland": "IRL", "Belgium": "BEL", "Norway": "NOR",
                 "Switzerland": "CHE", "Australia": "AUS", "Canada": "CAN", "Japan": "JPN", "Malaysia": "MYS",
                 "South Africa": "ZAF", "South Korea": "KOR"}
CORRIDOR_REGION = {"USA": "North America", "Canada": "North America", "UK": "Europe", "EU": "Europe",
                   "Norway": "Europe", "Switzerland": "Europe", "Saudi Arabia": "GCC", "UAE": "GCC", "Other GCC": "GCC",
                   "Australia": "Asia-Pacific", "Japan": "Asia-Pacific", "Malaysia": "Asia-Pacific",
                   "South Korea": "Asia-Pacific", "South Africa": "Africa", "Other countries": "Other"}


def r(name):
    return pd.read_parquet(CLEANED / f"{name}.parquet")


def geo_points() -> pd.DataFrame:
    """Country label points (lon/lat) from Natural Earth 1:50m, keyed by ADM0_A3."""
    feats = json.loads((RAW / "ne_50m_admin_0_countries.geojson").read_text(encoding="utf-8"))["features"]
    p = pd.DataFrame([f["properties"] for f in feats])
    return p[["ADM0_A3", "NAME", "LABEL_X", "LABEL_Y"]].rename(
        columns={"ADM0_A3": "iso3", "NAME": "ne_name", "LABEL_X": "lon", "LABEL_Y": "lat"}).drop_duplicates("iso3")


# ------------------------------------------------------------------------------------------------- dimensions
def build_dim_date() -> pd.DataFrame:
    months = pd.date_range(DATE_START, DATE_END, freq="MS")
    d = pd.DataFrame({"date": months})
    d["date_key"] = d.date.dt.year * 100 + d.date.dt.month
    d["year"] = d.date.dt.year
    d["quarter_num"] = d.date.dt.quarter
    d["quarter"] = "Q" + d.quarter_num.astype(str)
    d["month_num"] = d.date.dt.month
    d["month_name"] = d.date.dt.strftime("%B")
    d["month_short"] = d.date.dt.strftime("%b")
    d["year_month"] = d.date.dt.strftime("%b %Y")
    d["fy_end_year"] = F.np.where(d.month_num >= 7, d.year + 1, d.year)
    d["fy_label"] = "FY" + (d.fy_end_year - 1).astype(str) + "-" + (d.fy_end_year % 100).astype(str).str.zfill(2)
    d["fiscal_month_num"] = (d.month_num - 7) % 12 + 1
    d["month_index"] = d.year * 12 + d.month_num            # consecutive month counter (DAX month arithmetic)
    d["fiscal_quarter"] = "FQ" + ((d.fiscal_month_num - 1) // 3 + 1).astype(str)
    h = F.hijri_month_features(pd.DatetimeIndex(months)).reset_index(drop=True)
    d = pd.concat([d, h], axis=1)
    d["break_new_corridors_jul2018"] = d.date >= "2018-07-01"
    d["break_remitter_basis_jul2019"] = d.date >= "2019-07-01"
    d["rda_included_sep2020"] = d.date >= "2020-09-01"
    d["fx_period"] = F.np.where(d.date.between("2022-07-01", "2023-09-01"), "Currency crisis", "Other months")
    d["is_actual_remit"] = d.date <= LAST_ACTUAL_REMIT
    d["is_forecast_horizon"] = d.date > LAST_ACTUAL_REMIT
    return d


def build_dim_fy(dim_date) -> pd.DataFrame:
    g = dim_date.groupby(["fy_end_year", "fy_label"]).agg(fy_start=("date", "min"), fy_end=("date", "max")).reset_index()
    remit_months = r("remit_corridor_monthly").query("corridor == 'Total'").groupby("fy_end_year").size()
    g["remit_months"] = g.fy_end_year.map(remit_months).fillna(0).astype(int)
    g["is_complete_remit_fy"] = g.remit_months == 12
    return g


def build_dim_year() -> pd.DataFrame:
    y = pd.DataFrame({"year": range(1960, 2032)})
    y["decade"] = (y.year // 10 * 10).astype(str) + "s"
    y["weo_projection_window"] = y.year.between(2026, 2031)
    return y


def build_dim_country(geo) -> pd.DataFrame:
    comp = pd.read_excel(RAW / "WEOOct2026all.xlsx", sheet_name="Country Group Composition")
    imf_grp = comp[comp.groupcode.isin(["G505", "G400"])].set_index("countrycode").groupname
    meta = pd.read_csv(RAW / "wb_pakistan_all_indicators/Metadata_Country_API_PAK_DS2_en_csv_v2_259999.csv")
    rows = []
    for i, iso in enumerate(PEERS):
        rows.append({"iso3": iso, "country": COUNTRY_NAMES[iso], "role": "Pakistan" if iso == "PAK" else "Peer",
                     "imf_region": imf_grp.get(iso), "sort_order": i + 1})
    rows.append({"iso3": "SAS", "country": COUNTRY_NAMES["SAS"], "role": "Aggregate", "imf_region": None, "sort_order": 7})
    for j, (gid, name) in enumerate([("PEER_COMPOSITE", style.COUNTRY_NAMES["PEER_COMPOSITE"]),
                                     ("G505", "Emerging and Developing Asia (IMF)"),
                                     ("G400", "Middle East and Central Asia (IMF)"),
                                     ("G200", "Emerging Market and Developing Economies (IMF)"), ("G001", "World (IMF)")]):
        rows.append({"iso3": gid, "country": name, "role": "Aggregate", "imf_region": None, "sort_order": 8 + j})
    hosts = sorted({v for v in CORRIDOR_ISO3.values()})
    for k, iso in enumerate(hosts):
        rows.append({"iso3": iso, "country": geo.set_index("iso3").ne_name.get(iso), "role": "Host corridor",
                     "imf_region": None, "sort_order": 20 + k})
    d = pd.DataFrame(rows)
    # WB region: PAK from the WB country metadata file; IND/BGD/LKA/NPL shown to form the SAS aggregate (audit).
    d["wb_region"] = None
    d.loc[d.iso3 == "PAK", "wb_region"] = meta.Region.iloc[0]
    d.loc[d.iso3.isin(SOUTH_ASIA_PEERS), "wb_region"] = "South Asia"
    d["wb_region_note"] = np.where(d.iso3 == "PAK", "WB metadata (reclassified; not in SAS aggregate)",
                                   np.where(d.iso3.isin(SOUTH_ASIA_PEERS), "member of WB SAS aggregate (verified)", None))
    d = d.merge(geo[["iso3", "lon", "lat"]], on="iso3", how="left")
    d["color_hex"] = d.iso3.map(style.COUNTRY_COLORS)
    d["is_pakistan"] = d.iso3 == "PAK"
    return d


MAP_POSITION = {"EU": "DEU", "Other GCC": "KWT"}                     # group bubble on the dashboard map → country


def build_dim_corridor(remit, geo) -> pd.DataFrame:
    g = remit.groupby("corridor").agg(parent_corridor=("parent_corridor", "first"), level=("level", "first"),
                                      is_top_level=("is_top_level", "max"), first_month=("month", "min"),
                                      last_month=("month", "max"), raw_names=("corridor_raw", lambda s: " / ".join(sorted(set(s)))))
    g = g.reset_index()
    g["corridor_group"] = g.parent_corridor.fillna(g.corridor)
    g["iso3"] = g.corridor.map(CORRIDOR_ISO3)
    g["region"] = g.corridor_group.map(CORRIDOR_REGION)
    g = g.merge(geo[["iso3", "lon", "lat"]], on="iso3", how="left")
    # Flow-map set = non-overlapping granular corridors that have a location: top-level corridors with an iso3
    # (incl. UAE, a single country) + the members of EU / Other GCC (which have no single location). UAE emirates
    # (sub-regions) and "Other countries" are not drawn; members sum exactly to their parent (tested in Phase 2).
    g["map_include"] = g.iso3.notna() & ~g.level.eq("sub-region") & (
        g.is_top_level | g.parent_corridor.isin(["EU", "Other GCC"]))
    size = remit[remit.is_top_level].groupby("corridor").value_usd_mn.sum()
    g["sort_order"] = g.corridor.map(size.rank(ascending=False)).fillna(99).astype(int)
    g["color_hex"] = g.corridor.map(style.CORRIDOR_COLORS).fillna(style.OTHER_GREY)
    g["chart_group"] = g.corridor.where(g.corridor.isin(style.CORRIDOR_COLORS), "All others")
    g["chart_order"] = g.chart_group.map({c: i for i, c in enumerate(style.CORRIDOR_COLORS, 1)}).fillna(99).astype(int)
    # Dashboard map: one bubble per corridor group. EU members share one bubble at Germany and the other Gulf states one at
    # Kuwait (north of the Saudi and UAE bubbles), so that the bubbles do not cover each other; members are in the tooltip.
    at = geo.set_index("iso3")[["lon", "lat"]]
    g["map_group"] = g.parent_corridor.where(g.parent_corridor.isin(MAP_POSITION), g.corridor).where(g.map_include)
    g["map_legend"] = g.map_group.where(g.map_group.isin(style.CORRIDOR_COLORS), "All others").where(g.map_include)
    for c in ("lon", "lat"):
        g[f"map_{c}"] = g.map_group.map({k: at.loc[v, c] for k, v in MAP_POSITION.items()}).fillna(g[c]).where(g.map_include)
    return g


def build_dim_indicator(macro, weo) -> pd.DataFrame:
    meta = r("wb_indicator_meta")
    wb = pd.DataFrame({"indicator_code": meta.indicator_code, "indicator_name": meta.indicator_name, "unit": None,
                       "dataset": "World Bank WDI", "definition": meta.source_note,
                       "source_organization": meta.source_organization})
    m = macro.drop_duplicates("indicator_code").set_index("indicator_code")
    wb["unit"] = wb.indicator_code.map(m.unit)
    extra = m[~m.index.isin(wb.indicator_code)].reset_index()
    ex = pd.DataFrame({"indicator_code": extra.indicator_code, "indicator_name": extra.indicator_name,
                       "unit": extra.unit, "dataset": extra.source, "definition": extra.indicator_name,
                       "source_organization": extra.source})
    wraw = pd.read_excel(RAW / "WEOOct2026all.xlsx", sheet_name="Countries",
                         usecols=["INDICATOR.ID", "INDICATOR", "INDICATOR.Description", "UNIT", "SCALE"])
    wraw = wraw[wraw["INDICATOR.ID"].isin(weo.indicator_id.unique())].drop_duplicates("INDICATOR.ID")
    we = pd.DataFrame({"indicator_code": "WEO." + wraw["INDICATOR.ID"], "indicator_name": wraw["INDICATOR"],
                       "unit": (wraw["UNIT"].fillna("") + " " + wraw["SCALE"].fillna("")).str.strip(),
                       "dataset": "IMF WEO Oct 2026", "definition": wraw["INDICATOR.Description"],
                       "source_organization": "International Monetary Fund"})
    return pd.concat([wb, ex, we], ignore_index=True)


# ------------------------------------------------------------------------------------------------- facts
def build_fact_remit(remit) -> dict[str, pd.DataFrame]:
    f = remit.copy()
    f["date_key"] = f.month.dt.year * 100 + f.month.dt.month
    f = f.sort_values(["corridor", "month"])
    parts = []
    for c, g in f.groupby("corridor"):
        s = g.set_index("month").value_usd_mn.asfreq("MS")
        fy = pd.Series(np.where(s.index.month >= 7, s.index.year + 1, s.index.year), index=s.index)
        d = pd.DataFrame({"yoy_pct": F.pct_change(s, 12), "mom_pct": F.pct_change(s, 1),
                          "roll12_usd_mn": F.rolling_sum_complete(s, 12), "fytd_usd_mn": F.fytd(s, fy)})
        parts.append(d.assign(corridor=c).reset_index())
    f = f.merge(pd.concat(parts), on=["month", "corridor"], how="left")
    cash = f[f.level == "cash"].set_index("month").value_usd_mn
    f["share_of_cash_pct"] = np.where(f.level.isin(["cash", "total", "encashment"]), np.nan,
                                      f.value_usd_mn / f.month.map(cash) * 100)
    fact_m = f[["date_key", "month", "fy_end_year", "corridor", "level", "is_top_level", "value_usd_mn", "value_flag",
                "is_revised", "yoy_pct", "mom_pct", "roll12_usd_mn", "fytd_usd_mn", "share_of_cash_pct"]]

    fy = f.groupby(["fy_end_year", "corridor", "level"]).agg(value_usd_mn=("value_usd_mn", "sum"),
                                                              n_months=("value_usd_mn", "size"),
                                                              is_top_level=("is_top_level", "max")).reset_index()
    fy["is_complete_fy"] = fy.n_months == 12
    fy_cash = fy[fy.level == "cash"].set_index("fy_end_year").value_usd_mn
    fy["share_of_cash_pct"] = np.where(fy.level.isin(["cash", "total", "encashment"]), np.nan,
                                       fy.value_usd_mn / fy.fy_end_year.map(fy_cash) * 100)
    fy = fy.sort_values(["corridor", "fy_end_year"])
    prev = fy.groupby("corridor").value_usd_mn.shift(1)
    prev_complete = fy.groupby("corridor").is_complete_fy.shift(1).astype("boolean").fillna(False).astype(bool)
    fy["yoy_pct"] = np.where(fy.is_complete_fy & prev_complete & (prev > 0), (fy.value_usd_mn / prev - 1) * 100, np.nan)
    top = fy[fy.is_top_level].copy()
    top["rank_in_fy"] = top.groupby("fy_end_year").value_usd_mn.rank(ascending=False, method="first").astype(int)
    fy = fy.merge(top[["fy_end_year", "corridor", "rank_in_fy"]], on=["fy_end_year", "corridor"], how="left")

    def conc(df, key):
        rows = []
        for k, g in df[df.is_top_level].groupby(key):
            sh = g.value_usd_mn / g.value_usd_mn.sum() * 100
            rows.append({key: k, "n_corridors": len(g), "top3_share_pct": float(sh.nlargest(3).sum()),
                         "top_corridor": g.loc[g.value_usd_mn.idxmax(), "corridor"],
                         "top_corridor_share_pct": float(sh.max())})
        return pd.DataFrame(rows)
    cm = conc(f, "month")
    cm.insert(0, "date_key", cm.month.dt.year * 100 + cm.month.dt.month)
    cfy = conc(fy, "fy_end_year").merge(fy[fy.level == "cash"][["fy_end_year", "is_complete_fy"]], on="fy_end_year")
    log_missing("fact_remit_monthly", "yoy_pct / mom_pct / roll12_usd_mn", "first 12 months of each corridor; zero bases",
                int(fact_m.yoy_pct.isna().sum()), "left NaN", "no comparable base period (or base = 0)")
    return {"fact_remit_monthly": fact_m, "fact_remit_fy": fy, "fact_remit_concentration_monthly": cm,
            "fact_remit_concentration_fy": cfy}


def build_fact_pk_monthly(remit, fx, cpi) -> pd.DataFrame:
    tot = remit[remit.corridor == "Total"].set_index("month").value_usd_mn
    fxs = fx.set_index("month")
    c = cpi.set_index("month")
    idx = pd.date_range(min(tot.index.min(), DATE_START), fxs.index.max(), freq="MS")
    d = pd.DataFrame(index=idx)
    d["pkr_per_usd"] = fxs.pkr_per_usd
    d["pkr_per_usd_eop"] = fxs.pkr_per_usd_eop
    full_fx = fxs.pkr_per_usd.asfreq("MS")
    d["pkr_depr_mom_pct"] = F.pct_change(full_fx, 1).reindex(idx)
    d["pkr_depr_yoy_pct"] = F.pct_change(full_fx, 12).reindex(idx)
    d["fx_dlog12"] = F.dlog(full_fx, 12).reindex(idx)
    for col in ["cpi_yoy_pct", "cpi_mom_pct", "cpi_index_fy2016", "cpi_base"]:
        d[col] = c[col]
    d["cpi_dlog12"] = F.dlog(c.cpi_index_fy2016.asfreq("MS"), 12).reindex(idx)
    d["remit_total_usd_mn"] = tot
    t = tot.asfreq("MS")
    fyy = pd.Series(np.where(t.index.month >= 7, t.index.year + 1, t.index.year), index=t.index)
    d["remit_yoy_pct"] = F.pct_change(t, 12)
    d["remit_mom_pct"] = F.pct_change(t, 1)
    d["remit_roll12_usd_mn"] = F.rolling_sum_complete(t, 12)
    d["remit_fytd_usd_mn"] = F.fytd(t, fyy)
    d["remit_dlog12"] = F.dlog(t, 12)
    d["remit_total_pkr_bn"] = d.remit_total_usd_mn * d.pkr_per_usd / 1000
    d["remit_real_pkr_bn_fy2016"] = d.remit_total_pkr_bn / (d.cpi_index_fy2016 / 100)
    d["remit_real_yoy_pct"] = F.pct_change(d.remit_real_pkr_bn_fy2016, 12)
    d = d.loc[DATE_START:]
    d.index.name = "month"
    d = d.reset_index()
    d.insert(0, "date_key", d.month.dt.year * 100 + d.month.dt.month)
    log_missing("fact_pk_monthly", "remit_real_pkr_bn_fy2016", "before Aug 2008 and Nov 2026",
                int(d.remit_real_pkr_bn_fy2016.isna().sum()), "left NaN",
                "CPI index starts Aug 2008 (chained MoM); remittances end Oct 2026")
    return d


def build_fact_weo(weo) -> pd.DataFrame:
    comp = F.weo_composite(weo, SOUTH_ASIA_PEERS)
    comp["entity_type"] = "composite"
    comp["is_projection_inherited"] = False
    w = weo[["entity_id", "entity_type", "indicator_id", "year", "value", "is_projection", "is_projection_inherited"]]
    out = pd.concat([w, comp], ignore_index=True)
    out["indicator_code"] = "WEO." + out.indicator_id
    return out.sort_values(["indicator_id", "entity_id", "year"]).reset_index(drop=True)


def reconcile_sbp_wb(remit, macro) -> pd.DataFrame:
    """SBP workers' remittances (calendar-year and fiscal-year sums) vs WB personal remittances (BX.TRF.PWKR.CD.DT)."""
    t = remit[remit.corridor == "Total"]
    cy = t.groupby(t.month.dt.year).value_usd_mn.agg(["sum", "size"])
    fy = t.groupby("fy_end_year").value_usd_mn.agg(["sum", "size"])
    wb = macro[(macro.iso3 == "PAK") & (macro.indicator_code == "BX.TRF.PWKR.CD.DT")].set_index("year").value / 1e6
    rec = pd.DataFrame({"wb_personal_remit_usd_mn": wb,
                        "sbp_workers_remit_cy_usd_mn": cy["sum"].where(cy["size"] == 12),
                        "sbp_workers_remit_fy_usd_mn": fy["sum"].where(fy["size"] == 12)}).loc[2000:2025]
    rec["gap_vs_cy_usd_mn"] = rec.wb_personal_remit_usd_mn - rec.sbp_workers_remit_cy_usd_mn
    rec["gap_vs_cy_pct"] = rec.gap_vs_cy_usd_mn / rec.sbp_workers_remit_cy_usd_mn * 100
    rec["gap_vs_fy_pct"] = (rec.wb_personal_remit_usd_mn / rec.sbp_workers_remit_fy_usd_mn - 1) * 100
    rec["explanation"] = ("WB BoP data are calendar-year: the CY sum of SBP months matches within ~1%; the small positive "
                          "residual = compensation of employees + other personal transfers (personal ⊃ workers' "
                          "remittances). Gaps vs the Jul–Jun FY sum are timing differences, not data errors.")
    rec.index.name = "year"
    return rec.reset_index()


def build() -> dict[str, pd.DataFrame]:
    remit, fx, cpi, macro, weo = (r(n) for n in ["remit_corridor_monthly", "pk_fx_monthly", "pk_cpi_monthly",
                                                  "macro_annual", "weo_annual"])
    geo = geo_points()
    out = {}
    out["dim_date"] = build_dim_date()
    out["dim_fy"] = build_dim_fy(out["dim_date"])
    out["dim_year"] = build_dim_year()
    out["dim_country"] = build_dim_country(geo)
    out["dim_corridor"] = build_dim_corridor(remit, geo)
    out["dim_indicator"] = build_dim_indicator(macro, weo)
    out.update(build_fact_remit(remit))
    out["fact_pk_monthly"] = build_fact_pk_monthly(remit, fx, cpi)
    from .seasonality import around_eid
    out["fact_eid_profile"] = around_eid(out["fact_pk_monthly"], out["dim_date"])
    out["fact_macro_annual"] = macro[["iso3", "indicator_code", "year", "value", "source", "is_derived"]].copy()
    out["fact_weo"] = build_fact_weo(weo)
    for name, df in out.items():
        write_table(df, name, PROCESSED)
    rec = reconcile_sbp_wb(remit, macro)
    rec.to_csv(AUDIT / "reconciliation_sbp_wb.csv", index=False, lineterminator="\n")
    out["_reconciliation"] = rec
    return out


if __name__ == "__main__":
    o = build()
    for k, v in o.items():
        print(f"{k:<36} {v.shape}")
