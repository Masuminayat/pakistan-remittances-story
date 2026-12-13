"""Phase 2 tests: tidy cleaned tables — keys, dates, ranges, hierarchy sums, continuity, reconciliations."""
import numpy as np
import pandas as pd
import pytest

from src.paths import AUDIT, CLEANED


def t(name):
    return pd.read_parquet(CLEANED / f"{name}.parquet")


@pytest.fixture(scope="module")
def remit():
    return t("remit_corridor_monthly")


def piv(remit, corridors):
    d = remit[remit.corridor.isin(corridors) & remit.level.isin(["total", "cash", "encashment"])]
    return d.pivot(index="month", columns="corridor", values="value_usd_mn")


# ---------- keys & dates ----------
@pytest.mark.parametrize("name,key", [
    ("remit_corridor_monthly", ["month", "corridor"]),
    ("remit_fy_reported", ["fy_end_year", "corridor"]),
    ("pk_fx_monthly", ["month"]),
    ("pk_cpi_monthly", ["month"]),
    ("pk_cpi_series_monthly", ["month", "series_key"]),
    ("macro_annual", ["iso3", "indicator_code", "year"]),
    ("weo_annual", ["entity_id", "indicator_id", "year"]),
    ("wb_pak_long", ["indicator_code", "year"]),
    ("wb_indicator_meta", ["indicator_code"]),
])
def test_no_duplicate_keys(name, key):
    d = t(name)
    assert not d.duplicated(key).any(), d[d.duplicated(key, keep=False)].head()


@pytest.mark.parametrize("name", ["remit_corridor_monthly", "pk_fx_monthly", "pk_cpi_monthly", "pk_cpi_series_monthly"])
def test_monthly_dates_first_of_month(name):
    m = pd.to_datetime(t(name).month)
    assert m.notna().all() and (m.dt.day == 1).all()


@pytest.mark.parametrize("name", ["remit_corridor_monthly", "pk_fx_monthly", "pk_cpi_monthly"])
def test_fiscal_year_labels(name):
    d = t(name)
    m = pd.to_datetime(d.month)
    assert (d.fy_end_year == m.dt.year + (m.dt.month >= 7)).all()
    assert (d.fy_label == "FY" + (d.fy_end_year - 1).astype(str) + "-" + (d.fy_end_year % 100).astype(str).str.zfill(2)).all()


# ---------- remittances ----------
def test_no_negative_remittances(remit):
    assert (remit.value_usd_mn.dropna() >= 0).all()
    assert remit.value_usd_mn.notna().all()


def test_remit_months_continuous(remit):
    m = pd.DatetimeIndex(sorted(remit.month.unique()))
    assert m.min() == pd.Timestamp("1972-07-01") and m.max() == pd.Timestamp("2026-10-01")
    assert len(m) == len(pd.date_range(m.min(), m.max(), freq="MS")) == 652


def test_top_level_sums_to_cash(remit):
    """For every month the numbered top-level corridors sum to the SBP cash row within ±0.05 US$ mn."""
    top = remit[remit.is_top_level].groupby("month").value_usd_mn.sum()
    cash = remit[remit.level == "cash"].set_index("month").value_usd_mn
    diff = (top - cash).abs()
    assert diff.max() <= 0.05, diff.idxmax()


def test_total_equals_cash_plus_encashment(remit):
    p = piv(remit, ["Total", "Cash", "Encashment FEBC/FCBC"]).fillna({"Encashment FEBC/FCBC": 0})
    assert ((p["Cash"] + p["Encashment FEBC/FCBC"]) - p["Total"]).abs().max() <= 0.05
    assert p.loc["2018-07-01":, "Encashment FEBC/FCBC"].eq(0).all()  # folded into 'Other countries' from Jul 2018


