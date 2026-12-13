"""Phase 6 tests: the generated PBIR report (offline; the visual check in Desktop is done by hand)."""
import json
import re

import pandas as pd
import pytest

from src import build_report as BR
from src import style
from src.build_pbip import LAG_TABLE, PBI, REPORT
from src.data_dictionary import TABLES
from src.paths import DASHBOARD, PROCESSED, RESULTS_JSON, SCREENSHOTS
from tests.conftest import need
from src.pbi_measures import measures
from src.report_pages import CROSS_FILTER, PAGE_ORDER, PAGES, RAIL, X0, X1, Y0, Y1

DEF = REPORT / "definition"
J = lambda p: json.loads(p.read_text(encoding="utf-8"))
ORDER = J(DEF / "pages" / "pages.json")["pageOrder"]
PAGE = {n: J(DEF / "pages" / n / "page.json") for n in ORDER}
ALL = {(n, p.parent.name): J(p) for n in ORDER for p in sorted((DEF / "pages" / n / "visuals").glob("*/visual.json"))}
VIS = {k: v for k, v in ALL.items() if "visual" in v}                                     # everything that is drawn
GROUPS = {k: v for k, v in ALL.items() if "visualGroup" in v}                             # the info panel of each page
SPEC = {p["name"]: p for p in (f() for f in PAGES)}                                       # the generator's page dicts (cards, tiles)
BOOK = {p.name.split(".")[0]: J(p) for p in (DEF / "bookmarks").glob("*.bookmark.json")}
MAIN = [n for n in ORDER if not n.startswith("tt_")]
NATIVE = {"actionButton", "azureMap", "barChart", "cardVisual", "clusteredBarChart", "clusteredColumnChart", "columnChart", "decompositionTreeVisual", "hundredPercentStackedColumnChart",
          "lineChart", "pageNavigator", "pivotTable", "scatterChart", "shape", "slicer", "tableEx", "textbox"}
CHARTS = {"barChart", "clusteredBarChart", "clusteredColumnChart", "columnChart", "hundredPercentStackedColumnChart", "lineChart", "scatterChart"}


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
def test_five_pages_plus_drill_through_and_tooltips_in_story_order():
    assert MAIN == ["overview", "corridors", "drivers", "outlook", "health", "drill"] and MAIN[:5] == PAGE_ORDER
    assert [PAGE[n]["displayName"] for n in PAGE_ORDER] == ["Overview", "Corridors & Eid", "Macro drivers", "South Asia & IMF outlook", "Health index & forecast"]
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
    ("overview", ["clusteredColumnChart", "barChart", "tableEx", "cardVisual", "shape", "slicer"]),
    ("corridors", ["azureMap", "hundredPercentStackedColumnChart", "lineChart", "pivotTable", "clusteredBarChart", "columnChart", "slicer"]),
    ("drivers", ["scatterChart", "columnChart", "lineChart", "cardVisual", "slicer"]), ("outlook", ["lineChart", "barChart", "tableEx", "slicer"]),
    ("health", ["lineChart", "barChart", "tableEx", "cardVisual", "slicer"]), ("drill", ["lineChart", "columnChart", "decompositionTreeVisual"])])
def test_pages_have_the_visuals_of_the_spec(page, kinds):
    assert all(of(page, k) for k in kinds)


def fields(page: str, name: str) -> set[str]:
    """Names of all measures and columns that one visual uses."""
    return {d[k]["Property"] for d in walk(VIS[(page, name)]) for k in ("Measure", "Column") if k in d}


