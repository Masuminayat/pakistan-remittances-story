"""Phase 3 tests: star schema integrity, reconciliation with the cleaned tables, SBP-vs-WB reconciliation, composite method,
derived attributes, data dictionary and web JSON."""
import json

import numpy as np
import pandas as pd
import pytest

from src import features as F
from src.data_dictionary import TABLES, describe
from src.paths import AUDIT, CLEANED, DOCS, PROCESSED, RAW, WEB_DATA
from tests.conftest import need

P = lambda n: pd.read_parquet(PROCESSED / f"{n}.parquet")  # noqa: E731
I = lambda n: pd.read_parquet(CLEANED / f"{n}.parquet")  # noqa: E731

DIM_KEYS = {"dim_date": ["date_key"], "dim_fy": ["fy_end_year"], "dim_year": ["year"], "dim_country": ["iso3"],
            "dim_corridor": ["corridor"], "dim_indicator": ["indicator_code"]}
FACT_GRAIN = {"fact_remit_monthly": ["month", "corridor"], "fact_remit_fy": ["fy_end_year", "corridor"],
              "fact_remit_concentration_monthly": ["month"], "fact_remit_concentration_fy": ["fy_end_year"],
              "fact_pk_monthly": ["month"], "fact_macro_annual": ["iso3", "indicator_code", "year"],
              "fact_weo": ["entity_id", "indicator_id", "year"]}
FKS = [("fact_remit_monthly", "date_key", "dim_date", "date_key"),
       ("fact_remit_monthly", "corridor", "dim_corridor", "corridor"),
       ("fact_remit_monthly", "fy_end_year", "dim_fy", "fy_end_year"),
       ("fact_remit_fy", "fy_end_year", "dim_fy", "fy_end_year"),
       ("fact_remit_fy", "corridor", "dim_corridor", "corridor"),
       ("fact_remit_concentration_monthly", "date_key", "dim_date", "date_key"),
       ("fact_remit_concentration_fy", "fy_end_year", "dim_fy", "fy_end_year"),
       ("fact_pk_monthly", "date_key", "dim_date", "date_key"),
       ("fact_macro_annual", "iso3", "dim_country", "iso3"),
       ("fact_macro_annual", "indicator_code", "dim_indicator", "indicator_code"),
       ("fact_macro_annual", "year", "dim_year", "year"),
       ("fact_weo", "entity_id", "dim_country", "iso3"),
       ("fact_weo", "indicator_code", "dim_indicator", "indicator_code"),
       ("fact_weo", "year", "dim_year", "year")]


# ------------------------------------------------------------------------------------------- files and keys
@pytest.mark.parametrize("name", list(TABLES))
def test_table_written_csv_and_parquet(name):
    pq = pd.read_parquet(PROCESSED / f"{name}.parquet")
    csv = pd.read_csv(PROCESSED / f"{name}.csv", low_memory=False)
    assert len(pq) == len(csv) > 0 and list(pq.columns) == list(csv.columns)


@pytest.mark.parametrize("dim,keys", DIM_KEYS.items())
def test_dimension_keys_unique_not_null(dim, keys):
    d = P(dim)
    assert d[keys].notna().all().all() and not d.duplicated(keys).any()


@pytest.mark.parametrize("fact,grain", FACT_GRAIN.items())
def test_fact_grain_unique(fact, grain):
    assert not P(fact).duplicated(grain).any()


@pytest.mark.parametrize("fact,fk,dim,pk", FKS)
def test_foreign_keys_exist(fact, fk, dim, pk):
    """Every fact key exists in its dimension; dimension side is unique (→ one-to-many, never many-to-many)."""
    f, d = P(fact), P(dim)
    missing = set(f[fk].dropna().unique()) - set(d[pk])
    assert not missing, f"{fact}.{fk} not in {dim}: {sorted(missing)[:10]}"
    assert d[pk].is_unique


def test_dim_date_contiguous_and_fiscal():
    d = P("dim_date")
    assert (d.date == pd.date_range("1972-07-01", "2028-06-01", freq="MS")).all()
    assert (d.date_key == d.date.dt.year * 100 + d.date.dt.month).all()
    jul = d[d.month_num == 7]
    assert (jul.fiscal_month_num == 1).all() and (jul.fy_end_year == jul.year + 1).all()
    assert d.loc[d.date == "2026-03-01", "fy_label"].item() == "FY2025-26"
    assert d.is_actual_remit.sum() == len(I("remit_corridor_monthly").month.unique())


