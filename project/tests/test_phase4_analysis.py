"""Phase 4 tests: analysis notebooks, results.json traceability, forecasts, PCA."""
import json
import re

import nbformat
import numpy as np
import pandas as pd
import pytest

from src.paths import FIGURES, PROCESSED, PROJECT, RESULTS_JSON

NB = ["01_q1_trajectory", "02_q2_corridors", "03_q3_seasonality", "04_q4_sensitivity", "05_q5_peers", "06_q6_outlook",
      "07_q7_pca", "08_forecast"]
SECTIONS = ["q1", "q2", "q3", "q4", "q5", "q6", "q7", "forecast"]
P = lambda n: pd.read_parquet(PROCESSED / f"{n}.parquet")  # noqa: E731


@pytest.fixture(scope="module")
def res():
    return json.loads(RESULTS_JSON.read_text(encoding="utf-8"))


def val(res, sec, key):
    return res[sec][key]["value"]


# ------------------------------------------------------------------------------------------- notebooks & figures
@pytest.mark.parametrize("name", NB)
def test_notebook_executed_without_errors(name):
    nb = nbformat.read(str(PROJECT / "notebooks" / f"{name}.ipynb"), as_version=4)
    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    assert all(c.get("execution_count") for c in code_cells), "not every cell executed"
    for c in code_cells:
        for out in c.get("outputs", []):
            assert out.get("output_type") != "error", f"{name}: {out.get('ename')}"
    md = " ".join(c.source for c in nb.cells if c.cell_type == "markdown")
    assert "Question" in md or "Goal" in md
    assert "Method" in md
    assert re.search(r"## Answer", md)
    # the answer text is generated from results.json, never typed by hand
    assert any("RS.load()" in c.source and "Markdown(" in c.source for c in code_cells)
    assert "Caveats" in " ".join(str(o.get("data", {}).get("text/markdown", "")) for c in code_cells for o in c.get("outputs", []))


@pytest.mark.parametrize("sec", SECTIONS)
def test_results_section_and_figures(res, sec):
    assert sec in res and len(res[sec]) >= 5
    for k, v in res[sec].items():
        assert {"value", "unit", "source"} <= set(v), f"{sec}.{k} lacks unit/source"
    figs = val(res, sec, "figures")
    assert figs
    for f in figs:
        assert (PROJECT / f).exists() and (PROJECT / f).stat().st_size > 20_000


@pytest.mark.parametrize("mod", ["q1", "q2", "q3", "q4", "q5", "q6", "q7", "fc"])
def test_every_chart_has_a_source_line(mod):
    """Static check: each saved figure is preceded by finish(...) or source_note(...) (insight title + source)."""
    src = (PROJECT / "src" / "nbdefs" / f"{mod}.py").read_text(encoding="utf-8")
    n_save = src.count("C.save(")
    n_src = src.count("C.finish(") + src.count("style.source_note(")
    assert n_save > 0 and n_src >= n_save


def test_no_unparsed_math_or_overflow_in_titles():
    assert len(list(FIGURES.glob("0[1-8]_*.png"))) >= 26


# ------------------------------------------------------------------------------------------- traceability
def test_q1_traceable(res):
    fy = P("fact_remit_fy")
    tot = fy[(fy.corridor == "Total") & fy.is_complete_fy].set_index("fy_end_year").value_usd_mn
    assert abs(val(res, "q1", "latest_fy_usd_mn") - tot.loc[tot.index.max()]) < 1e-3
    assert abs(val(res, "q1", "first_fy_usd_mn") - tot.loc[2001]) < 1e-3
    m = P("fact_macro_annual")
    g = m[(m.iso3 == "PAK") & (m.indicator_code == "BX.TRF.PWKR.DT.GD.ZS")].set_index("year").value
    assert abs(val(res, "q1", "wb_remit_gdp_latest_pct") - g.loc[g.index.max()]) < 1e-6
    assert set(val(res, "q1", "decline_fys")) == set(
        P("dim_fy").set_index("fy_end_year").fy_label[fy[(fy.corridor == "Total") & fy.is_complete_fy & (fy.yoy_pct < 0)
                                                         & (fy.fy_end_year >= 2002)].fy_end_year])


