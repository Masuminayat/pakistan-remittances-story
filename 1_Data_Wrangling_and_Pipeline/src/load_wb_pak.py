"""Loader: World Bank WDI, all 1,498 indicators for Pakistan (1960–2025).

Outputs (data/cleaned):
* wb_pak_long : indicator_code, year, value (non-null only)
* wb_pak_wide : year × indicator matrix (rows 1960–2025, one column per indicator) — input to Q7 PCA
* wb_indicator_meta : indicator_code, indicator_name, source_note, source_organization, coverage_2000_2024_pct,
                      n_years, first_year, last_year, has_2025
"""
from __future__ import annotations

import pandas as pd

from .common import log_missing, write_table
from .paths import RAW

DIR = RAW / "wb_pakistan_all_indicators"
DATA = DIR / "API_PAK_DS2_en_csv_v2_259999.csv"
META = DIR / "Metadata_Indicator_API_PAK_DS2_en_csv_v2_259999.csv"
YEARS = [str(y) for y in range(1960, 2026)]


def load() -> dict[str, pd.DataFrame]:
    w = pd.read_csv(DATA, skiprows=4)
    w = w.drop(columns=[c for c in w.columns if c.startswith("Unnamed")])
    assert w["Indicator Code"].is_unique and len(w) == 1498
    long = w.melt(id_vars=["Indicator Code"], value_vars=YEARS, var_name="year", value_name="value").dropna()
    long = long.rename(columns={"Indicator Code": "indicator_code"})
    long["year"] = long.year.astype(int)
    long = long.sort_values(["indicator_code", "year"]).reset_index(drop=True)
    wide = long.pivot(index="year", columns="indicator_code", values="value").reindex(range(1960, 2026))
    wide = wide.reindex(columns=sorted(w["Indicator Code"]))   # keep all-null indicators as empty columns
    wide.index.name = "year"

    mi = pd.read_csv(META)
    mi = mi.drop(columns=[c for c in mi.columns if c.startswith("Unnamed")])
    mi.columns = ["indicator_code", "indicator_name", "source_note", "source_organization"]
    cov = w.set_index("Indicator Code")[[str(y) for y in range(2000, 2025)]].notna().mean(axis=1) * 100
    stats = long.groupby("indicator_code").year.agg(n_years="size", first_year="min", last_year="max")
    mi = mi.merge(cov.rename("coverage_2000_2024_pct"), left_on="indicator_code", right_index=True, how="left")
    mi = mi.merge(stats, left_on="indicator_code", right_index=True, how="left")
    mi["has_2025"] = mi.indicator_code.isin(long[long.year == 2025].indicator_code)
    n_null = int(w[YEARS].isna().sum().sum())
    all_null = int(w[YEARS].isna().all(axis=1).sum())
    log_missing("wb_pak_wide", "all indicators", "1960–2025", n_null,
                "kept NaN in wide matrix; long table holds non-null only; imputation only inside Q7 (logged there)",
                f"WDI gaps; {all_null} indicators have no data at all")
    write_table(long, "wb_pak_long")
    write_table(wide.reset_index(), "wb_pak_wide")
    write_table(mi, "wb_indicator_meta")
    return {"wb_pak_long": long, "wb_pak_wide": wide, "wb_indicator_meta": mi}


if __name__ == "__main__":
    o = load()
    print(o["wb_pak_long"].shape, o["wb_pak_wide"].shape, o["wb_indicator_meta"].shape)
