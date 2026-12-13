"""Loader: annual macro panel for Pakistan + peers (macro_annual), tidy long.

Sources: World Bank WDI peers extract (8 indicators, PAK/IND/BGD/LKA/NPL/EGY + SAS, 2000–2025) and OWID
(WB-derived CPI inflation; GDP per capita PPP in CONSTANT 2021 international $).

Columns: iso3, country, indicator_code, indicator_name, unit, year, value, source, is_derived
Derived indicators (documented in 5_Report_and_Presentation/data_dictionary.md):
* DERIVED.DEBT_GDP_PCT     = DT.DOD.DECT.CD / NY.GDP.MKTP.CD × 100   (external debt, % of GDP)
* DERIVED.REMIT_GDP_PCT    = BX.TRF.PWKR.CD.DT / NY.GDP.MKTP.CD × 100 (recomputed; WB's own BX.TRF.PWKR.DT.GD.ZS kept)
* DERIVED.REMIT_IDX_2000   = remittances US$ indexed, 2000 = 100
* DERIVED.GDPPC_PPP_IDX_2000 = OWID constant-2021 GDP per capita PPP indexed, 2000 = 100
"""
from __future__ import annotations

import pandas as pd

from .common import COUNTRY_NAMES, PEERS, log_missing, write_table
from .paths import RAW

UNITS = {
    "BX.TRF.PWKR.CD.DT": "current US$", "BX.TRF.PWKR.DT.GD.ZS": "% of GDP", "FP.CPI.TOTL.ZG": "annual %",
    "NY.GDP.PCAP.PP.CD": "current international $ (PPP)", "DT.DOD.DECT.CD": "current US$",
    "PA.NUS.FCRF": "LCU per US$, period average", "NY.GDP.MKTP.KD.ZG": "annual %", "NY.GDP.MKTP.CD": "current US$",
    "OWID.CPI_INFLATION": "annual %", "OWID.GDPPC_PPP_2021": "constant 2021 international $ (PPP)",
    "DERIVED.DEBT_GDP_PCT": "% of GDP", "DERIVED.REMIT_GDP_PCT": "% of GDP", "DERIVED.REMIT_IDX_2000": "index, 2000 = 100",
    "DERIVED.GDPPC_PPP_IDX_2000": "index, 2000 = 100",
}


def load() -> dict[str, pd.DataFrame]:
    wb = pd.read_csv(RAW / "wb_peers_core_indicators.csv", encoding="utf-8-sig")
    wb = wb.assign(source="World Bank WDI", is_derived=False)[
        ["iso3", "indicator_code", "indicator_name", "year", "value", "source", "is_derived"]]

    owid = []
    for f, col, code, name in [
        ("owid_inflation.csv", "Inflation, consumer prices (annual %)", "OWID.CPI_INFLATION",
         "Inflation, consumer prices (annual %) — OWID (World Bank data)"),
        ("owid_gdp_per_capita_ppp.csv", "GDP per capita", "OWID.GDPPC_PPP_2021",
         "GDP per capita, PPP (constant 2021 international $) — OWID (World Bank data)")]:
        o = pd.read_csv(RAW / f)
        o = o[o.Code.isin(PEERS) & o.Year.between(1990, 2025)]
        owid.append(pd.DataFrame({"iso3": o.Code, "indicator_code": code, "indicator_name": name, "year": o.Year,
                                  "value": o[col], "source": "Our World in Data", "is_derived": False}))
    base = pd.concat([wb] + owid, ignore_index=True)

    piv = base.pivot_table(index=["iso3", "year"], columns="indicator_code", values="value")
    der = []
    def _add(code, name, s):
        s = s.dropna()
        der.append(pd.DataFrame({"iso3": s.index.get_level_values(0), "year": s.index.get_level_values(1),
                                 "indicator_code": code, "indicator_name": name, "value": s.values,
                                 "source": "Derived (World Bank / OWID)", "is_derived": True}))
    _add("DERIVED.DEBT_GDP_PCT", "External debt stocks, % of GDP (DT.DOD.DECT.CD / NY.GDP.MKTP.CD × 100)",
         piv["DT.DOD.DECT.CD"] / piv["NY.GDP.MKTP.CD"] * 100)
    _add("DERIVED.REMIT_GDP_PCT", "Personal remittances, % of GDP (BX.TRF.PWKR.CD.DT / NY.GDP.MKTP.CD × 100)",
         piv["BX.TRF.PWKR.CD.DT"] / piv["NY.GDP.MKTP.CD"] * 100)
    for code, src in [("DERIVED.REMIT_IDX_2000", "BX.TRF.PWKR.CD.DT"), ("DERIVED.GDPPC_PPP_IDX_2000", "OWID.GDPPC_PPP_2021")]:
        s = piv[src].unstack(0)
        _add(code, f"{src} indexed (2000 = 100)", (s / s.loc[2000] * 100).stack().swaplevel().sort_index())
    out = pd.concat([base] + der, ignore_index=True)
    out["country"] = out.iso3.map(COUNTRY_NAMES)
    out["unit"] = out.indicator_code.map(UNITS)
    out = out[["iso3", "country", "indicator_code", "indicator_name", "unit", "year", "value", "source", "is_derived"]]
    out = out.sort_values(["indicator_code", "iso3", "year"]).reset_index(drop=True)
    log_missing("macro_annual", "PA.NUS.FCRF for SAS", "2000–2025", 26, "not available (no aggregate exchange rate)",
                "WB does not publish an aggregate official exchange rate")
    log_missing("macro_annual", "DERIVED.DEBT_GDP_PCT", "all", 0, "computed from WB levels",
                "external-debt ratio not in the extract; ratio of two WB current-US$ series")
    n_owid_pre = int(((out.source == "Our World in Data") & (out.year < 2000)).sum())
    log_missing("macro_annual", "OWID series", "1990–1999", 0, f"kept ({n_owid_pre} rows) but analysis window is 2000–2025",
                "OWID covers more years than the WB extract")
    write_table(out, "macro_annual")
    return {"macro_annual": out}


if __name__ == "__main__":
    d = load()["macro_annual"]
    print(d.shape, d.groupby("indicator_code").size().to_dict())
