"""Phase 9: the written documents hold the same numbers as results.json, their words fit, and every link and picture exists."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from conftest import need

from src.paths import ANALYSIS, DOCS, FIGURES, PIPELINE, PROCESSED, RESULTS_JSON, ROOT, SECONDARY, TOOLS, WORK_DOCS, notebook_path

TEMPLATES = TOOLS / "docs_template"
NAMES = ["final_report.md", "methodology.md", "course_alignment.md", "viva_prep.md", "presentation_outline.md", "demo_script.md"]
R = {s: {k: v["value"] for k, v in d.items()} for s, d in json.loads(RESULTS_JSON.read_text(encoding="utf-8")).items() if s != "_meta"}


def where(name: str) -> Path:
    """Documents to hand in are in folder 5, working documents in Secondary_Files/docs."""
    return (WORK_DOCS if name in ("final_report.md", "course_alignment.md", "claim_trace.md") else DOCS) / name


def read(path: Path) -> str:
    need(path)
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", [*NAMES, "claim_trace.md"])
def test_documents_are_the_rendered_templates(name):
    need(where(name))
    from src.build_docs import documents, target
    assert target(name) == where(name)
    assert read(where(name)) == documents()[name]


@pytest.mark.parametrize("name", NAMES)
def test_no_result_is_typed_into_a_template(name):
    text = re.sub(r"\{\{.*?\}\}|https?://\S+|`[^`]*`", " ", read(TEMPLATES / name))
    allowed = {"0.95", "0.90", "0.7"}                                      # limits that we chose for the PCA
    assert set(re.findall(r"\d+\.\d+", text)) <= allowed
    assert set(re.findall(r"(\d+)\s?%", text)) <= {"5", "7", "80", "90", "95", "100"}          # intervals, coverage, SBP target, zoom
    assert not re.findall(r"\d+ (?:billion|million|times)", text)


def test_the_words_still_fit_the_numbers():
    """Directions, rankings and reasons stated in the final report and the viva answers."""
    q1, q2, q3, q4, q5, q6, q7, fc = (R[k] for k in ("q1", "q2", "q3", "q4", "q5", "q6", "q7", "forecast"))
    assert [q2[f"rank{i}_corridor"] for i in (1, 2, 3)] == ["Saudi Arabia", "UAE", "UK"]
    assert q1["wb_remit_gdp_peak_year"] == q1["wb_remit_gdp_latest_year"]                       # "the highest value since 2000"
    assert q2["hhi_peak"] > q2["hhi_base"] > q2["hhi_latest"] and q2["gcc_share_latest_pct"] > 50
    for eid in ("fitr", "adha"):
        assert q3[f"pre_{eid}_effect_low_pct"] > 0 > q3[f"post_{eid}_effect_high_pct"]
    assert abs(q3["post_fitr_effect_pct"]) < q3["pre_fitr_effect_pct"] and 0.4 < q3["r_squared"] < 0.6          # "about half"
    assert q4["fx_p_lag0_pre2020"] > 0.05 and q4["cpi_p_hac_lag0"] > 0.05 and q4["fx_r_lag0_excl_2022_23"] < 0
    assert sorted(q4["annual_sig_countries_depr"]) == ["LKA", "PAK"]
    year = q5["latest_year"]
    remit = {i: q5[f"remit_gdp_{i}_{year}"] for i in ("pak", "ind", "bgd", "lka", "npl", "egy")}
    assert max(remit["ind"], remit["bgd"], remit["lka"]) < remit["pak"] < min(remit["npl"], remit["egy"])
    income = {i: q5[f"gdppc_ppp_{i}_{year}"] for i in remit}
    assert sorted(income, key=income.get)[:2] == ["npl", "pak"]
    fx = {i: q5[f"fx_idx_{i}_{year}"] for i in remit}
    assert sorted(fx, key=fx.get)[-2:] == ["pak", "egy"]
    assert 1 < q5["pak_best_rank"] and q5["pak_worst_rank"] < 6
    assert q6["growth_gap_pak_vs_composite_proj_pp"] < 0 and q6["gov_debt_pak_2031"] < q6["gov_debt_pak_2026"]
    assert q6["inflation_avg2026_31_pak"] > q6["inflation_avg2026_31_peer_composite"]
    assert fc["preferred_model"] == "SARIMA" and fc["sarima_mape_pct"] < fc["prophet_mape_pct"] < fc["seasonal_naive_mape_pct"]
    families = ("sarima", "ets", "prophet", "seasonal_naive")
    assert min(families, key=lambda m: abs(fc[f"{m}_bias_pct"])) == "sarima" == min(families, key=lambda m: fc[f"{m}_score"])
    assert fc["prophet_too_low"] < 8 and fc["first_version_too_low"] > 20 and fc["first_version_bias_pct"] < 0                # "too high in most", "too low"
    assert fc["sarima_rolling_mape_pct"] < fc["prophet_rolling_mape_pct"] and fc["sarima_rolling_mape_pct"] > fc["sarima_mape_pct"]
    assert fc["sarima_mape_pct"] < fc["first_version_mape_pct"] and fc["first_version_rolling_mape_pct"] < fc["sarima_rolling_mape_pct"]   # said openly
    assert fc["step_first_version_pct"] < fc["step_usual_pct"] < fc["step_final_pct"] < 0                                     # the drop in November
    assert fc["growth_y1_first_version_pct"] < fc["growth_y1_actual_pct"] < fc["growth_y1_final_pct"]
    for m, b in ((m, b) for m in ("sarima", "prophet") for b in (80, 95)):
        assert fc[f"{m}_rolling_coverage{b}_pct"] < b and fc[f"{m}_band_factor{b}"] > 1                                       # "the bands were too narrow"
    assert q7["cluster_pc_ari"] < 0.3 and min(q7[k] for k in ("ehi_corr_r095_r090", "ehi_corr_with_percapita", "ehi_corr_no_unemployment")) > 0.99
    assert set(q7["ehi_lowest_years"]) <= {2020, 2021, 2022, 2023} and q7["ehi_latest"] < q7["ehi_2000"]                      # "COVID-19 and the currency crisis"
    assert q7["ehi_n_debt_inflation"] == q7["ehi_n_debt_inflation_neg"] and abs(q7["ehi_loading_current_account"]) < 0.02
    assert q7["ehi_loading_remit_gdp"] < -0.1 and q7["ehi_r_poverty"] > 0.5 and q7["scale_free_only_r_year"] > 0.95 and q7["dev_r_life_exp"] > 0.95
    assert "Pakistani firms" not in read(where("final_report.md")) or "BM.KLT.DINV.WD.GD.ZS" in q7["compact_subset"]


def test_crisis_shortfall_is_the_average_effect():
    """With an interaction term, the window coefficient alone is the effect at zero depreciation; the report must use the average."""
    from src.sensitivity import gap_average, gap_test
    rng = np.random.default_rng(1)
    idx = pd.date_range("2010-01-01", periods=150, freq="MS")
    fx, cpi = pd.Series(rng.normal(5, 5, 150), idx), pd.Series(rng.normal(8, 2, 150), idx)
    inside = (idx >= "2018-01-01") & (idx <= "2019-12-01")
    fx[inside] += 25
    y = 10 - 0.5 * fx + inside * (-40 + 0.6 * fx) + rng.normal(0, 0.5, 150)
    model, frame = gap_test(y, fx, cpi, "2018-01-01", "2019-12-01")
    result = gap_average(model, frame)
    assert model.params["gap"] == pytest.approx(-40, abs=2)
    assert result["avg"] == pytest.approx((-40 + 0.6 * fx[inside]).mean(), abs=0.5)
    assert result["avg_low"] < result["avg"] < result["avg_high"] and result["months"] == 24


def test_strongest_month_claim():
    from src.seasonality import design, strongest_month_before_eid
    need(PROCESSED / "fact_pk_monthly.parquet")
    total = pd.read_parquet(PROCESSED / "fact_pk_monthly.parquet").set_index("month").remit_total_usd_mn.dropna()
    hit, years = strongest_month_before_eid(design(total, "2005-01-01"))
    assert (hit, years) == (R["q3"]["strongest_before_eid_years"], R["q3"]["strongest_before_eid_of"]) and hit > years / 2


@pytest.mark.parametrize("name", NAMES)
def test_pictures_and_files_exist(name):
    text = read(where(name))
    for target in re.findall(r"!\[[^\]]+\]\(([^)]+)\)", text):
        assert (where(name).parent / target).exists(), target
    for path in re.findall(r"`((?:[1-5]_\w+|Secondary_Files|docs|src|build_tools|reports|data|notebooks)/[\w./]+\.\w+)`", text):
        assert any((d / path).exists() for d in (ROOT, PIPELINE, ANALYSIS, SECONDARY)), path
    for figure in re.findall(r"`(\d\d_[\w]+\.png)`", text):
        assert (FIGURES / figure).exists(), figure
    for notebook in re.findall(r"notebook `(\d\d_\w+)`", text):
        assert notebook_path(notebook).exists(), notebook


def test_every_question_and_reference_is_in_the_report():
    text = read(where("final_report.md"))
    for q in range(1, 8):
        section = text.split(f"### Q{q}. ")[1].split("\n### ")[0]
        assert "![" in section and "*Evidence: notebook" in section
    for name in ("Kirk", "Knaflic", "Munzner", "Wexler", "International Monetary Fund. (2026)", "Our World in Data", "State Bank of Pakistan", "World Bank. (2026)"):
        assert name in text.split("## References")[1]


def test_every_number_of_the_report_is_traced():
    from src.build_web import PLACEHOLDER
    trace, template = read(where("claim_trace.md")), read(TEMPLATES / "final_report.md")
    keys = {f"{m.group(1)}.{m.group(2)}" for m in PLACEHOLDER.finditer(template) if not m.group(2).endswith(("_table", "_list"))}
    assert len(keys) > 60 and all(f"`{k}`" in trace for k in keys)


@pytest.mark.parametrize("kind", ["pdf", "docx"])
def test_exported_report_is_current(kind):
    """The PDF and the Word file were made from the report as it is now."""
    path = DOCS / f"final_report.{kind}"
    need(path)
    if kind == "pdf":
        from pypdf import PdfReader
        got = " ".join(re.sub(r"\s*\d+ / \d+\s*$", "", page.extract_text()) for page in PdfReader(path).pages)      # without page numbers
    else:
        from docx import Document
        doc = Document(path)
        got = " ".join([p.text for p in doc.paragraphs] + [c.text for t in doc.tables for row in t.rows for c in row.cells])
        assert len(doc.inline_shapes) == read(where("final_report.md")).count("![")
    text = re.sub(r"!\[.*?\]\(.*?\)", "", read(where("final_report.md")))
    squash = lambda s: re.sub(r"\s+", "", s)
    missing = [n for n in set(re.findall(r"\d[\d,.]*\d", text)) if n not in squash(got)]
    assert not missing
    for sentence in re.findall(r"^[A-Z][^|*`\[\n]{60,}$", text, flags=re.M):
        assert squash(sentence) in squash(got), sentence
