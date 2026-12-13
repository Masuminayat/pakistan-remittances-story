"""Phase 7: the web story. Text comes from results.json, JSON equals the processed tables, and the page works in a browser."""
import functools
import http.server
import json
import os
import re
import threading

import numpy as np
import pandas as pd
import pytest

from src import build_web as W
from src import style
from src.common import PEERS
from src.paths import DOCS, PROCESSED, RESULTS_JSON, WEB, WEB_DATA

TEMPLATE = W.TEMPLATE.read_text(encoding="utf-8")
HTML = (WEB / "index.html").read_text(encoding="utf-8")
RES = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
CHARTS = ["trend", "gdpshare", "flow", "shares", "heat", "eidfx", "scatter", "lags", "rolling", "bubble", "radar", "weo", "ehi",
          "dev", "loadings", "fc"]


def val(section, key):
    return RES[section][key]["value"]


def web(name) -> pd.DataFrame:
    return pd.DataFrame(json.loads((WEB_DATA / f"{name}.json").read_text(encoding="utf-8"))["data"])


def table(name) -> pd.DataFrame:
    return pd.read_parquet(PROCESSED / f"{name}.parquet")


# --------------------------------------------------------------------------------------------------- text and files
def test_page_is_the_rendered_template():
    res = dict(RES, derived=W.derived(RES))
    assert HTML == W.render(TEMPLATE, res)
    assert "{{" not in HTML
    assert W.css_variables() in (WEB / "css" / "palette.css").read_text(encoding="utf-8")


def test_unknown_placeholder_stops_the_build():
    with pytest.raises(KeyError):
        W.render("{{q1.no_such_key|f1}}", RES)
    with pytest.raises(ValueError):
        W.render("{{ broken }}", RES)


def test_no_result_is_typed_into_the_template():
    text = re.sub(r"<head>.*?</head>", " ", TEMPLATE, flags=re.S)
    text = re.sub(r"\{\{.*?\}\}", " ", text)
    text = re.sub(r"<[^>]+>", " ", text).replace("&nbsp;", " ")
    assert not re.findall(r"\d+\.\d+", text)                                    # no decimals
    assert set(re.findall(r"(\d+)\s?%", text)) <= {"5", "80", "95"}             # only significance and interval levels
    assert not re.findall(r"\d+ (?:billion|million|times)", text)


def test_the_words_still_fit_the_numbers():
    """The sentences say rose, fell, more, less: each direction is checked against results.json."""
    assert val("q1", "roll12_covid_growth_pct") > 0 > val("q1", "roll12_fx_drop_pct")
    assert val("q1", "wb_remit_gdp_latest_pct") > val("q1", "wb_remit_gdp_2000_pct")
    assert val("q2", "gcc_share_latest_pct") < val("q2", "gcc_share_base_pct")
    assert val("q2", "gcc_share_latest_pct") > 50                                                # "the Gulf still leads"
    assert val("q2", "europe_share_change_pp") > 0
    assert [val("q2", f"rank{i}_corridor") for i in (1, 2, 3)] == ["Saudi Arabia", "UAE", "UK"]
    assert val("q3", "pre_fitr_effect_low_pct") > 0 > val("q3", "post_fitr_effect_high_pct")
    assert val("q3", "pre_adha_effect_low_pct") > 0 > val("q3", "post_adha_effect_high_pct")
    assert val("q4", "fx_r_lag0") < 0 and val("q4", "fx_p_hac_lag0") < 0.05
    for window in ("main", "wide", "short"):                                                     # "lower than the model expects", in every window
        assert val("q4", f"gap_{window}_avg_high") < 0 and val("q4", f"gap_{window}_avg_p") < 0.001
    assert val("q4", "fx_p_lag0_pre2020") > 0.05                                                  # "too weak to separate from chance"
    y = val("q5", "latest_year")
    pak = val("q5", f"remit_gdp_pak_{y}")
    assert max(val("q5", f"remit_gdp_ind_{y}"), val("q5", f"remit_gdp_bgd_{y}")) < pak < val("q5", f"remit_gdp_npl_{y}")
    assert val("q6", "growth_avg2026_31_pak") < val("q6", "growth_avg2026_31_peer_composite")
    assert val("forecast", "preferred_model") == "SARIMA"
    assert val("forecast", "sarima_mape_pct") < val("forecast", "prophet_mape_pct") < val("forecast", "seasonal_naive_mape_pct")   # "SARIMA did best"
    assert val("forecast", "sarima_mape_pct") < val("forecast", "ets_mape_pct")
    assert val("forecast", "sarima_rolling_mape_pct") > val("forecast", "sarima_mape_pct")                  # "older periods were harder"
    assert min(val("forecast", f"{m}_band_factor{b}") for m in ("sarima", "prophet") for b in (80, 95)) > 1  # "we widened the bands"
    anchors = val("q7", "ehi_anchor_loadings")                                                             # "more growth and more reserves raise the index"
    assert all((anchors[c] > 0) == (c in ("NY.GDP.MKTP.KD.ZG", "FI.RES.TOTL.MO")) for c in anchors) and len(anchors) == 6
    assert val("q7", "ehi_loading_remit_gdp") < -0.1 and val("q7", "dev_years_up") >= 20