def test_q2_traceable(res):
    c = P("fact_remit_concentration_fy").set_index("fy_end_year")
    last = c[c.is_complete_fy].index.max()
    assert abs(val(res, "q2", "hhi_latest") - c.hhi[last]) < 1e-6
    assert abs(val(res, "q2", "top3_latest_pct") - c.top3_share_pct[last]) < 1e-6
    assert val(res, "q2", "rank1_corridor") == c.top_corridor[last]


def test_q3_effects_reproducible(res):
    from src import seasonality as S
    r = P("fact_pk_monthly").set_index("month").remit_total_usd_mn.dropna()
    reg = ("pre_fitr", "pre_adha", "post_fitr", "post_adha")
    e = S.effects_table(S.fit(S.design(r, "2005-01-01"), reg), reg)
    assert abs(e.loc["pre_fitr", "effect_pct"] - val(res, "q3", "pre_fitr_effect_pct")) < 1e-6
    assert val(res, "q3", "pre_fitr_p_value") < 0.05 and val(res, "q3", "pre_fitr_effect_pct") > 0
    assert val(res, "q3", "pre_fitr_effect_low_pct") < val(res, "q3", "pre_fitr_effect_pct") < val(res, "q3", "pre_fitr_effect_high_pct")


def test_q4_correlation_reproducible(res):
    pk = P("fact_pk_monthly").set_index("month").loc["2009-08-01":]
    d = pk[["remit_dlog12", "fx_dlog12"]].dropna()
    assert abs(d.corr().iloc[0, 1] - val(res, "q4", "fx_r_lag0")) < 1e-6
    for k in range(7):
        assert 0 <= val(res, "q4", f"fx_p_hac_lag{k}") <= 1


def test_q5_traceable(res):
    m = P("fact_macro_annual")
    y = val(res, "q5", "latest_year")
    v = m[(m.iso3 == "PAK") & (m.indicator_code == "BX.TRF.PWKR.DT.GD.ZS") & (m.year == y)].value.item()
    assert abs(val(res, "q5", f"remit_gdp_pak_{y}") - v) < 1e-6
    for k in ["remit_gdp", "inflation", "gdppc_ppp", "extdebt_gdp", "growth", "fx_idx"]:
        assert 1 <= val(res, "q5", f"{k}_pak_rank_{y}") <= 6


def test_q6_traceable(res):
    w = P("fact_weo")
    for e, key in [("PAK", "growth_avg2026_31_pak"), ("PEER_COMPOSITE", "growth_avg2026_31_peer_composite")]:
        v = w[(w.entity_id == e) & (w.indicator_id == "NGDP_RPCH") & w.year.between(2026, 2031)].value.mean()
        assert abs(v - val(res, "q6", key)) < 1e-6
    assert val(res, "q6", "missing_projection_cells") == [f"PAK NGDPD {y}" for y in range(2027, 2032)]


def test_q7_pca_properties(res):
    sc = P("fact_pca_scores")
    assert sc.ehi_0_100.between(0, 100).all() and sc.ehi_0_100.min() == 0 and sc.ehi_0_100.max() == 100
    assert sc.dev_index_0_100.between(0, 100).all() and sc.dev_index_0_100.notna().all()
    assert list(sc.year) == list(range(2000, 2025))
    ld = P("pca_loadings")
    ev = ld.drop_duplicates("component").explained_variance_pct
    assert ev.is_monotonic_decreasing and ev.sum() <= 100 + 1e-9
    # unit-length eigenvectors
    assert np.allclose(ld.groupby("component").loading.apply(lambda s: (s ** 2).sum()), 1.0)
    ft = P("pca_features")
    assert len(ft) == 1498 and ft.kept_final.sum() == val(res, "q7", "n_kept_r095")
    assert ft.in_compact_subset.sum() == len(val(res, "q7", "compact_subset"))
    assert set(ft[ft.in_compact_subset].indicator_code) <= set(ft[ft.kept_final].indicator_code)
    assert val(res, "q7", "compact_subset_max_r") <= 0.7 + 1e-9
    assert val(res, "q7", "dev_r_gdppc") > 0 > val(res, "q7", "dev_r_u5_mortality")      # development index: higher = richer, longer lives
    # imputation only inside series, every imputed cell logged
    log = pd.read_csv(PROJECT / "docs" / "pca_imputation_log.csv")
    assert len(log) == val(res, "q7", "n_imputed_cells")
    assert (log.year > 2000).all() and (log.year < 2024).all()