@pytest.mark.parametrize("item,page,needs", [
    ("Q1", "overview", {"fy_total": {"Chosen FY Total (US$ bn)", "Other FY Total (US$ bn)", "fy_end_year"}, "hero": {"Latest FY Remittances (US$ bn)"}, "hero_chip": {"Growth Chip"}}),
    ("Q2", "corridors", {"map": {"Map Remittances (US$ mn)", "map_group"}, "shares": {"Corridor Remittances (US$ bn)", "chart_group"}, "hhi": {"HHI"}}),
    ("Q3", "corridors", {"heat": {"Heatmap Label", "month_short", "fy_label"}, "eid": {"Eid Effect %", "Eid Effect Low %", "Eid Effect High %"}, "profile": {"Deviation from Trend %"}}),
    ("Q4", "drivers", {"scatter": {"Lagged Driver (log pts)", "Remittance Growth (log pts)"}, "lagcorr": {"Lag Correlation r"}, "rolling": {"Rolling Correlation 36M"}, "lag": {"Lag (months)"}}),
    ("Q5", "outlook", {"multiples": {"Metric Value", "iso3"}, "ranked": {"Metric Value (peer year)", "country"}, "six": {"Pakistan Value (peer year)", "Peer Average (peer year)", "Rank (peer year)"}}),
    ("Q6", "outlook", {"growth": {"Pakistan Projection", "South Asia Composite Projection"}, "second": {"Pakistan Projection", "South Asia Composite Projection"}, "avg": {"WEO Avg 2026-31"}}),
    ("Q7", "health", {"ehi": {"Economic Health Index"}, "loadings": {"Loading", "short_name"}, "dev": {"Development Index"}}),
    ("forecast", "health", {"fan": {"Forecast", "Forecast Low 80", "Forecast High 80", "Forecast Low 95", "Forecast High 95"}, "accuracy": {"Model MAPE %", "Model Bias %", "Model Rolling MAPE %"}, "model": {"model"}}),
    ("scorecard", "overview", {"score": {"kpi_name", "KPI Display"}}),
    ("peer comparison", "overview", {"peers": {"Metric Value", "country"}}),
    ("drill-through", "drill", {"monthly": {"Corridor Remittances"}, "annual": {"Corridor Remittances (US$ bn)"}, "tree": {"region", "corridor", "fiscal_quarter"}, "country": {"Indicator or Default"}})])
def test_every_question_is_answered_on_a_page(item, page, needs):
    """The five pages still cover everything that the twelve pages showed: Q1-Q7, forecast, scorecard, peers and drill-through."""
    for name, want in needs.items():
        assert want <= fields(page, name), (item, name, want - fields(page, name))
    if item.startswith("Q"):
        assert f"{item}:" in json.dumps(VIS[(page, "header")], ensure_ascii=False)          # the question itself is written in the header


def test_scorecard_has_eight_lights_with_word_and_colour():
    ids = list(pd.read_parquet(PROCESSED / "dim_kpi.parquet").sort_values("sort_order").kpi_id)
    assert len(ids) == 8
    for k in ids:
        assert {"KPI Status Label", "KPI Colour", "KPI Text Colour", "kpi_id"} <= fields("overview", f"s_{k}")
    top = [VIS[("overview", f"s_{k}")]["position"]["y"] for k in ids]
    assert top == sorted(top) and len({round(b - a, 3) for a, b in zip(top, top[1:])}) == 1            # same order and spacing as the table rows


# ---------------------------------------------------------------------------------------------- quality rules
def test_alt_text_on_every_visual():
    for k, v in VIS.items():
        alt = literal(v["visual"]["visualContainerObjects"]["general"][0]["properties"], "altText")
        assert alt and len(alt) > 6, k


@pytest.mark.parametrize("page", MAIN)
def test_frame_on_every_page(page):
    names = {n for p, n in VIS if p == page}
    assert {"brand", "nav", "header", "source", "team"} <= names
    txt = json.dumps(VIS[(page, "source")], ensure_ascii=False)
    assert "Source: " in txt
    if page in PAGE_ORDER:
        assert {"fy", "reset", "about"} <= names
    bg = PAGE[page]["objects"]["background"][0]["properties"]["image"]["image"]["url"]["expr"]["ResourcePackageItem"]["ItemName"]    # sidebar and cards
    assert bg == f"bg_{page}.png" and (REPORT / "StaticResources" / "RegisteredResources" / bg).exists()


