"""Phase 5 tests: KPI table, generated TMDL model, DAX ↔ pipeline reconciliation (offline, no Power BI needed)."""
import json
import re

import pandas as pd
import pytest

from src import build_pbip as B
from src import kpi as K
from src import style
from src.data_dictionary import TABLES
from src.paths import DOCS, PROCESSED, PROJECT
from src.pbi_measures import measures
from src.pbi_reconcile import reconcile
from src.results import load

DEF = B.MODEL / "definition"
P = lambda n: pd.read_parquet(PROCESSED / f"{n}.parquet")
MEAS = measures()


# ---------------------------------------------------------------------------------------------- KPIs
def test_kpi_status_rule():
    nan = float("nan")
    assert K.status(6, 5, 7, 3, 9) == "good" and K.status(9, 5, 7, 3, 9) == "warning" and K.status(9.1, 5, 7, 3, 9) == "critical"
    assert K.status(1, nan, 2, nan, 3) == "good" and K.status(-1, 0, nan, -2, nan) == "warning"


def test_kpi_table_complete_and_bands_nested():
    d = P("dim_kpi")
    assert len(d) == 8 and d.kpi_id.is_unique
    assert d[["rule_text", "why_it_matters", "benchmark_source", "unit"]].notna().all().all()
    lo = d.dropna(subset=["good_min", "warn_min"]); hi = d.dropna(subset=["good_max", "warn_max"])
    assert (lo.warn_min <= lo.good_min).all() and (hi.warn_max >= hi.good_max).all()
    assert d[["good_min", "good_max"]].notna().any(axis=1).all()


def test_kpi_status_in_results_recomputed():
    r, d = load()["kpi"], P("dim_kpi").set_index("kpi_id")
    for k, x in d.iterrows():
        assert r[f"{k}_status"]["value"] == K.status(r[f"{k}_value"]["value"], x.good_min, x.good_max, x.warn_min, x.warn_max)


def test_metric_table_directions_match_q5():
    d = P("dim_metric").set_index("metric_id")
    assert d.higher_is_better.drop([i for i in d.index if i.startswith("weo")]).to_dict() == {
        "remit_gdp": True, "inflation": False, "gdppc_ppp": True, "extdebt_gdp": False, "growth": True, "fx_idx": False}


def test_metric_names_are_unique_because_slicers_select_by_name():
    """Regression: two metrics with one name made [Metric Value] fall back to remittances without any error."""
    d = P("dim_metric")
    assert d.metric_name.is_unique
    q = (PROJECT / "powerbi" / "queries" / "reconciliation.dax").read_text(encoding="utf-8")
    assert q.count("dim_metric[metric_name] = n") == 3            # the live check selects metrics the way a slicer does


# ---------------------------------------------------------------------------------------------- model files
def test_every_processed_table_is_in_the_model():
    files = {p.stem for p in (DEF / "tables").glob("*.tmdl")}
    assert files == set(TABLES) | {"_Measures", B.LAG_TABLE}


@pytest.mark.parametrize("name", list(TABLES))
def test_table_files_are_up_to_date(name):
    """The committed TMDL equals what the generator writes from today's tables."""
    assert (DEF / "tables" / f"{name}.tmdl").read_text(encoding="utf-8") == B.table_tmdl(name)


def test_measure_file_up_to_date():
    assert (DEF / "tables" / "_Measures.tmdl").read_text(encoding="utf-8") == B.measures_tmdl()


def test_relationships_one_to_many_and_unambiguous():
    for ft, fc, tt, tc in B.RELATIONSHIPS:
        one, many = P(tt)[tc], P(ft)[fc]
        assert one.is_unique and one.notna().all(), (tt, tc)
        assert set(many.dropna()) <= set(one), (ft, fc)
    edges = {(tt, ft) for ft, _, tt, _ in B.RELATIONSHIPS}
    assert len(edges) == len(B.RELATIONSHIPS)

    def paths(a, b):
        return (a == b) + sum(paths(y, b) for x, y in edges if x == a)
    nodes = {n for e in edges for n in e}
    assert all(paths(a, b) <= 1 for a in nodes for b in nodes if a != b), "more than one filter path between two tables"
    txt = (DEF / "relationships.tmdl").read_text(encoding="utf-8")
    assert txt.count("relationship ") == len(B.RELATIONSHIPS)
    assert "bothDirections" not in txt and "toCardinality: many" not in txt


def test_date_table_marked_and_keys_hidden():
    t = (DEF / "tables" / "dim_date.tmdl").read_text(encoding="utf-8")
    assert "dataCategory: Time" in t and re.search(r"column date\n\t\tdataType: dateTime\n\t\tisKey", t)
    assert re.search(r"column date_key\n\t\tdataType: int64\n\t\tisHidden", t)


