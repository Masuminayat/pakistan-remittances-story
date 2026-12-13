"""Traffic-light KPIs of the Macroeconomic Scorecard (Power BI page 2, web story).

One rule for every KPI:  good     if good_min ≤ value ≤ good_max
                         warning  if warn_min ≤ value ≤ warn_max
                         critical otherwise            (a blank bound means "no limit on that side").

Bounds are either published benchmarks (constants below, each with its source) or computed from the project's own data
(peer values, Pakistan's own history). They are written to `data/processed/dim_kpi`, which Power BI reads, and
the resulting statuses go to `reports/results.json` (section "kpi") so the DAX measures can be reconciled.
A status is a screening signal against a stated benchmark, not a judgement on policy.
"""
from __future__ import annotations

import pandas as pd

from .common import SOUTH_ASIA_PEERS, write_table
from .paths import PROCESSED
from .results import R, save_section

# --- published benchmarks (assumptions with a source, never data) ------------------------------------------------
SBP_TARGET = (5.0, 7.0)            # SBP medium-term inflation target range, %
SBP_TOLERANCE_PP = 2.0             # project choice: amber within one range-width (2 pp) outside the target
IMF_EM_DEBT = (60.0, 70.0)         # IMF MAC DSA 2013: 60 = EM signal-approach level, 70 = EM benchmark, % of GDP
CURRENCY_CRASH_PCT = 25.0          # Frankel & Rose (1996): currency crash = depreciation of at least 25% in a year
HHI_BANDS = (1000.0, 1800.0)       # US DOJ/FTC Merger Guidelines 2023: >1,000 moderately, >1,800 highly concentrated

SRC = {
    "sbp": "SBP monetary policy statements 2026 (medium-term target 5–7%): https://www.sbp.org.pk",
    "imf": "IMF (2013) Staff Guidance Note for Public DSA in Market-Access Countries, Table 7 and Annex II: "
           "https://www.imf.org/external/np/pp/eng/2013/050913.pdf",
    "fr": "Frankel & Rose (1996) Currency crashes in emerging markets, Journal of International Economics 41",
    "doj": "US DOJ & FTC (2023) Merger Guidelines, Guideline 1 (HHI bands used as an analogy for corridor concentration)",
    "own": "Project calculation from the processed tables",
}
PEERS5 = SOUTH_ASIA_PEERS + ["EGY"]


# Metrics offered by the peer (page 7) and IMF outlook (page 8) slicers; directions as in notebook 05_q5_peers.
METRICS = [  # metric_id, name, indicator_code, dataset, unit, higher_is_better, decimals
    ("remit_gdp", "Remittances, % of GDP", "BX.TRF.PWKR.DT.GD.ZS", "World Bank / OWID", "% of GDP", True, 1),
    ("inflation", "CPI inflation, %", "FP.CPI.TOTL.ZG", "World Bank / OWID", "annual %", False, 1),
    ("gdppc_ppp", "GDP per capita, PPP", "OWID.GDPPC_PPP_2021", "World Bank / OWID", "constant 2021 int'l $", True, 0),
    ("extdebt_gdp", "External debt, % of GDP", "DERIVED.DEBT_GDP_PCT", "World Bank / OWID", "% of GDP", False, 1),
    ("growth", "Real GDP growth, %", "NY.GDP.MKTP.KD.ZG", "World Bank / OWID", "annual %", True, 1),
    ("fx_idx", "Exchange-rate index (up = weaker)", "PA.NUS.FCRF", "World Bank / OWID", "LCU per US$, 2000 = 100", False, 0),
    ("weo_growth", "Real GDP growth, % (IMF)", "WEO.NGDP_RPCH", "IMF WEO", "annual %", True, 1),
    ("weo_inflation", "CPI inflation, % (IMF)", "WEO.PCPIPCH", "IMF WEO", "annual %", False, 1),
    ("weo_debt", "Government debt, % of GDP", "WEO.GGXWDG_NGDP", "IMF WEO", "% of GDP", False, 1),
    ("weo_fiscal", "Fiscal balance, % of GDP", "WEO.GGXCNL_NGDP", "IMF WEO", "% of GDP", True, 1),
    ("weo_ca", "Current account, % of GDP", "WEO.BCA_NGDPD", "IMF WEO", "% of GDP", True, 1),
]