def test_hijri_features_consistent():
    d = P("dim_date")
    ev = F.islamic_events(1972, 2028)
    # every Ramadan has 29 or 30 days, all falling in at most two Gregorian months
    full = ev[(ev.ramadan_start >= "1972-07-01") & (ev.ramadan_end <= "2028-06-30")]
    total = sum(d.loc[d.date.between(r.ramadan_start.replace(day=1), r.ramadan_end), "ramadan_days"].sum()
                for r in full.itertuples())
    assert total == sum((full.ramadan_end - full.ramadan_start).dt.days + 1)
    assert set(((full.ramadan_end - full.ramadan_start).dt.days + 1).unique()) <= {29, 30}
    assert d.ramadan_share.between(0, 1).all()
    # exactly one Eid-ul-Fitr per Hijri year → Eid months ≈ 11 days earlier each year
    fitr = d[d.eid_fitr_in_month]
    assert len(fitr) == len(ev[(ev.eid_fitr >= "1972-07-01") & (ev.eid_fitr <= "2028-06-30")])
    # month-before flag is exactly one month before each Eid month
    mb = d[d.month_before_eid_fitr].date + pd.offsets.MonthBegin(1)
    assert set(mb) <= set(fitr.date)
    # reference check (Umm al-Qura): Eid-ul-Fitr 1446 AH = 30 Mar 2025 (Pakistan observed 31 Mar: ±1 day, noted)
    assert d.loc[d.date == "2025-03-01", "eid_fitr_date"].astype(str).item().startswith("2025-03-30")


# ------------------------------------------------------------------------------------------- reconcile with the cleaned tables
def test_fact_remit_monthly_reconciles_with_cleaned():
    f, i = P("fact_remit_monthly"), I("remit_corridor_monthly")
    assert len(f) == len(i)
    assert abs(f.value_usd_mn.sum() - i.value_usd_mn.sum()) < 1e-6


def test_fact_remit_fy_is_sum_of_months():
    fy, m = P("fact_remit_fy"), P("fact_remit_monthly")
    s = m.groupby(["fy_end_year", "corridor"]).value_usd_mn.sum()
    x = fy.set_index(["fy_end_year", "corridor"]).value_usd_mn
    assert len(x) == len(s) and np.allclose(x.sort_index(), s.sort_index())


def test_fy_totals_match_sbp_reported_fy_columns():
    fy = P("fact_remit_fy")
    rep = I("remit_fy_reported")
    tot = rep[rep.corridor == "Total"].set_index("fy_end_year").value_usd_mn
    mine = fy[(fy.corridor == "Total") & fy.is_complete_fy].set_index("fy_end_year").value_usd_mn
    common = tot.index.intersection(mine.index)
    assert len(common) >= 50 and (mine[common] - tot[common]).abs().max() < 0.05


def test_fact_macro_and_weo_reconcile_with_cleaned():
    assert len(P("fact_macro_annual")) == len(I("macro_annual"))
    w = P("fact_weo")
    assert len(w[w.entity_type != "composite"]) == len(I("weo_annual"))
    assert (w.entity_type == "composite").sum() > 0


def test_fact_pk_monthly_matches_sources():
    pk = P("fact_pk_monthly").set_index("month")
    tot = I("remit_corridor_monthly").query("corridor == 'Total'").set_index("month").value_usd_mn
    assert np.allclose(pk.remit_total_usd_mn.reindex(tot.index), tot)
    fx = I("pk_fx_monthly").set_index("month").pkr_per_usd
    common = fx.index.intersection(pk.index)
    assert np.allclose(pk.pkr_per_usd[common], fx[common], equal_nan=True)
    cpi = I("pk_cpi_monthly").set_index("month").cpi_yoy_pct
    assert np.allclose(pk.cpi_yoy_pct.reindex(cpi.index), cpi, equal_nan=True)


def test_row_count_log_written():
    rc = pd.read_csv(AUDIT / "row_counts_processed.csv")
    for name in TABLES:
        assert rc.loc[rc.table == name, "rows"].item() == len(P(name))


# ------------------------------------------------------------------------------------------- derived attributes
def test_top_level_shares_sum_to_100():
    m = P("fact_remit_monthly")
    s = m[m.is_top_level].groupby("month").share_of_cash_pct.sum()
    assert ((s - 100).abs() < 0.01).all()
    fy = P("fact_remit_fy")
    s2 = fy[fy.is_top_level].groupby("fy_end_year").share_of_cash_pct.sum()
    assert ((s2 - 100).abs() < 0.01).all()


def test_concentration_metrics():
    c = P("fact_remit_concentration_fy")
    assert c.hhi.between(0, 10000).all() and c.top3_share_pct.between(0, 100).all()
    assert (c.top3_share_pct >= c.top_corridor_share_pct).all()
    fy = P("fact_remit_fy")
    y = int(c.fy_end_year.max())
    sh = fy[fy.is_top_level & (fy.fy_end_year == y)].share_of_cash_pct
    assert abs(c.set_index("fy_end_year").hhi[y] - (sh ** 2).sum()) < 0.01
    assert abs(c.set_index("fy_end_year").top3_share_pct[y] - sh.nlargest(3).sum()) < 1e-6


