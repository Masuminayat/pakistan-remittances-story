"""Loader: IMF World Economic Outlook, October 2026 (history + projections to 2031) → weo_annual.

Entities: Pakistan, the 5 peers, and IMF groups G505 (Emerging & Developing Asia: contains IND/BGD/LKA/NPL),
G400 (Middle East & Central Asia: contains PAK/EGY), G200 (EMDEs) and G001 (World).
Indicators: NGDP_RPCH, PCPIPCH, GGXCNL_NGDP, GGXWDG_NGDP, BCA_NGDPD, PPPGDP, PPPPC, LP (+ NGDPD as a weight).

is_projection (per series) = year > latest-actual year, where the LATEST_ACTUAL_ANNUAL_DATA label maps to a WEO year
column as verified in the audit: Jul/Jun (PAK, BGD, EGY) and Aug/Jul (NPL) fiscal years → END year;
India Apr/Mar → START year; Sri Lanka calendar year. PPPGDP/PPPPC (blank label) inherit the country's NGDP_RPCH
label (`is_projection_inherited`). Groups carry no label: their projection years follow the WEO edition — years
≥ 2026 are projections (Oct 2026 WEO; the current year is an estimate/projection).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .common import log_missing, write_table
from .paths import RAW

FILE = RAW / "WEOOct2026all.xlsx"
COUNTRIES = ["PAK", "IND", "BGD", "LKA", "NPL", "EGY"]
GROUPS = ["G505", "G400", "G200", "G001"]
INDICATORS = ["NGDP_RPCH", "PCPIPCH", "GGXCNL_NGDP", "GGXWDG_NGDP", "BCA_NGDPD", "PPPGDP", "PPPPC", "LP",
              "NGDPD"]   # NGDPD (GDP, current US$ bn) = WEO weights for fiscal / external composites
FY_RULE = {"PAK": "end", "BGD": "end", "EGY": "end", "NPL": "end", "IND": "start", "LKA": "calendar"}
REPORTING_PERIOD = {"PAK": "Jul/Jun", "BGD": "Jul/Jun", "EGY": "Jul/Jun", "NPL": "Aug/Jul", "IND": "Apr/Mar",
                    "LKA": "calendar year"}
GROUP_FIRST_PROJECTION = 2026


def latest_actual_year(label, iso3: str) -> int | None:
    """Map a LATEST_ACTUAL_ANNUAL_DATA label to the WEO year column (see module docstring)."""
    if label is None or (isinstance(label, float) and np.isnan(label)):
        return None
    s = str(label).strip()
    m = re.fullmatch(r"FY(\d{4})/(\d{2})", s)
    if m:
        start = int(m.group(1))
        return start if FY_RULE[iso3] == "start" else start + 1
    if re.fullmatch(r"\d{4}", s):
        return int(s)
    raise ValueError(f"unknown latest-actual label {s!r} for {iso3}")


def load() -> dict[str, pd.DataFrame]:
    x = pd.read_excel(FILE, sheet_name=["Countries", "Country Groups"])
    years = [c for c in x["Countries"].columns if isinstance(c, int)]
    c = x["Countries"]
    c = c[c["COUNTRY.ID"].isin(COUNTRIES) & c["INDICATOR.ID"].isin(INDICATORS)].copy()
    g = x["Country Groups"]
    g = g[g["COUNTRY.ID"].isin(GROUPS) & g["INDICATOR.ID"].isin(INDICATORS)].copy()
    c["entity_type"], g["entity_type"] = "country", "group"
    df = pd.concat([c, g], ignore_index=True)
    assert df.groupby("COUNTRY.ID")["INDICATOR.ID"].nunique().min() >= 1

    # latest actual year per series (countries); PPP series inherit NGDP_RPCH
    df["latest_actual_label"] = df["LATEST_ACTUAL_ANNUAL_DATA"].map(lambda v: None if pd.isna(v) else str(v))
    df["latest_actual_year"] = [latest_actual_year(l, i) if t == "country" else None
                                for l, i, t in zip(df.latest_actual_label, df["COUNTRY.ID"], df.entity_type)]
    gdp_lat = df[df["INDICATOR.ID"] == "NGDP_RPCH"].set_index("COUNTRY.ID").latest_actual_year
    inherit = (df.entity_type == "country") & df.latest_actual_year.isna()
    df["is_projection_inherited"] = inherit
    df.loc[inherit, "latest_actual_year"] = df.loc[inherit, "COUNTRY.ID"].map(gdp_lat)
    grp = df.entity_type == "group"
    df.loc[grp, "latest_actual_year"] = GROUP_FIRST_PROJECTION - 1

    long = df.melt(id_vars=["COUNTRY.ID", "COUNTRY", "entity_type", "INDICATOR.ID", "INDICATOR", "UNIT", "SCALE",
                            "latest_actual_label", "latest_actual_year", "is_projection_inherited"],
                   value_vars=years, var_name="year", value_name="value")
    long = long.rename(columns={"COUNTRY.ID": "entity_id", "COUNTRY": "entity_name", "INDICATOR.ID": "indicator_id",
                                "INDICATOR": "indicator", "UNIT": "unit", "SCALE": "scale"})
    long["year"] = long.year.astype(int)
    long["latest_actual_year"] = long.latest_actual_year.astype(int)
    long["is_projection"] = long.year > long.latest_actual_year
    long["reporting_period"] = long.entity_id.map(REPORTING_PERIOD).fillna("group aggregate (WEO method)")
    long = long.sort_values(["indicator_id", "entity_id", "year"]).reset_index(drop=True)
    nn = long[long.value.isna()]
    for (e, i), part in nn.groupby(["entity_id", "indicator_id"]):
        log_missing("weo_annual", f"{e} {i}", f"{part.year.min()}–{part.year.max()} ({len(part)} yrs)", len(part),
                    "left NaN (shown as missing)", "not published in WEO Oct 2026")
    log_missing("weo_annual", "is_projection for PPPGDP / PPPPC", "6 countries", 0,
                "inherited from the country's NGDP_RPCH latest-actual year", "WEO leaves LATEST_ACTUAL blank for PPP series")
    cols = ["entity_id", "entity_name", "entity_type", "indicator_id", "indicator", "unit", "scale", "year", "value",
            "is_projection", "latest_actual_label", "latest_actual_year", "is_projection_inherited", "reporting_period"]
    write_table(long[cols], "weo_annual")
    return {"weo_annual": long[cols]}


if __name__ == "__main__":
    d = load()["weo_annual"]
    print(d.shape)
    print(d[(d.year >= 2024) & (d.year <= 2027) & (d.indicator_id == "NGDP_RPCH")]
          .pivot(index="entity_id", columns="year", values="is_projection"))