def test_loadings_title_and_colours_fit_the_bars():
    """Web and dashboard say: debt and unemployment pull the index down, investment and saving push it up."""
    d = web("pca_loadings").set_index("indicator_code").loading
    debt = [c for c in d.index if c.startswith("DT.")]
    assert len(debt) >= 2 and (d[debt] < 0).all() and d["SL.UEM.TOTL.ZS"] < 0 < min(d["NE.GDI.FPRV.ZS"], d["NY.GDS.TOTL.ZS"])
    c = json.loads((WEB_DATA / "meta.json").read_text(encoding="utf-8"))["loading_colors"]
    assert c["up"] != c["down"]


def test_radar_title_holds_in_both_periods():
    r = web("radar")
    s = r[r.iso3 == "PAK"].score
    assert len(s) == 12 and s.gt(0).all() and s.lt(100).all()


def test_every_figure_has_title_source_text_alternative_and_table():
    figures = re.findall(r"<figure>.*?</figure>", HTML, flags=re.S)
    plots = [f for f in figures if 'class="plot' in f or 'id="radar"' in f]
    assert len(plots) == len(CHARTS)
    for f in plots:
        assert re.search(r"<h3[^>]*>.+?</h3>", f) and "Source" in f and 'class="data"' in f
        assert 'id="radar"' in f or re.search(r'role="img" aria-label=".{40,}?"', f), f[:200]


def test_seven_questions_team_and_sources_are_on_the_page():
    for i in range(1, 8):
        assert f"Question {i}:" in HTML
    for word in ("Zaheem Sajid", "Masum Abbas", "Asfaar Maham Ghazi", "Dr. Faiza Qamar", "State Bank of Pakistan", "World Bank",
                 "International Monetary Fund", "Our World in Data"):
        assert word in HTML
    assert "@" not in re.sub(r"<head>.*?</head>", "", HTML, flags=re.S)                          # no e-mail addresses


def test_library_is_pinned_and_checked():
    tag = re.search(r'<script[^>]+cdn\.plot\.ly[^>]+>', HTML).group(0)
    assert re.search(r"plotly-\d+\.\d+\.\d+\.min\.js", tag) and 'integrity="sha384-' in tag


def test_javascript_uses_the_shared_palette():
    js = "".join(p.read_text(encoding="utf-8") for p in (WEB / "js").glob("*.js"))
    assert style.PAKISTAN not in js                     # Pakistan's blue comes from palette.css and meta.json only
    meta = json.loads((WEB_DATA / "meta.json").read_text(encoding="utf-8"))
    assert meta["country_colors"]["PAK"] == style.PAKISTAN