def test_background_pictures_equal_the_generator(tmp_path):
    """The sidebar, cards and gold bars are drawn by code; the report registers every picture it uses and no other."""
    from PIL import Image, ImageChops
    from src.report_art import draw
    res = REPORT / "StaticResources" / "RegisteredResources"
    items = {i["name"] for p in J(DEF / "report.json")["resourcePackages"] for i in p["items"] if i["type"] == "Image"}
    assert items == {f"bg_{n}.png" for n in MAIN} == {p.name for p in res.glob("*.png")}
    for n in MAIN:
        draw(SPEC[n], PAGE_ORDER, tmp_path / f"{n}.png")
        a, b = Image.open(tmp_path / f"{n}.png").convert("RGB"), Image.open(res / f"bg_{n}.png").convert("RGB")
        assert a.size == b.size == (2 * PAGE[n]["width"], 2 * PAGE[n]["height"])
        assert max(hi for _, hi in ImageChops.difference(a, b).getextrema()) <= 2, n           # the same pixels (tiny tolerance for the drawing library)


def test_visuals_lie_inside_their_white_card():
    """The cards are in the picture, so nothing else would stop a visual from hanging over an edge."""
    for n in MAIN:
        cards = SPEC[n]["cards"]
        for i, a in enumerate(cards):
            assert a[0] >= X0 and a[1] >= Y0 and a[0] + a[2] <= X1 + 0.5 and a[1] + a[3] <= Y1 + 0.5, (n, a)
            for c in cards[i + 1:]:
                assert a[0] + a[2] <= c[0] or c[0] + c[2] <= a[0] or a[1] + a[3] <= c[1] or c[1] + c[3] <= a[1], (n, a, c)
        for (p, name), v in VIS.items():
            b = v["position"]
            if p != n or "parentGroupName" in v or b["x"] < RAIL or not Y0 <= b["y"] < Y1 - 1:
                continue
            assert any(b["x"] >= x and b["y"] >= y and b["x"] + b["width"] <= x + w + 0.5 and b["y"] + b["height"] <= y + h + 0.5 for x, y, w, h in cards), (n, name)