def build_metrics() -> pd.DataFrame:
    """Write dim_metric (slicer table; every code must exist in dim_indicator)."""
    d = pd.DataFrame(METRICS, columns=["metric_id", "metric_name", "indicator_code", "dataset", "unit",
                                       "higher_is_better", "decimals"])
    assert set(d.indicator_code) <= set(_p("dim_indicator").indicator_code)
    assert d.metric_name.is_unique                          # the slicer selects by name: a duplicate would be ambiguous
    d.insert(2, "sort_order", range(1, len(d) + 1))
    return write_table(d, "dim_metric", PROCESSED)


def _p(name: str) -> pd.DataFrame:
    return pd.read_parquet(PROCESSED / f"{name}.parquet")


WORDS = {"good": "On track", "warning": "Watch", "critical": "Alert"}   # the words shown on the lights


def status(v, good_min, good_max, warn_min, warn_max) -> str:
    """good / warning / critical from the bounds (NaN bound = unlimited)."""
    inside = lambda lo, hi: (pd.isna(lo) or v >= lo) and (pd.isna(hi) or v <= hi)
    return "good" if inside(good_min, good_max) else "warning" if inside(warn_min, warn_max) else "critical"


def build() -> pd.DataFrame:
    """Compute latest values, bounds and statuses; write dim_kpi and results.json['kpi']."""
    nan = float("nan")
    fy = _p("fact_remit_fy").query("corridor == 'Total' and is_complete_fy").set_index("fy_end_year").yoy_pct
    mac = _p("fact_macro_annual")
    weo = _p("fact_weo")
    pk = _p("fact_pk_monthly").set_index("month")
    con = _p("fact_remit_concentration_fy").query("is_complete_fy").set_index("fy_end_year").hhi
    lab = _p("dim_fy").set_index("fy_end_year").fy_label

    def wb(iso, code):
        return mac[(mac.iso3 == iso) & (mac.indicator_code == code)].set_index("year").value.dropna().sort_index()

    def act(ent, ind):
        d = weo[(weo.entity_id == ent) & (weo.indicator_id == ind) & ~weo.is_projection]
        return d.set_index("year").value.dropna().sort_index()

    rows = []

    def add(kid, name, unit, value, period, bounds, rule, source, why, decimals=1):
        gmin, gmax, wmin, wmax = bounds
        rows.append({"kpi_id": kid, "kpi_name": name, "sort_order": len(rows) + 1, "unit": unit, "good_min": gmin,
                     "good_max": gmax, "warn_min": wmin, "warn_max": wmax, "rule_text": rule, "why_it_matters": why,
                     "benchmark_source": source, "decimals": decimals, "_value": float(value), "_period": period,
                     "_status": status(value, *bounds)})

    # 1 remittance growth: own previous 10 fiscal years
    last = int(fy.index.max())
    avg10 = fy.loc[last - 10:last - 1].mean()
    add("remit_growth", "Remittance growth", "%", fy[last], lab[last], (avg10, nan, 0, nan),
        f"On track: at or above the previous 10-year average ({avg10:.1f}%). Watch: positive but below it. Alert: falling.",
        SRC["own"], "Remittances fund a large part of Pakistan's imports.")
    # 2 remittances % GDP: own previous 10 years
    s = wb("PAK", "BX.TRF.PWKR.DT.GD.ZS"); ly = int(s.index.max()); h = s.loc[ly - 10:ly - 1]
    add("remit_gdp", "Remittances, % of GDP", "% of GDP", s[ly], str(ly), (h.mean(), nan, h.min(), nan),
        f"On track: at or above the previous 10-year average ({h.mean():.1f}%). Watch: above the 10-year low ({h.min():.1f}%). "
        "Alert: below it.", SRC["own"], "Size of the external cushion; a high value is also a dependence.")
    # 3 PKR depreciation
    d = pk.pkr_depr_yoy_pct.dropna(); m = d.index.max(); lr = d.loc["2000-07-01":].mean()
    add("pkr_depr", "PKR depreciation vs US$", "% YoY", d[m], f"{m:%b %Y}", (nan, lr, nan, CURRENCY_CRASH_PCT),
        f"On track: at or below the average since Jul 2000 ({lr:.1f}%). Watch: up to {CURRENCY_CRASH_PCT:.0f}%. Alert: above "
        f"{CURRENCY_CRASH_PCT:.0f}% (currency-crash threshold).", SRC["fr"], "A falling rupee raises import prices and debt costs.")
    # 4 CPI
    c = pk.cpi_yoy_pct.dropna(); m = c.index.max(); lo, hi = SBP_TARGET; t = SBP_TOLERANCE_PP
    add("cpi", "CPI inflation", "% YoY", c[m], f"{m:%b %Y}", (lo, hi, lo - t, hi + t),
        f"On track: inside SBP's medium-term target ({lo:.0f}–{hi:.0f}%). Watch: within {t:.0f} points of it. Alert: further away.",
        SRC["sbp"], "Price stability; high inflation erodes the rupee value of remittances.")
    # 5 GDP growth vs the WEO-method peer composite, same year
    g, pc = act("PAK", "NGDP_RPCH"), act("PEER_COMPOSITE", "NGDP_RPCH")
    gy = int(min(g.index.max(), pc.index.max())); own = g.loc[gy - 10:gy - 1].mean()
    gb = (pc[gy], nan, min(own, pc[gy]), nan); wg = wb("PAK", "NY.GDP.MKTP.KD.ZG").get(gy, nan)
    other = f" World Bank {wg:.1f}% = {WORDS[status(wg, *gb)]}." if pd.notna(wg) else ""
    add("gdp_growth", "Real GDP growth (IMF)", "%", g[gy], str(gy), gb,
        f"On track: at or above the South Asia composite ({pc[gy]:.1f}%). Watch: above its own 10-year "
        f"average ({own:.1f}%). Alert: below it.{other}", SRC["own"], "Growth relative to the region.")
    # 6 government debt
    b = act("PAK", "GGXWDG_NGDP"); by = int(b.index.max()); a1, a2 = IMF_EM_DEBT
    add("gov_debt", "Government debt, % of GDP", "% of GDP", b[by], str(by), (nan, a1, nan, a2),
        f"On track: up to {a1:.0f}% (IMF early-warning level for emerging markets). Watch: up to {a2:.0f}% (IMF benchmark). "
        "Alert: above it.", SRC["imf"], "Room for fiscal policy and default risk.")
    # 7 external debt relative to the five peers
    e = wb("PAK", "DERIVED.DEBT_GDP_PCT"); ey = int(e.index.max())
    pv = pd.Series({i: wb(i, "DERIVED.DEBT_GDP_PCT")[ey] for i in PEERS5}); med, q75 = pv.median(), pv.quantile(0.75)
    add("ext_debt", "External debt, % of GDP", "% of GDP", e[ey], str(ey), (nan, med, nan, q75),
        f"On track: at or below the median of the five peers ({med:.1f}%). Watch: up to their upper quartile ({q75:.1f}%). "
        "Alert: above it.", SRC["own"], "Exposure to foreign-currency repayments.")
    # 8 corridor concentration
    hy = int(con.index.max()); h1, h2 = HHI_BANDS
    add("hhi", "Corridor concentration (HHI)", "index 0–10,000", con[hy], lab[hy], (nan, h1, nan, h2),
        f"On track: up to {h1:,.0f} (unconcentrated). Watch: up to {h2:,.0f} (moderately concentrated). Alert: above it.",
        SRC["doj"], "Dependence on a few host countries.", 0)

    k = pd.DataFrame(rows)
    write_table(k.drop(columns=["_value", "_period", "_status"]), "dim_kpi", PROCESSED)
    res = {}
    for x in k.itertuples(index=False):
        x = dict(zip(k.columns, x))
        i = x["kpi_id"]
        res[f"{i}_value"] = R(x["_value"], x["unit"], x["benchmark_source"], x["rule_text"])
        res[f"{i}_period"] = R(x["_period"], "period", "latest actual")
        res[f"{i}_status"] = R(x["_status"], "status", "src/kpi.py")
    save_section("kpi", res)
    build_metrics()
    return k