def test_children_sum_to_parent_no_double_count(remit):
    """Sub-regions / group members sum to their parent and are never flagged top-level."""
    kids = remit[remit.parent_corridor.notna()]
    assert not kids.is_top_level.any()
    s = kids.groupby(["month", "parent_corridor"]).value_usd_mn.sum()
    par = remit[remit.level == "group"].set_index(["month", "corridor"]).value_usd_mn
    par.index.names = ["month", "parent_corridor"]
    assert (s - par.reindex(s.index)).abs().max() <= 0.05
    assert set(remit[remit.level == "group"].corridor) == {"UAE", "Other GCC", "EU"}


def test_top_level_set(remit):
    pre = set(remit[(remit.month < "2018-07-01") & remit.is_top_level].corridor)
    post = set(remit[(remit.month >= "2018-07-01") & remit.is_top_level].corridor)
    assert len(pre) == 12 and len(post) == 15
    assert post - pre == {"Malaysia", "South Africa", "South Korea"}


def test_fy_reported_matches_monthly_sum(remit):
    fy = t("remit_fy_reported")
    rep = fy[fy.corridor == "Total"].set_index("fy_end_year").value_usd_mn
    mon = remit[remit.corridor == "Total"].groupby("fy_end_year").value_usd_mn.sum()
    common = rep.index.intersection(mon.index)
    assert len(common) == 54
    assert (rep[common] - mon[common]).abs().max() <= 0.05


def test_revised_flag(remit):
    rev = remit[remit.is_revised]
    assert set(rev.month) == {pd.Timestamp("2026-09-01")}


def test_negligible_flagged_as_zero(remit):
    neg = remit[remit.value_flag == "negligible"]
    assert len(neg) == 22 and (neg.value_usd_mn == 0).all() and neg.value_raw.notna().all()


def test_remit_plausible_range(remit):
    tot = remit[remit.corridor == "Total"].set_index("month").value_usd_mn
    assert tot.min() > 0 and tot.max() < 6000
    assert tot.loc["2025-07-01":].min() > 2000


# ---------- FX ----------
def test_fx_continuous_through_nov_2026():
    fx = t("pk_fx_monthly").set_index("month")
    assert fx.index.max() == pd.Timestamp("2026-11-01")
    assert len(fx) == len(pd.date_range(fx.index.min(), fx.index.max(), freq="MS"))
    assert fx.pkr_per_usd.notna().all()


def test_fx_plausible_and_matches_sbp_mom():
    fx = t("pk_fx_monthly").set_index("month")
    assert fx.pkr_per_usd.between(3, 400).all()
    calc = (fx.pkr_per_usd.shift(1) / fx.pkr_per_usd - 1) * 100
    assert (calc - fx.sbp_pkr_app_mom_pct).abs().dropna().max() < 1e-6


# ---------- CPI ----------
def test_cpi_spliced_continuous_from_jul_2009():
    c = t("pk_cpi_monthly").set_index("month")
    assert c.index.min() == pd.Timestamp("2009-07-01") and c.index.max() == pd.Timestamp("2026-11-01")
    assert len(c) == len(pd.date_range(c.index.min(), c.index.max(), freq="MS"))
    assert c.cpi_yoy_pct.notna().all() and c.cpi_index_fy2016.notna().all()
    assert set(c.loc[:"2016-06-01", "cpi_base"]) == {"2007-08"} and set(c.loc["2016-07-01":, "cpi_base"]) == {"2015-16"}


def test_cpi_plausible_and_index_consistent():
    c = t("pk_cpi_monthly").set_index("month")
    assert c.cpi_yoy_pct.between(-5, 50).all()
    imp = (c.cpi_index_fy2016 / c.cpi_index_fy2016.shift(12) - 1) * 100
    err = (imp - c.cpi_yoy_pct).abs().dropna()
    outside_rebase_year = err.drop(err.loc["2016-07-01":"2017-06-01"].index)
    assert err.mean() < 0.2 and outside_rebase_year.max() < 0.5
    fy16 = c.loc["2015-07-01":"2016-06-01", "cpi_index_fy2016"].mean()
    assert abs(fy16 - 100) < 1e-9