def test_dashboard_pictures_exist():
    js = (WEB / "js" / "story.js").read_text(encoding="utf-8")
    names = re.findall(r'\["(\d\d_[a-z_]+)"', js)
    assert names == sorted(p.stem[4:] for p in (DOCS / "screenshots").glob("pbi_*.png")) and len(names) == 6       # 5 pages + drill-through
    assert {p.stem[4:] for p in (WEB / "img").glob("pbi_*.webp")} == set(names)                                    # no pictures of old pages
    for n in names:
        assert (WEB / "img" / f"pbi_{n}.webp").stat().st_size > 10_000


# --------------------------------------------------------------------------------------------------- JSON = tables
def test_bubble_equals_the_macro_table():
    b = web("bubble").set_index(["iso3", "year"])
    m = table("fact_macro_annual").pivot_table(index=["iso3", "year"], columns="indicator_code", values="value").loc[b.index]
    assert len(b) == len(PEERS) * 26
    assert np.allclose(b.remit_usd_bn, m["BX.TRF.PWKR.CD.DT"] / 1e9, atol=1e-3)
    assert np.allclose(b.remit_gdp_pct, m["BX.TRF.PWKR.DT.GD.ZS"], atol=1e-3)
    assert np.allclose(b.gdppc_ppp_const2021, m["OWID.GDPPC_PPP_2021"], atol=1e-2)


def test_radar_scores_and_direction():
    r = web("radar")
    assert len(r) == 2 * 6 * 6
    for (_, metric), g in r.groupby(["period", "metric"]):
        assert g.score.min() == 0 and g.score.max() == 100
        better = g.value if g.higher_is_better.iloc[0] else -g.value
        expected = (better - better.min()) / (better.max() - better.min()) * 100
        assert np.allclose(g.score, expected, atol=0.05), metric
    y = val("q5", "latest_year")
    for metric, key in (("CPI inflation, %", "inflation"), ("Exchange-rate index (up = weaker)", "fx_idx")):
        got = r[(r.period == str(y)) & (r.metric == metric) & (r.iso3 == "PAK")].value.iloc[0]
        assert got == pytest.approx(val("q5", f"{key}_pak_{y}"), abs=0.01)


def test_flow_map_equals_the_fiscal_year_table():
    f, t = web("flow_map"), table("fact_remit_fy").set_index(["fy_end_year", "corridor"]).value_usd_mn
    assert np.allclose(f.value_usd_mn, t.loc[list(zip(f.fy_end_year, f.corridor))], atol=1e-3)
    assert f[["lat", "lon"]].notna().all().all()


@pytest.mark.parametrize("name,source,columns", [
    ("lag_correlation", "analysis_lag_correlation", ["r", "p_hac"]),
    ("eid_effects", "analysis_eid_effects", ["effect_pct", "effect_low_pct", "effect_high_pct"])])
def test_analysis_files_show_the_main_specification(name, source, columns):
    j, t = web(name), table(source).query("is_main_spec")
    assert len(j) == len(t)
    assert np.allclose(j[columns].astype(float), t[columns].astype(float), atol=1e-4)


def test_forecast_file_adds_up_to_the_published_totals():
    f = web("forecast").assign(month=lambda d: pd.to_datetime(d.month))
    for model in ("SARIMA", "Prophet"):
        s = f[(f.run == "forecast") & (f.model == model) & (f.month >= "2027-07-01") & (f.month <= "2028-06-01")].yhat_usd_mn
        assert len(s) == 12 and s.sum() == pytest.approx(val("forecast", f"{model.lower()}_fy2028_usd_mn"), abs=0.01)


# --------------------------------------------------------------------------------------------------- browser
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        """Keep the test output clean."""


@pytest.fixture(scope="module")
def site():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(WEB)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        for channel in ("chrome", "msedge", None):
            try:
                b = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
            except api.Error:
                continue
            yield b
            b.close()
            return
        if os.environ.get("CI"):
            pytest.fail("CI must have a browser for the web tests")
        pytest.skip("no Chrome, Edge or Chromium on this computer")