def test_only_project_root_is_an_absolute_path():
    hits = [p.name for p in B.MODEL.rglob("*.tmdl") if re.search(r"[A-Za-z]:\\", p.read_text(encoding="utf-8"))]
    assert hits in ([], ["expressions.tmdl"])
    for n in TABLES:
        assert "File.Contents(ProjectRoot &" in (DEF / "tables" / f"{n}.tmdl").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------- measures
def test_measures_documented_and_grouped():
    for x in MEAS:
        assert x["desc"] and len(x["desc"]) > 15 and x["folder"], x["name"]


REQUIRED = ["Total Remittances", "FYTD Remittances", "Prior FY Remittances (US$ bn)", "YoY %", "MoM %", "Remittances 12M Rolling",
            "Corridor Share %", "Top-3 Share %", "HHI", "Remittances % GDP", "Avg PKR/USD", "PKR Depreciation YoY %", "CPI YoY %",
            "Debt % GDP", "Peer Average", "Pakistan vs Peer Gap", "Rank among Peers", "KPI Status", "Inflation Status", "Forecast",
            "Forecast Low 80", "Forecast High 80", "Forecast Low 95", "Forecast High 95", "Economic Health Index", "Title Headline"]


@pytest.mark.parametrize("name", REQUIRED)
def test_spec_measures_exist(name):
    assert name in {x["name"] for x in MEAS}


def test_measure_references_resolve():
    """Every table[column] and [measure] used in DAX exists."""
    cols = {f"{t}[{c}]" for t in TABLES for c in P(t).columns} | {f"{B.LAG_TABLE}[Lag (months)]"}
    names = {x["name"] for x in MEAS}
    for x in MEAS:
        dax = re.sub(r'"[^"]*"', '""', x["dax"])
        for t, c in re.findall(r"\b([a-z_]\w*)\[([^\]]+)\]", dax):
            assert f"{t}[{c}]" in cols, (x["name"], t, c)
        for ref in re.findall(r"(?<![\w'])\[([^\]@]+)\]", dax):
            assert ref in names or ref in {"mi"}, (x["name"], ref)


def test_status_colours_come_from_style():
    dax = next(x["dax"] for x in MEAS if x["name"] == "KPI Colour")
    assert all(style.STATUS[k] in dax for k in ("good", "warning", "critical"))


# ---------------------------------------------------------------------------------------------- reconciliation
def test_powerbi_matches_pipeline():
    """DAX engine output (captured via the MCP) equals results.json / processed tables for every check."""
    d = reconcile()
    assert len(d) >= 90 and d.match.all(), d[~d.match].to_string()
    saved = pd.read_csv(DOCS / "reconciliation_powerbi.csv")
    assert list(saved.check) == list(d.check) and saved.match.all()


def test_reconciliation_covers_the_spec():
    keys = set(json.loads((B.PBI / "queries" / "engine_output.json").read_text(encoding="utf-8"))["values"])
    need = {"total_fy2001", "total_fy2023", "total_fy2026", "share_UAE_fy2001", "share_UAE_fy2026", "remit_gdp_2000",
            "remit_gdp_2015", "remit_gdp_2025", "ehi_2000", "ehi_2024"} | {f"kpi_{k}_status" for k in P("dim_kpi").kpi_id}
    assert need <= keys


def test_growth_kpi_names_its_source_and_shows_the_other_one():
    """IMF and World Bank growth differ (3.2 vs 3.7 for Pakistan in 2025) and give a different status, so the KPI must say both."""
    k = pd.read_parquet(PROCESSED / "dim_kpi.parquet").set_index("kpi_id").loc["gdp_growth"]
    res = load()["kpi"]
    year = int(res["gdp_growth_period"]["value"])
    m = pd.read_parquet(PROCESSED / "fact_macro_annual.parquet")
    wb = m[(m.iso3 == "PAK") & (m.indicator_code == "NY.GDP.MKTP.KD.ZG") & (m.year == year)].value.dropna()
    assert "IMF" in k.kpi_name
    if len(wb):
        assert f"World Bank {wb.iloc[0]:.1f}% = " in k.rule_text


def test_kpi_rules_use_the_words_shown_on_the_lights():
    """The rule text must name the same three states as the status labels in the report."""
    rules = pd.read_parquet(PROCESSED / "dim_kpi.parquet").rule_text
    labels = [x["dax"] for x in MEAS if '"● ' in x["dax"]]
    assert len(labels) == 1
    for state, word in K.WORDS.items():
        assert rules.str.contains(f"{word}: ", regex=False).all(), word
        assert re.search(f'"{state}", "[●▲■] {word}"', labels[0]), word