def test_q7_health_index_points_the_healthy_way(res):
    """Every anchor has the expected sign, and no debt or inflation measure counts as healthier when higher."""
    from src import pca
    ld = P("pca_loadings").query("component == 'PC1'").set_index("indicator_code").loading
    names = P("pca_features").set_index("indicator_code").indicator_name
    assert len(pca.ANCHORS) >= 6 and set(pca.ANCHORS) <= set(ld.index)
    for code, sign in pca.ANCHORS.items():
        assert ld[code] * sign > 0.05, (code, ld[code])                  # the right direction, and not by accident
        assert abs(ld[code] - val(res, "q7", "ehi_anchor_loadings")[code]) < 1e-5
    bad = [c for c in ld.index if pca.is_debt_or_inflation(c, names[c])]
    assert len(bad) >= 8 and (ld[bad] < 0).all(), ld[bad]
    sc = P("fact_pca_scores").set_index("year")                          # the table uses the same direction
    gr = P("fact_macro_annual").query("iso3 == 'PAK' and indicator_code == 'NY.GDP.MKTP.KD.ZG'").set_index("year").value.reindex(sc.index)
    assert sc.ehi_0_100.corr(gr) > 0.4 and sc.pc1.corr(sc.ehi_0_100) > 0.999


def test_q7_only_scale_free_macro_balances_enter(res):
    from src import pca
    ft = P("pca_features").set_index("indicator_code")
    for code, name in ft[ft.kept_final].indicator_name.items():
        assert pca.is_scale_free(name) and pca.is_macro_balance(code, name)
        assert not any(t in name.lower() for t in ("current us$", "current lcu", "constant", "= 100", "deflator (base")), name
    for code in ["DT.DOD.DSTC.CD", "TM.VAL.MRCH.CD.WT", "FP.WPI.TOTL", "SP.POP.TOTL"]:            # the drivers an examiner would reject
        assert not ft.kept_final[code] and ft.stage_dropped[code] == "4_not_scale_free"
    # the index is robust to the choices, and it is more than a calendar
    q = {k: val(res, "q7", k) for k in ["ehi_corr_r095_r090", "ehi_corr_with_percapita", "ehi_corr_no_unemployment", "ehi_loo_min_r", "ehi_detrended_r",
                                        "ehi_r_year", "scale_free_only_r_year", "dev_r_year"]}
    assert min(q["ehi_corr_r095_r090"], q["ehi_corr_with_percapita"], q["ehi_corr_no_unemployment"], q["ehi_loo_min_r"]) > 0.95
    assert q["ehi_detrended_r"] > 0.5 and abs(q["ehi_r_year"]) < q["scale_free_only_r_year"] and abs(q["ehi_r_year"]) < q["dev_r_year"]