def open_page(browser, site, width, height=860):
    """Open the story, scroll to the end so that every chart is drawn, and collect problems."""
    page = browser.new_page(viewport={"width": width, "height": height})
    page.problems = []
    page.on("console", lambda m: page.problems.append(m.text) if m.type in ("error", "warning") else None)
    page.on("pageerror", lambda e: page.problems.append(str(e)))
    page.on("response", lambda r: page.problems.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    page.on("requestfailed", lambda r: page.problems.append(f"failed {r.url}"))
    page.goto(site)
    page.wait_for_selector("html[data-ready]", state="attached")
    for y in range(0, page.evaluate("document.body.scrollHeight"), 450):
        page.evaluate(f"scrollTo({{top: {y}, behavior: 'instant'}})")
        page.wait_for_timeout(60)
    page.wait_for_function("document.querySelectorAll('.js-plotly-plot').length >= 21")
    page.wait_for_timeout(600)
    return page


@pytest.fixture(scope="module")
def desktop(browser, site):
    page = open_page(browser, site, 1366)
    yield page
    page.close()


def test_no_console_errors_and_every_chart_has_marks(desktop):
    assert desktop.problems == []
    assert desktop.locator("#load-error").is_hidden()
    empty = desktop.evaluate("[...document.querySelectorAll('.js-plotly-plot')].filter(p => !p.data.some(t => (t.x || t.r || t.lon || []).length)).map(p => p.id)")
    assert empty == []


def test_every_json_file_loads_over_http(desktop, site):
    for f in sorted(WEB_DATA.glob("*.json")):
        r = desktop.request.get(f"{site}data/{f.name}")
        assert r.status == 200 and r.json(), f.name


def step(page, chart, i):
    """Scroll one story step into the middle and wait for its chart."""
    page.evaluate(f"document.querySelector('[data-chart={chart}] [data-step=\"{i}\"]').scrollIntoView({{block: 'center', behavior: 'instant'}})")
    page.wait_for_timeout(500)


def test_scrolling_changes_the_charts(desktop):
    step(desktop, "trend", 0)
    whole = desktop.evaluate("document.getElementById('trend').layout.xaxis.range[0]")
    step(desktop, "trend", 2)
    assert whole.startswith("2000") and desktop.evaluate("document.getElementById('trend').layout.xaxis.range[0]").startswith("2021")
    step(desktop, "flow", 0)
    assert desktop.inner_text("#flow-label") == "FY2000-01"
    step(desktop, "flow", 2)
    assert desktop.inner_text("#flow-label") == val("q2", "latest_fy_label")
    assert f"US$ {val('q2', 'rank1_usd_mn') / 1000:.1f} billion" in desktop.inner_text("#flow-title")


def test_scatter_correlations_equal_the_notebook(desktop):
    step(desktop, "scatter", 0)
    assert float(desktop.get_attribute("#scatter", "data-r")) == pytest.approx(val("q4", "fx_r_lag0"), abs=1e-4)
    step(desktop, "scatter", 2)
    assert float(desktop.get_attribute("#scatter", "data-r")) == pytest.approx(val("q4", "fx_r_lag0_pre2020"), abs=1e-4)


def test_play_buttons_and_sliders(desktop):
    desktop.locator("#bubble-year").evaluate("e => { e.value = 0; e.dispatchEvent(new Event('input')); }")
    assert desktop.inner_text("#bubble-label") == "2000"
    desktop.click("#bubble-play")
    desktop.wait_for_function("+document.getElementById('bubble-label').textContent >= 2002")
    desktop.click("#bubble-play")
    assert desktop.inner_text("#bubble-play") == "Play"
    stopped = desktop.inner_text("#bubble-label")
    desktop.wait_for_timeout(1000)
    assert desktop.inner_text("#bubble-label") == stopped
    desktop.locator("#bubble-year").evaluate("e => { e.value = e.max; e.dispatchEvent(new Event('input')); }")
    assert f"{val('q5', 'remit_gdp_pak_2025'):.1f}% of Pakistan's GDP" in desktop.inner_text("#bubble-title")


def test_choices_change_charts_and_titles(desktop):
    desktop.select_option("#outlook-metric", "PCPIPCH")
    assert f"Pakistan averages {val('q6', 'inflation_avg2026_31_pak'):.1f}%" in desktop.inner_text("#outlook-title")
    desktop.select_option("#outlook-metric", "NGDP_RPCH")
    assert float(desktop.get_attribute("#weo", "data-avg")) == pytest.approx(val("q6", "growth_avg2026_31_pak"), abs=1e-3)
    heading = desktop.inner_text("#outlook h2")                        # text and chart must show the same rounded number
    assert re.search(r"averages ([\d.]+)%", desktop.inner_text("#outlook-title")).group(1) == re.search(r"by ([\d.]+)%", heading).group(1)
    desktop.select_option("#lag-driver", "CPI inflation")
    assert "significant at none of 7 lags" in desktop.inner_text("#lag-title")
    desktop.select_option("#lag-driver", "PKR depreciation")
    before = desktop.evaluate("JSON.stringify(document.getElementById('radar-PAK').data[0].r)")
    desktop.select_option("#radar-period", index=1)
    assert desktop.evaluate("JSON.stringify(document.getElementById('radar-PAK').data[0].r)") != before
    desktop.select_option("#radar-period", index=0)
    desktop.click("button[data-model=Prophet]")
    assert f"Prophet expects US$ {val('forecast', 'prophet_fy2027_usd_mn') / 1000:.1f} billion" in desktop.inner_text("#fc-title")
    assert desktop.get_attribute("button[data-model=Prophet]", "aria-pressed") == "true"
    desktop.click("button[data-model=SARIMA]")


def test_every_table_opens_with_rows(desktop):
    n = desktop.locator("details.data").count()
    assert n == len(CHARTS)
    for i in range(n):
        d = desktop.locator("details.data").nth(i)
        d.locator("summary").click()
        d.locator("tbody tr").first.wait_for()                       # the toggle event arrives just after the click
        assert d.locator("tbody tr").count() >= 4
        assert "undefined" not in d.inner_text() and "NaN" not in d.inner_text()
        d.locator("summary").click()


def test_gallery_shows_all_pages(desktop):
    buttons = desktop.locator(".thumbs button")
    assert buttons.count() == 6
    buttons.nth(4).click()
    desktop.wait_for_function("(i => i.src.includes('05_health_forecast') && i.complete && i.naturalWidth > 1000)(document.getElementById('shot'))")
    assert "Health index & forecast" in desktop.get_attribute("#shot", "alt")


@pytest.mark.parametrize("width", [390, 320])
def test_narrow_screens(browser, site, width):
    page = open_page(browser, site, width, 780)
    assert page.problems == []
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    wide = page.evaluate("[...document.querySelectorAll('.plot, figure, button, select')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.id || e.className)")
    assert wide == []
    page.close()


def test_accessibility_rules(desktop):
    """axe-core, WCAG 2.1 A and AA."""
    desktop.add_script_tag(url="https://cdn.jsdelivr.net/npm/axe-core@4.10.2/axe.min.js")
    found = desktop.evaluate("axe.run(document, {runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']}).then(r => r.violations.map(v => v.id + ': ' + v.nodes.slice(0, 3).map(n => n.target.join(' ')).join(' | ')))")
    assert found == []


def test_failed_data_shows_a_message(browser, site):
    page = browser.new_page()
    page.route("**/data/meta.json", lambda r: r.abort())
    page.goto(site)
    page.wait_for_selector("#load-error:not([hidden])")
    assert "could not be loaded" in page.inner_text("#load-error")
    assert "billion" in page.inner_text("h1")                              # the text is complete without the data files
    page.close()
