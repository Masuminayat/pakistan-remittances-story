"""Phase 6 tests: the generated PBIR report (offline; the visual check in Desktop is documented in PROJECT_BRAIN.md)."""
import json
import re

import pandas as pd
import pytest

from src import build_report as BR
from src import style
from src.build_pbip import LAG_TABLE, PBI, REPORT
from src.data_dictionary import TABLES
from src.paths import DOCS, PROCESSED
from tests.conftest import need
from src.pbi_measures import measures
from src.report_pages import PAGES

DEF = REPORT / "definition"
J = lambda p: json.loads(p.read_text(encoding="utf-8"))
ORDER = J(DEF / "pages" / "pages.json")["pageOrder"]
PAGE = {n: J(DEF / "pages" / n / "page.json") for n in ORDER}
VIS = {(n, p.parent.name): J(p) for n in ORDER for p in sorted((DEF / "pages" / n / "visuals").glob("*/visual.json"))}
BOOK = {p.name.split(".")[0]: J(p) for p in (DEF / "bookmarks").glob("*.bookmark.json")}
MAIN = [n for n in ORDER if not n.startswith("tt_")]
NATIVE = {"actionButton", "azureMap", "barChart", "card", "columnChart", "decompositionTreeVisual", "hundredPercentStackedColumnChart",
          "lineChart", "pageNavigator", "pivotTable", "scatterChart", "shape", "slicer", "tableEx", "textbox"}
CHARTS = {"barChart", "columnChart", "hundredPercentStackedColumnChart", "lineChart", "scatterChart"}


def walk(o):
    """Every dict inside a JSON value."""
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def literal(props: dict, key: str):
    """Literal text of one formatting property (None if missing)."""
    return props.get(key, {}).get("expr", {}).get("Literal", {}).get("Value")


def of(page: str, vtype: str) -> list[dict]:
    return [v for (p, _), v in VIS.items() if p == page and v["visual"]["visualType"] == vtype]


# ---------------------------------------------------------------------------------------------- structure
def test_twelve_pages_plus_tooltips_in_spec_order():
    assert MAIN == ["home", "scorecard", "trajectory", "corridors", "seasonality", "sensitivity", "peers", "outlook", "ehi", "forecast", "drill", "about"]
    assert [n for n in ORDER if n not in MAIN] == ["tt_month", "tt_kpi"]
    hidden = [n for n in ORDER if PAGE[n].get("visibility") == "HiddenInViewMode"]
    assert hidden == ["drill", "tt_month", "tt_kpi"]


def test_files_equal_the_generator(tmp_path, monkeypatch):
    """Nobody edited the report by hand: a fresh build gives the same files."""
    monkeypatch.setattr(BR, "REPORT", tmp_path)
    monkeypatch.setattr(BR, "DEF", tmp_path / "definition")
    BR.build()
    new = {p.relative_to(tmp_path).as_posix(): p.read_text(encoding="utf-8") for p in tmp_path.rglob("*.json")}
    old = {p.relative_to(REPORT).as_posix(): p.read_text(encoding="utf-8") for d in ("definition", "StaticResources") for p in (REPORT / d).rglob("*.json")}
    assert set(new) == set(old)
    assert [k for k in new if new[k] != old[k]] == []


def test_only_native_visuals():
    assert {v["visual"]["visualType"] for v in VIS.values()} <= NATIVE
    assert "publicCustomVisuals" not in (DEF / "report.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("page,kinds", [
    ("scorecard", ["card"]), ("trajectory", ["lineChart", "columnChart"]), ("seasonality", ["pivotTable", "columnChart"]),
    ("corridors", ["azureMap", "hundredPercentStackedColumnChart", "decompositionTreeVisual", "lineChart", "slicer"]),
    ("sensitivity", ["scatterChart", "slicer", "columnChart"]), ("peers", ["lineChart", "barChart", "slicer"]),
    ("outlook", ["lineChart", "slicer"]), ("ehi", ["lineChart", "columnChart", "barChart"]), ("forecast", ["lineChart", "slicer"])])
def test_pages_have_the_visuals_of_the_spec(page, kinds):
    assert all(of(page, k) for k in kinds)


# ---------------------------------------------------------------------------------------------- quality rules
def test_alt_text_on_every_visual():
    for k, v in VIS.items():
        alt = literal(v["visual"]["visualContainerObjects"]["general"][0]["properties"], "altText")
        assert alt and len(alt) > 6, k


@pytest.mark.parametrize("page", MAIN)
def test_frame_on_every_page(page):
    names = {n for p, n in VIS if p == page}
    assert {"rail", "nav", "header", "source"} <= names
    txt = json.dumps(VIS[(page, "source")], ensure_ascii=False)
    assert "Source: " in txt