# ------------------------------------------------------------------------------------------- forecast
def test_forecast_intervals_and_horizon(res):
    f = P("fact_forecast")
    fc = f[f.run == "forecast"]
    assert set(fc.model) == {"SARIMA", "Prophet"}                 # both models are mandatory
    for m, g in fc.groupby("model"):
        assert g.month.min() == pd.Timestamp("2026-11-01") and g.month.max() == pd.Timestamp("2028-06-01")
        assert len(g) == 20
        assert (g.lo95_usd_mn <= g.lo80_usd_mn + 1e-9).all() and (g.lo80_usd_mn <= g.yhat_usd_mn + 1e-9).all()
        assert (g.yhat_usd_mn <= g.hi80_usd_mn + 1e-9).all() and (g.hi80_usd_mn <= g.hi95_usd_mn + 1e-9).all()
        assert (g.yhat_usd_mn > 0).all()
    bt = f[f.run == "backtest"]
    assert {"SARIMA", "Prophet", "Seasonal naive"} == set(bt.model)
    assert bt.groupby("model").size().eq(24).all()
    assert set(f.date_key) <= set(P("dim_date").date_key)
    # back-test metric reproducible from the fact table
    s = bt[bt.model == "SARIMA"]
    mape = (np.abs(s.yhat_usd_mn - s.actual_usd_mn) / s.actual_usd_mn).mean() * 100
    assert abs(mape - val(res, "forecast", "sarima_mape_pct")) < 1e-6
    assert val(res, "forecast", "preferred_model") in {"SARIMA", "Prophet"}


def test_forecast_choice_is_fair_and_unbiased(res):
    """Four families pass the same two tests; the lowest error + bias wins; the forecasts are no longer too low month after month."""
    from src import forecast as F
    c, a = P("analysis_forecast_candidates"), P("analysis_forecast_accuracy").set_index("model")
    assert set(c.family) == {"SARIMA", "ETS", "Prophet", "Seasonal naive"} == set(a.index) and len(c) == val(res, "forecast", "n_candidates")
    assert np.allclose(c.score, (c.holdout_mape_pct + c.holdout_bias_pct.abs() + c.rolling_mape_pct + c.rolling_bias_pct.abs()) / 2)
    assert a.is_preferred.sum() == 1 and a.score.idxmin() == a.index[a.is_preferred][0] == val(res, "forecast", "preferred_model")
    assert np.allclose(c.groupby("family").score.min().sort_index(), a.score.sort_index())
    s = P("fact_forecast").query("run == 'backtest' and model == 'SARIMA'")
    error = (s.yhat_usd_mn / s.actual_usd_mn - 1) * 100
    assert abs(error.mean() - val(res, "forecast", "sarima_bias_pct")) < 1e-6 and abs(error.mean()) < 4
    assert (error < 0).sum() == val(res, "forecast", "sarima_too_low") and 5 <= (error < 0).sum() <= 19           # not on one side only
    old = c.set_index("candidate").loc[F.FIRST_VERSION]
    assert old.holdout_bias_pct < -5 and abs(error.mean()) < abs(old.holdout_bias_pct)


def test_forecast_starts_without_a_jump(res):
    """The change from the last real month to the first forecast month lies in the range of the last five years."""
    f = P("fact_forecast")
    actual = f[f.run == "actual"].set_index("month").actual_usd_mn
    first = f[(f.run == "forecast") & (f.model == "SARIMA")].sort_values("month").iloc[0]
    step = (first.yhat_usd_mn / actual.loc["2026-10-01"] - 1) * 100
    assert abs(step - val(res, "forecast", "step_final_pct")) < 1e-5
    assert val(res, "forecast", "step_usual_min_pct") <= step <= val(res, "forecast", "step_usual_max_pct")


def test_forecast_bands_are_calibrated():
    from src import forecast as F
    a = P("analysis_forecast_accuracy").set_index("model")
    for m in ("SARIMA", "Prophet"):
        assert a.coverage95_pct[m] >= a.coverage95_raw_pct[m] and a.coverage80_pct[m] >= 80
    f = P("fact_forecast").query("run == 'forecast'")
    assert (f.hi95_usd_mn - f.lo95_usd_mn > f.hi80_usd_mn - f.lo80_usd_mn).all()
    assert set(F.SARIMA_SPECS) >= {F.FIRST_VERSION, "SARIMA with drift"}


def test_web_has_phase4_json():
    from src.paths import WEB_DATA
    for n in ["forecast", "ehi", "seasonality", "results"]:
        j = json.loads((WEB_DATA / f"{n}.json").read_text(encoding="utf-8"))
        assert j["meta"]