def test_growth_rolling_fytd_formulas():
    pk = P("fact_pk_monthly").set_index("month")
    t = pk.remit_total_usd_mn
    assert np.allclose(pk.remit_yoy_pct, (t / t.shift(12) - 1) * 100, equal_nan=True)
    assert np.allclose(pk.remit_roll12_usd_mn, t.rolling(12).sum(), equal_nan=True)
    fy = P("fact_remit_fy")
    tot = fy[(fy.corridor == "Total") & fy.is_complete_fy].set_index("fy_end_year").value_usd_mn
    june = pk[pk.index.month == 6]
    june_fy = pd.Series(june.remit_fytd_usd_mn.values, index=june.index.year)
    common = tot.index.intersection(june_fy.dropna().index)
    assert np.allclose(june_fy[common], tot[common])
    assert np.allclose(june.remit_roll12_usd_mn.dropna().values,
                       tot.reindex(june.remit_roll12_usd_mn.dropna().index.year).values)


def test_pkr_and_real_remittances():
    pk = P("fact_pk_monthly")
    assert np.allclose(pk.remit_total_pkr_bn, pk.remit_total_usd_mn * pk.pkr_per_usd / 1000, equal_nan=True)
    assert np.allclose(pk.remit_real_pkr_bn_fy2016, pk.remit_total_pkr_bn / pk.cpi_index_fy2016 * 100, equal_nan=True)
    fy16 = pk[(pk.month >= "2015-07-01") & (pk.month <= "2016-06-01")]
    assert abs(fy16.cpi_index_fy2016.mean() - 100) < 1e-6
    d = I("pk_fx_monthly").set_index("month").pkr_per_usd.asfreq("MS")      # full FX history from 1957
    exp = ((d / d.shift(12) - 1) * 100).reindex(pk.month)
    assert np.allclose(pk.pkr_depr_yoy_pct, exp.values, equal_nan=True)


def test_map_set_has_no_double_counting():
    """Located flow-map corridors + 'Other countries' = cash total (members of EU / Other GCC replace the groups)."""
    fy = P("fact_remit_fy")
    dc = P("dim_corridor")
    assert dc.loc[dc.map_include, ["lat", "lon"]].notna().all().all()
    mp = fy[fy.corridor.isin(dc[dc.map_include].corridor) | (fy.corridor == "Other countries")]
    s = mp.groupby("fy_end_year").value_usd_mn.sum()
    cash = fy[fy.level == "cash"].set_index("fy_end_year").value_usd_mn
    recent = [y for y in s.index if y >= 2001]
    assert (s[recent] - cash[recent]).abs().max() < 0.05


def test_dim_country_and_corridor():
    c = P("dim_country").set_index("iso3")
    assert c.loc["PAK", "color_hex"] == "#257de0" and c.loc["PAK", "role"] == "Pakistan"
    assert c.loc[["PAK", "IND", "BGD", "LKA", "NPL", "EGY"], ["lat", "lon"]].notna().all().all()
    assert c.loc["PAK", "wb_region"] != "South Asia"          # WB reclassification is shown, not hidden
    dc = P("dim_corridor")
    assert not dc.color_hex.str.lower().isin(["#257de0"]).any()   # blue reserved for Pakistan
    assert set(dc[dc.is_top_level].corridor) >= {"Saudi Arabia", "UAE", "UK", "USA", "EU", "Other GCC"}


# ------------------------------------------------------------------------------------------- reconciliation SBP vs WB
def test_sbp_vs_wb_reconciliation():
    rec = pd.read_csv(AUDIT / "reconciliation_sbp_wb.csv")
    r = rec.dropna(subset=["gap_vs_cy_pct"])
    assert len(r) >= 25
    assert r.gap_vs_cy_pct.abs().max() <= 1.5            # CY basis: definitions differ only marginally
    assert rec.gap_vs_fy_pct.abs().max() > 5              # FY basis: timing gap is real and explained, not forced
    assert rec.explanation.str.len().min() > 50


# ------------------------------------------------------------------------------------------- composite method
def _weo_members_long(group: str):
    x = pd.read_excel(RAW / "WEOOct2026all.xlsx", sheet_name=["Countries", "Country Groups", "Country Group Composition"])
    comp = x["Country Group Composition"]
    mem = comp[comp.groupcode == group].countrycode.tolist()
    c = x["Countries"]
    years = [k for k in c.columns if isinstance(k, int)]
    inds = F.PPP_WEIGHTED_ARITH + F.PPP_WEIGHTED_LOG + F.USD_SUM_RATIOS + F.SUMS
    c = c[c["COUNTRY.ID"].isin(mem) & c["INDICATOR.ID"].isin(inds)]
    L = c.melt(id_vars=["COUNTRY.ID", "INDICATOR.ID"], value_vars=years, var_name="year").rename(
        columns={"COUNTRY.ID": "entity_id", "INDICATOR.ID": "indicator_id"})
    L["value"] = pd.to_numeric(L.value, errors="coerce")
    L["year"] = L.year.astype(int)
    L["is_projection"] = False
    g = x["Country Groups"]
    g = g[g["COUNTRY.ID"] == group].melt(id_vars=["INDICATOR.ID"], value_vars=years, var_name="year").rename(
        columns={"INDICATOR.ID": "indicator_id", "value": "weo"})
    g["year"] = g.year.astype(int)
    g["weo"] = pd.to_numeric(g.weo, errors="coerce")
    return L, mem, g