# ---------- annual macro ----------
def test_macro_complete_and_derived_ratios():
    m = t("macro_annual")
    p = m.pivot_table(index=["iso3", "year"], columns="indicator_code", values="value")
    assert (p["DERIVED.REMIT_GDP_PCT"] - p["BX.TRF.PWKR.DT.GD.ZS"]).abs().max() < 0.01
    assert p.loc[(slice(None), 2000), "DERIVED.REMIT_IDX_2000"].eq(100).all()
    owid = p["OWID.CPI_INFLATION"].dropna()
    wb = p["FP.CPI.TOTL.ZG"].reindex(owid.index).dropna()
    assert (owid.reindex(wb.index) - wb).abs().max() < 1e-3
    for code in ["BX.TRF.PWKR.CD.DT", "DERIVED.DEBT_GDP_PCT", "NY.GDP.PCAP.PP.CD"]:
        sub = m[(m.indicator_code == code) & m.year.between(2000, 2025)]
        assert sub.groupby("iso3").size().min() == 26, code
    assert p["DERIVED.REMIT_GDP_PCT"].dropna().between(0, 40).all()
    assert m.unit.notna().all()


# ---------- WEO ----------
def test_weo_projection_flags():
    w = t("weo_annual")
    for _, g in w.groupby(["entity_id", "indicator_id"]):
        flags = g.sort_values("year").is_projection.astype(int).values
        assert (np.diff(flags) >= 0).all()  # once projected, always projected
    pak = w[(w.entity_id == "PAK") & (w.indicator_id == "NGDP_RPCH")].set_index("year")
    assert not pak.loc[2025, "is_projection"] and pak.loc[2026, "is_projection"]
    ind = w[(w.entity_id == "IND") & (w.indicator_id == "NGDP_RPCH")].set_index("year")
    assert not ind.loc[2025, "is_projection"] and ind.loc[2026, "is_projection"]   # FY2025/26 → 2025
    core = w[w.entity_type.eq("country") & w.year.between(2026, 2031) & w.indicator_id.ne("NGDPD")]
    assert core.value.notna().all()   # the 8 proposal indicators: complete projections
    gap = w[(w.indicator_id == "NGDPD") & w.entity_type.eq("country") & w.year.between(2026, 2031) & w.value.isna()]
    assert set(zip(gap.entity_id, gap.year)) == {("PAK", y) for y in range(2027, 2032)}  # known gap (logged)


def test_weo_pakistan_inflation_matches_sbp_fy_average():
    c = t("pk_cpi_monthly")
    fy = c.groupby("fy_end_year").filter(lambda g: len(g) == 12).groupby("fy_end_year").cpi_yoy_pct.mean()
    w = t("weo_annual")
    wp = w[(w.entity_id == "PAK") & (w.indicator_id == "PCPIPCH")].set_index("year").value
    common = fy.index.intersection(wp.index)
    assert len(common) >= 15 and (fy[common] - wp[common]).abs().max() < 0.6


# ---------- WB Pakistan ----------
def test_wb_pak_shapes():
    wide = t("wb_pak_wide")
    assert wide.shape == (66, 1499)  # year + 1,498 indicators
    meta = t("wb_indicator_meta")
    assert len(meta) == 1498 and meta.indicator_name.notna().all()
    assert (meta.coverage_2000_2024_pct >= 80).sum() == 850


# ---------- logs ----------
def test_row_counts_logged():
    rc = pd.read_csv(AUDIT / "row_counts_cleaned.csv")
    for r in rc.itertuples():
        assert len(t(r.table)) == r.rows, r.table


def test_missing_value_log_covers_tables():
    log = pd.read_csv(AUDIT / "missing_value_log.csv")
    assert {"remit_corridor_monthly", "pk_fx_monthly", "pk_cpi_monthly", "macro_annual", "weo_annual",
            "wb_pak_wide"} <= set(log.table)
    assert log.treatment.notna().all() and log.reason.notna().all()