def test_visuals_stay_on_the_canvas_and_do_not_overlap():
    for n in ORDER:
        boxes = []
        for (p, name), v in VIS.items():
            if p != n:
                continue
            b = v["position"]
            assert b["x"] >= 0 and b["y"] >= 0 and b["x"] + b["width"] <= PAGE[n]["width"] + 0.5 and b["y"] + b["height"] <= PAGE[n]["height"] + 0.5, (n, name)
            if b["z"] == 1000:
                boxes.append((name, b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"]))
        for i, a in enumerate(boxes):
            for c in boxes[i + 1:]:
                assert a[3] <= c[1] + 0.5 or c[3] <= a[1] + 0.5 or a[4] <= c[2] + 0.5 or c[4] <= a[2] + 0.5, (n, a[0], c[0])


def test_every_chart_has_title_and_value_axis_title():
    for k, v in VIS.items():
        if v["visual"]["visualType"] not in CHARTS:
            continue
        t = v["visual"]["visualContainerObjects"]["title"][0]["properties"]
        assert literal(t, "show") == "true" and "text" in t, k
        ax = v["visual"]["objects"]["valueAxis"][0]["properties"]
        assert literal(ax, "showAxisTitle") == "true", k
        dynamic = [d["Measure"]["Property"] for d in walk(ax["titleText"]) if "Measure" in d]               # a fixed text or an existing measure
        assert (dynamic and set(dynamic) <= {m["name"] for m in measures()}) or (not dynamic and literal(ax, "titleText")), k


def test_time_series_have_event_annotations():
    need = [("home", "trend"), ("trajectory", "pct_gdp"), ("trajectory", "rolling"), ("sensitivity", "rolling"), ("outlook", "lines"),
            ("ehi", "ehi"), ("ehi", "dev"), ("forecast", "fan"), ("drill", "monthly")]
    assert all(VIS[k]["visual"]["objects"].get("xAxisReferenceLine") for k in need)


# ---------------------------------------------------------------------------------------------- fields, filters, colours
def test_fields_and_measures_exist():
    cols = {t: set(pd.read_parquet(PROCESSED / f"{t}.parquet").columns) for t in TABLES} | {LAG_TABLE: {"Lag (months)"}}
    names = {x["name"] for x in measures()}
    for k, v in list(VIS.items()) + list(PAGE.items()) + list(BOOK.items()):
        for d in walk(v):
            if "Measure" in d:
                assert d["Measure"]["Property"] in names, (k, d["Measure"]["Property"])
            if "Column" in d and "Entity" in d["Column"]["Expression"]["SourceRef"]:
                assert d["Column"]["Property"] in cols[d["Column"]["Expression"]["SourceRef"]["Entity"]], (k, d["Column"]["Property"])


def test_filter_values_exist_in_the_data():
    """A slicer default or visual filter on a value that does not exist would silently show an empty chart."""
    n = 0
    for k, v in VIS.items():
        for d in walk(v):
            if "From" not in d or "Where" not in d:
                continue
            ent = d["From"][0]["Entity"]
            for c in (w["Condition"] for w in d["Where"]):
                if "In" not in c or ent == LAG_TABLE:
                    continue
                col = c["In"]["Expressions"][0]["Column"]["Property"]
                have = {str(x).lower() for x in pd.read_parquet(PROCESSED / f"{ent}.parquet")[col]}
                for (val,) in c["In"]["Values"]:
                    s = re.sub(r"L$", "", val["Literal"]["Value"]).strip("'").replace("''", "'").lower()
                    assert s in have, (k, ent, col, s)
                    n += 1
    assert n > 50


def test_filter_names_unique_across_the_report():
    names = [f["name"] for o in list(VIS.values()) + list(PAGE.values()) for f in o.get("filterConfig", {}).get("filters", [])]
    assert len(names) == len(set(names))


def test_active_flag_only_on_drillable_roles():
    """Regression: `active` inside a table hides all columns without the flag."""
    for k, v in VIS.items():
        for role, r in v["visual"].get("query", {}).get("queryState", {}).items():
            if role not in {"Category", "Rows", "Columns", "ExplainBy"}:
                assert not any("active" in p for p in r["projections"]), (k, role)


def test_theme_and_colours_come_from_style():
    t = J(REPORT / "StaticResources" / "RegisteredResources" / f"{BR.THEME}.json")
    assert t == json.loads(json.dumps(BR.theme())) and t["dataColors"][0] == style.PAKISTAN
    allowed = {h.lower() for h in [*style.COUNTRY_COLORS.values(), *style.CORRIDOR_COLORS.values(), *style.SEQ_BLUE, *style.DIVERGING.values(),
                                   *style.INK.values(), style.OTHER_GREY, style.CONTEXT_GREY, style.FOCUS_PEER, "#ffffff"]}
    used = {h.lower() for v in VIS.values() for h in re.findall(r"#[0-9a-fA-F]{6}", json.dumps(v))}
    assert used <= allowed, used - allowed


def test_pakistan_is_blue_wherever_it_is_a_series():
    for k, v in VIS.items():
        for o in v["visual"].get("objects", {}).get("dataPoint", []):
            s = json.dumps(o.get("selector", {}))
            if "'Pakistan'" in s or "'PAK'" in s or "Measures.Pakistan" in s:
                assert style.PAKISTAN in json.dumps(o["properties"]), k


# ---------------------------------------------------------------------------------------------- navigation
def test_bookmarks_story_mode_and_resets():
    m = J(DEF / "bookmarks" / "bookmarks.json")["items"]
    story = next(i for i in m if i["name"] == "story")
    assert len(story["children"]) == 7 and story["displayName"] == "Story mode"           # one per research question Q1–Q7
    listed = set(story["children"]) | {i["name"] for i in m if "children" not in i}
    assert listed == set(BOOK)
    for n, b in BOOK.items():
        page = b["explorationState"]["activeSection"]
        assert page in ORDER
        targets = b["options"].get("targetVisualNames", [])
        assert all((page, t) in VIS and VIS[(page, t)]["visual"]["visualType"] == "slicer" for t in targets), n
        assert set(targets) == {x for (p, x), v in VIS.items() if p == page and v["visual"]["visualType"] == "slicer"}, n


def test_every_slicer_page_has_a_reset_button():
    for p in {p for (p, _), v in VIS.items() if v["visual"]["visualType"] == "slicer"}:
        link = VIS[(p, "reset")]["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]
        assert literal(link, "type") == "'Bookmark'" and literal(link, "bookmark").strip("'") in BOOK


def test_drill_through_page():
    d = PAGE["drill"]
    b = d["pageBinding"]
    assert d["type"] == "Drillthrough" and b["acceptsFilterContext"] == "None"            # slicers must not cut the history
    f = {x["name"]: x["field"]["Column"] for x in d["filterConfig"]["filters"]}
    assert {p["boundFilter"] for p in b["parameters"]} == set(f)
    target = {(c["Expression"]["SourceRef"]["Entity"], c["Property"]) for c in f.values()}
    assert target == {("dim_corridor", "corridor"), ("dim_country", "country"), ("dim_metric", "metric_name")}
    offered = {(x["Column"]["Expression"]["SourceRef"]["Entity"], x["Column"]["Property"]) for (p, _), v in VIS.items() if p != "drill"
               and v["visual"]["visualType"] != "slicer" for r in v["visual"].get("query", {}).get("queryState", {}).values()
               for x in (q["field"] for q in r["projections"]) if "Column" in x}
    assert target <= offered                                                             # every drill field is clickable somewhere


def test_tooltip_pages_are_used():
    used = {s.strip("'") for v in VIS.values() for d in v["visual"]["visualContainerObjects"].get("visualTooltip", []) if (s := literal(d["properties"], "section"))}
    assert used == {"tt_month", "tt_kpi"} and all(PAGE[u]["type"] == "Tooltip" for u in used)


def test_interactions_refer_to_existing_visuals():
    for n in ORDER:
        for i in PAGE[n].get("visualInteractions", []):
            assert (n, i["source"]) in VIS and (n, i["target"]) in VIS, (n, i)


# ---------------------------------------------------------------------------------------------- outputs
def test_schemas_valid_when_cached():
    from src.validate_pbir import CACHE, validate
    if not CACHE.exists():
        pytest.skip("schema cache missing: run python -m src.validate_pbir once (needs internet)")
    assert validate() == []


def test_screenshots_and_pdf_saved():
    shots = sorted(p.name for p in (DOCS / "screenshots").glob("pbi_*.png"))
    assert len(shots) == len([p for p in PAGES if not p.__name__.startswith("page_tt")]) == 12
    need(PBI / "DS360_Remittances_report.pdf")
    assert (PBI / "DS360_Remittances_report.pdf").stat().st_size > 500_000


def test_no_registration_numbers_in_the_report():
    """Pictures of the pages are public (README, web gallery), and a text search cannot find numbers inside a picture."""
    import re
    for k, v in VIS.items():
        assert not re.search(r"2428\d\d", str(v)), k