def test_visuals_stay_on_the_canvas_and_do_not_overlap():
    for n in ORDER:
        boxes = []
        for (p, name), v in VIS.items():
            if p != n:
                continue
            b = dict(v["position"])
            panel = v.get("parentGroupName")                                             # members of the info panel: positions relative to the panel
            if panel:
                g = GROUPS[(n, panel)]["position"]
                assert b["x"] + b["width"] <= g["width"] + 0.5 and b["y"] + b["height"] <= g["height"] + 0.5, (n, name)
                b["x"], b["y"] = b["x"] + g["x"], b["y"] + g["y"]
            assert b["x"] >= 0 and b["y"] >= 0 and b["x"] + b["width"] <= PAGE[n]["width"] + 0.5 and b["y"] + b["height"] <= PAGE[n]["height"] + 0.5, (n, name)
            if name not in {"info_back"}:
                boxes.append((panel, name, b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"]))
        for i, a in enumerate(boxes):
            for c in boxes[i + 1:]:
                if a[0] == c[0]:                                                         # the open panel covers the page, as it should
                    assert a[4] <= c[2] + 0.5 or c[4] <= a[2] + 0.5 or a[5] <= c[3] + 0.5 or c[5] <= a[3] + 0.5, (n, a[1], c[1])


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
    need = [("drivers", "context"), ("drivers", "rolling"), ("outlook", "growth"), ("outlook", "second"), ("health", "ehi"), ("health", "dev"),
            ("health", "fan"), ("drill", "monthly")]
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
    allowed = {h.lower() for h in [*style.CHROME.values(), *style.COUNTRY_COLORS.values(), *style.CORRIDOR_COLORS.values(), *style.SEQ_BLUE, *style.DIVERGING.values(),
                                   *style.INK.values(), style.OTHER_GREY, style.CONTEXT_GREY, style.HIGHLIGHT, "#ffffff"]}
    used = {h.lower() for v in VIS.values() for h in re.findall(r"#[0-9a-fA-F]{6}", json.dumps(v))}
    assert used <= allowed, used - allowed


def test_green_and_gold_never_carry_data():
    """The sidebar colours are decoration. If a chart used them, a reader would look for their meaning."""
    chrome = {style.CHROME[k].lower() for k in ("sidebar", "selected", "gold")}
    data = {h.lower() for h in [*style.COUNTRY_COLORS.values(), *style.CORRIDOR_COLORS.values(), *style.SEQ_BLUE, *style.DIVERGING.values(), style.OTHER_GREY, style.CONTEXT_GREY, style.HIGHLIGHT]}
    assert not chrome & (data | {h.lower() for h in BR.theme()["dataColors"]})
    for k, v in VIS.items():
        if v["visual"]["visualType"] in CHARTS | {"azureMap", "pivotTable", "decompositionTreeVisual"}:
            assert not chrome & {h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}", json.dumps(v["visual"].get("objects", {})))}, k


def test_peers_are_grey_and_named():
    """Regression: India was the orange of Saudi Arabia and Nepal the pink of the USA. Only Pakistan and the composite have a hue."""
    peers = {k: style.COUNTRY_COLORS[k] for k in ("IND", "BGD", "LKA", "NPL", "EGY")}
    assert len(set(peers.values())) == 1 and not set(peers.values()) & set(style.CORRIDOR_COLORS.values())
    neutral = lambda h: len({h[1:3], h[3:5], h[5:7]}) == 1
    assert all(neutral(h) for k, h in style.COUNTRY_COLORS.items() if k not in ("PAK", "PEER_COMPOSITE"))
    for k, v in VIS.items():
        for o in v["visual"].get("objects", {}).get("dataPoint", []):
            s = json.dumps(o.get("selector", {}))
            if "dim_country" in s and not any(x in s for x in ("'Pakistan'", "'PAK'", "PEER_COMPOSITE", "composite")):
                assert neutral(re.search(r"#[0-9a-fA-F]{6}", json.dumps(o["properties"])).group()), (k, s)
    assert all("Rows" in VIS[k]["visual"]["query"]["queryState"] for k in (("outlook", "multiples"), ("drill", "country")))      # one titled panel per country


def test_pakistan_is_blue_wherever_it_is_a_series():
    for k, v in VIS.items():
        for o in v["visual"].get("objects", {}).get("dataPoint", []):
            s = json.dumps(o.get("selector", {}))
            if "'Pakistan'" in s or "'PAK'" in s or "Measures.Pakistan" in s:
                assert style.PAKISTAN in json.dumps(o["properties"]), k


# ---------------------------------------------------------------------------------------------- navigation
def test_bookmarks_story_mode_resets_and_info_panel():
    m = J(DEF / "bookmarks" / "bookmarks.json")["items"]
    story = next(i for i in m if i["displayName"] == "Story mode")
    assert story["children"] == [f"bm_{p}" for p in PAGE_ORDER]                            # the five pages in reading order
    assert {c for i in m for c in i.get("children", [])} | {i["name"] for i in m if "children" not in i} == set(BOOK)
    assert set(BOOK) == {f"bm_{p}{x}" for p in PAGE_ORDER for x in ("", "_reset", "_info", "_info_close")}
    for n, b in BOOK.items():
        page = b["explorationState"]["activeSection"]
        assert page in ORDER and n.startswith(f"bm_{page}")
        targets = b["options"].get("targetVisualNames", [])
        if "_info" in n:
            members = {x for (q, x), v in VIS.items() if q == page and v.get("parentGroupName") == "info"}
            assert set(targets) == {"info"} | members, n                                   # opens or closes only the panel, the slicers stay
            hidden = b["explorationState"]["sections"][page]["visualContainerGroups"]["info"]["isHidden"]
            assert hidden is n.endswith("_close"), n
            continue
        assert all((page, t) in VIS and VIS[(page, t)]["visual"]["visualType"] == "slicer" for t in targets), n
        assert set(targets) == {x for (p, x), v in VIS.items() if p == page and v["visual"]["visualType"] == "slicer"}, n


def link(page: str, name: str) -> tuple:
    """Type and bookmark of a button."""
    p = VIS[(page, name)]["visual"]["visualContainerObjects"]["visualLink"][0]["properties"]
    return literal(p, "type"), (literal(p, "bookmark") or "").strip("'")


def test_every_slicer_page_has_a_reset_button():
    for p in {p for (p, _), v in VIS.items() if v["visual"]["visualType"] == "slicer"}:
        assert link(p, "reset") == ("'Bookmark'", f"bm_{p}_reset") and f"bm_{p}_reset" in BOOK


def test_info_panel_replaces_the_about_page():
    """Sources, methods, limits and team are one click away on every page, and the panel starts closed."""
    for p in PAGE_ORDER:
        assert GROUPS[(p, "info")]["isHidden"] is True
        assert link(p, "about") == ("'Bookmark'", f"bm_{p}_info") and link(p, "info_close") == ("'Bookmark'", f"bm_{p}_info_close")
        txt = {n: json.dumps(v, ensure_ascii=False) for (q, n), v in VIS.items() if q == p and v.get("parentGroupName") == "info"}
        for word in ("State Bank of Pakistan", "World Bank", "International Monetary Fund", "Our World in Data", "Natural Earth"):
            assert word in txt["info_sources"], word
        for word in ("star schema", "SARIMA", "Prophet", "principal component", "composite"):
            assert word in txt["info_methods"], word
        assert "hundi" in txt["info_limits"] and "do not prove" in txt["info_limits"]
        for word in ("Jihad bil Data", "Zaheem Sajid", "Masum Abbas", "Asfaar Maham Ghazi", "Dr. Faiza Qamar"):
            assert word in txt["info_team"], word
        assert "Data As Of" in txt["info_asof"]


def test_fiscal_year_slicer_is_shared_by_the_pages():
    for p in PAGE_ORDER:
        assert VIS[(p, "fy")]["visual"]["syncGroup"]["groupName"] == "fiscal_year" and "fy_label" in fields(p, "fy")


def test_drill_through_page():
    d = PAGE["drill"]
    b = d["pageBinding"]
    assert d["type"] == "Drillthrough" and b["acceptsFilterContext"] == "None"            # slicers must not cut the history
    f = {x["name"]: x["field"]["Column"] for x in d["filterConfig"]["filters"]}
    assert {p["boundFilter"] for p in b["parameters"]} == set(f)
    target = {(c["Expression"]["SourceRef"]["Entity"], c["Property"]) for c in f.values()}
    assert target == {("dim_corridor", "chart_group"), ("dim_country", "country"), ("dim_metric", "metric_name")}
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
        pairs = [(i["source"], i["target"]) for i in PAGE[n].get("visualInteractions", [])]
        assert len(pairs) == len(set(pairs)), n


def test_a_click_on_a_chart_cannot_change_a_fixed_number():
    """Regression: a click on Nepal turned the header number "% of GDP" (Pakistan) into Nepal's value."""
    for n in MAIN:
        off = {(i["source"], i["target"]) for i in PAGE[n].get("visualInteractions", []) if i["type"] == "NoFilter"}
        data = {name: v["visual"]["visualType"] for (p, name), v in VIS.items() if p == n and "parentGroupName" not in v and (v["visual"].get("query") or v["visual"]["visualType"] == "shape")}
        for s, kind in data.items():
            if kind in {"slicer", "shape", "cardVisual"}:
                continue
            on = {t for t in data if t != s and (s, t) not in off}
            assert on == {t for p, a, t in CROSS_FILTER if (p, a) == (n, s)}, (n, s, on)
    assert all(data_kind in CHARTS for p, _, t in CROSS_FILTER for data_kind in [VIS[(p, t)]["visual"]["visualType"]])


# ---------------------------------------------------------------------------------------------- outputs
def test_schemas_valid_when_cached():
    from src.validate_pbir import CACHE, validate
    if not CACHE.exists():
        pytest.skip("schema cache missing: run python -m src.validate_pbir once (needs internet)")
    assert validate() == []


def test_screenshots_and_pdf_saved():
    shots = sorted(p.name for p in SCREENSHOTS.glob("pbi_*.png"))
    assert shots == ["pbi_01_overview.png", "pbi_02_corridors_eid.png", "pbi_03_macro_drivers.png", "pbi_04_south_asia_outlook.png",
                     "pbi_05_health_forecast.png", "pbi_06_drill_through.png"] and len(shots) == len(MAIN)
    need(DASHBOARD / "DS360_Remittances_Dashboard.pdf")
    assert (DASHBOARD / "DS360_Remittances_Dashboard.pdf").stat().st_size > 500_000


def test_no_registration_numbers_in_the_report():
    """Pictures of the pages are public (README, web gallery), and a text search cannot find numbers inside a picture."""
    import re
    for k, v in VIS.items():
        assert not re.search(r"2428\d\d", str(v)), k


def test_the_words_on_the_pages_still_fit_the_numbers():
    """Directions and reasons that are written as text on the five pages (numbers are measures or come from results.json)."""
    res = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    v = lambda s, k: res[s][k]["value"]
    txt = json.dumps([VIS[k] for k in VIS], ensure_ascii=False)
    need_text = lambda s: s in txt or pytest.fail(f"text not found: {s}")
    need_text("the money comes from more places than before")
    assert v("q2", "europe_share_change_pp") > 0 > v("q2", "gulf_share_change_pp") and v("q2", "hhi_latest") < v("q2", "hhi_base") and v("q2", "top3_latest_pct") < v("q2", "top3_base_pct")
    need_text("Pakistan depends more on remittances than India or Bangladesh, and far less than Nepal")
    y = v("q5", "latest_year")
    g = {c: v("q5", f"remit_gdp_{c}_{y}") for c in ("pak", "ind", "bgd", "npl")}
    assert max(g["ind"], g["bgd"]) < g["pak"] < 0.5 * g["npl"]
    need_text("Remittances rise before Eid, and Eid comes about 11 days earlier each year")
    assert min(v("q3", "pre_fitr_effect_low_pct"), v("q3", "pre_adha_effect_low_pct")) > 0
    need_text("The rupee and prices moved most in the crisis of 2022–23")
    m = pd.read_parquet(PROCESSED / "fact_pk_monthly.parquet").set_index("month")
    m = m[m.index >= "2009-01-01"]
    assert all("2022-07" <= str(m[c].idxmax())[:7] <= "2023-12" for c in ("pkr_depr_yoy_pct", "cpi_yoy_pct"))
    need_text("Much of the link is one crisis")
    assert abs(v("q4", "fx_r_lag0_excl_2022_23")) < 0.6 * abs(v("q4", "fx_r_lag0")) and abs(v("q4", "fx_r_lag0_pre2020")) < 0.6 * abs(v("q4", "fx_r_lag0"))
    assert v("q4", "fx_p_lag0_pre2020") > 0.05 and v("q4", "rolling_r_min") < 0 < v("q4", "rolling_r_max")
    need_text("Official inflows were on average about")
    assert v("q4", "gap_main_avg") < 0
    need_text("Debt and unemployment pull the index down; investment and saving push it up")
    ld = pd.read_parquet(PROCESSED / "pca_loadings.parquet").query("component == 'PC1' and abs_rank <= 9")
    ld = ld.merge(pd.read_parquet(PROCESSED / "pca_features.parquet")[["indicator_code", "short_name"]], on="indicator_code")
    sign = lambda word: set((ld.loading[ld.short_name.str.contains(word, case=False)] > 0))
    assert sign("short-term debt") == sign("unemployment") == {False} and sign("savings") == sign("capital formation") == {True}
    need_text("so the next years are less certain than the last 24 months suggest")
    assert v("forecast", "sarima_rolling_mape_pct") > v("forecast", "sarima_mape_pct")
    need_text("the smallest error")
    assert v("forecast", "sarima_mape_pct") == min(v("forecast", f"{k}_mape_pct") for k in ("sarima", "ets", "prophet", "seasonal_naive"))