def test_composite_method_reproduces_weo_g505():
    """Our aggregation reproduces the IMF's own Emerging & Developing Asia aggregate from its 30 members."""
    L, mem, g = _weo_members_long("G505")
    m = F.weo_composite(L, mem, "G505_rebuilt").merge(g, on=["indicator_id", "year"]).dropna()
    rates = m[m.indicator_id.isin(F.PPP_WEIGHTED_ARITH + F.PPP_WEIGHTED_LOG + F.USD_SUM_RATIOS)]
    assert len(rates) > 80 and (rates.value - rates.weo).abs().max() < 0.05
    lv = m[m.indicator_id.isin(["PPPGDP", "NGDPD", "PPPPC"])]
    assert ((lv.value / lv.weo - 1).abs() < 1e-4).all()


def test_peer_composite_properties():
    w = P("fact_weo")
    c = w[w.entity_id == "PEER_COMPOSITE"]
    assert set(c.indicator_id) >= {"NGDP_RPCH", "PCPIPCH", "GGXCNL_NGDP", "GGXWDG_NGDP", "BCA_NGDPD", "PPPGDP", "PPPPC"}
    assert c[c.year >= 2026].is_projection.all()
    core = c[c.indicator_id.isin(["NGDP_RPCH", "PCPIPCH", "GGXCNL_NGDP", "GGXWDG_NGDP", "BCA_NGDPD"])]
    assert not core[core.year <= 2024].is_projection.any()     # flag follows the member series + weight, per indicator
    mem = w[w.entity_id.isin(["IND", "BGD", "LKA", "NPL"]) & (w.indicator_id == "NGDP_RPCH")]
    rng = mem.groupby("year").value.agg(["min", "max"])
    g = c[c.indicator_id == "NGDP_RPCH"].set_index("year").value
    assert ((g >= rng.loc[g.index, "min"] - 1e-9) & (g <= rng.loc[g.index, "max"] + 1e-9)).all()
    assert set(range(2026, 2032)) <= set(c[c.indicator_id == "NGDP_RPCH"].year)


# ------------------------------------------------------------------------------------------- dictionary, log, web
def test_data_dictionary_complete():
    need(DOCS / "data_dictionary.md")
    txt = (DOCS / "data_dictionary.md").read_text(encoding="utf-8")
    assert "**MISSING**" not in txt
    for name in TABLES:
        assert f"## {name}" in txt
        for c in P(name).columns:
            assert describe(c), f"{name}.{c} undocumented"
    assert set(TABLES) == {p.stem for p in PROCESSED.glob("*.parquet")}


def test_missing_log_keeps_all_steps():
    log = pd.read_csv(AUDIT / "missing_value_log.csv")
    assert {"weo_annual", "fact_pk_monthly", "fact_remit_monthly"} <= set(log.table)


WEB_FILES = ["meta", "pk_monthly", "remit_fy", "corridors_fy", "flow_map", "bubble", "peers_annual", "weo",
             "corridors_monthly", "reconciliation"]


@pytest.mark.parametrize("name", WEB_FILES)
def test_web_json_valid(name):
    path = WEB_DATA / f"{name}.json"
    txt = path.read_text(encoding="utf-8")
    assert "NaN" not in txt and len(txt) < 400_000
    j = json.loads(txt)
    if name != "meta":
        assert j["meta"].get("source") and set(j["columns"]) == set(j["data"])
        n = {len(v) for v in j["data"].values()}
        assert len(n) == 1 and n.pop() > 0


def test_web_json_reconciles_with_processed():
    j = json.loads((WEB_DATA / "remit_fy.json").read_text(encoding="utf-8"))["data"]
    web = pd.Series(j["value_usd_mn"], index=j["fy_end_year"])
    fy = P("fact_remit_fy")
    proc = fy[fy.corridor == "Total"].set_index("fy_end_year").value_usd_mn
    assert np.allclose(web, proc[web.index], atol=1e-3)
    j2 = json.loads((WEB_DATA / "meta.json").read_text(encoding="utf-8"))
    assert j2["country_colors"]["PAK"] == "#257de0"
