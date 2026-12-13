"""Loader: SBP CPI inflation (EasyData 'Inflation Snapshot', base 2007-08 and base 2015-16).

Splice rule (sources.txt, re-verified in the audit): 2007-08 base for Jul 2009 – Jun 2016, 2015-16 base from
Jul 2016 (the current official base wins in the 46-month overlap; r = 0.95, mean gap 0.16 pp).

Outputs (data/cleaned):
* pk_cpi_monthly : month, fy_end_year, fy_label, cpi_yoy_pct, cpi_mom_pct, cpi_base, series_key,
                   cpi_index_fy2016 (chain-linked from MoM, FY2015-16 average = 100; flagged derived),
                   cpi_urban_yoy_pct, cpi_rural_yoy_pct, spi_yoy_pct (extra series)
* pk_cpi_series_monthly : every series from both files, long (month, base, series_key, series_name,
                          display_name, value_pct, status)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import add_fy, log_missing, write_table
from .paths import RAW

F16, F08 = RAW / "sbp_cpi_monthly_base2016.csv", RAW / "sbp_cpi_monthly_base2008.csv"
K16 = {"yoy": "TS_GP_PT_CPI_M.P00011516", "mom": "TS_GP_PT_CPI_M.P00461516", "urban": "TS_GP_PT_CPI_M.P00021516",
       "rural": "TS_GP_PT_CPI_M.P00031516", "spi": "TS_GP_PT_CPI_M.P00111516"}
K08 = {"yoy": "TS_GP_RLS_CPI0708_M.P00010708", "mom": "TS_GP_RLS_CPI0708_M.P00040708",
       "spi": "TS_GP_RLS_CPI0708_M.P00030708"}
SPLICE = pd.Timestamp("2016-07-01")
START = pd.Timestamp("2009-07-01")


def _read(path, base: str) -> pd.DataFrame:
    d = pd.read_csv(path)
    out = pd.DataFrame({
        "month": pd.to_datetime(d["Observation Date"], format="%d-%b-%Y").dt.to_period("M").dt.to_timestamp(),
        "base": base, "series_key": d["Series Key"], "series_name": d["Series name"],
        "display_name": d["Series Display Name"].str.lstrip(". ").str.strip(),
        "value_pct": d["Observation Value"], "status": d["Observation Status"]})
    return out.sort_values(["series_key", "month"]).reset_index(drop=True)


def load() -> dict[str, pd.DataFrame]:
    s16, s08 = _read(F16, "2015-16"), _read(F08, "2007-08")
    allser = pd.concat([s08, s16], ignore_index=True)
    g = lambda d, k: d[d.series_key == k].set_index("month")["value_pct"]

    yoy = pd.concat([g(s08, K08["yoy"]).loc[START:SPLICE - pd.offsets.MonthBegin(1)], g(s16, K16["yoy"]).loc[SPLICE:]])
    # MoM splice one month later: the base-2015-16 file reports Jul 2016 MoM = its YoY (no prior month in the new
    # base), so Jul 2016 MoM comes from the 2007-08 base and the new base is used from Aug 2016.
    MOM_SPLICE = SPLICE + pd.offsets.MonthBegin(1)
    mom = pd.concat([g(s08, K08["mom"]).loc[:SPLICE], g(s16, K16["mom"]).loc[MOM_SPLICE:]])
    spi = pd.concat([g(s08, K08["spi"]).loc[START:SPLICE - pd.offsets.MonthBegin(1)], g(s16, K16["spi"]).loc[SPLICE:]])
    idx = pd.date_range(START, yoy.index.max(), freq="MS")
    df = pd.DataFrame(index=idx)
    df.index.name = "month"
    df["cpi_yoy_pct"] = yoy
    df["cpi_mom_pct"] = mom
    df["cpi_base"] = np.where(df.index < SPLICE, "2007-08", "2015-16")
    df["series_key"] = np.where(df.index < SPLICE, K08["yoy"], K16["yoy"])
    # chain-linked price level from MoM changes (needs the full MoM history from Aug 2008)
    chain = (1 + mom.sort_index() / 100).cumprod()
    fy16 = chain.loc["2015-07-01":"2016-06-01"].mean()
    df["cpi_index_fy2016"] = (chain / fy16 * 100).reindex(idx)
    df["cpi_urban_yoy_pct"] = g(s16, K16["urban"])
    df["cpi_rural_yoy_pct"] = g(s16, K16["rural"])
    df["spi_yoy_pct"] = spi
    df = add_fy(df.reset_index())
    log_missing("pk_cpi_monthly", "cpi_yoy_pct", "Jul 2008 – Jun 2009", 12, "series starts Jul 2009",
                "first year of the 2007-08 base has no YoY rate")
    log_missing("pk_cpi_monthly", "cpi_urban_yoy_pct / cpi_rural_yoy_pct", "Jul 2009 – Jun 2016",
                int(df.cpi_urban_yoy_pct.isna().sum()), "left NaN",
                "urban/rural split only published on the 2015-16 base file used here")
    log_missing("pk_cpi_monthly", "cpi_mom_pct", "Jul 2016", 1, "taken from the 2007-08 base",
                "base-2015-16 file repeats the YoY rate as Jul 2016 MoM (first month of the new base)")
    log_missing("pk_cpi_monthly", "cpi_index_fy2016", "derived", 0, "chain-linked from MoM % (spliced at Aug 2016)",
                "SBP publishes rates, not a continuous index across base changes; index used only as a deflator")
    nnull = allser.value_pct.isna().sum()
    log_missing("pk_cpi_series_monthly", "value_pct (status 'Missing value')", "trimmed / 12MMA series",
                int(nnull), "left NaN", "SBP status MIS: not computed for those months")
    cols = ["month", "fy_end_year", "fy_label", "cpi_yoy_pct", "cpi_mom_pct", "cpi_base", "series_key",
            "cpi_index_fy2016", "cpi_urban_yoy_pct", "cpi_rural_yoy_pct", "spi_yoy_pct"]
    write_table(df[cols], "pk_cpi_monthly")
    write_table(allser, "pk_cpi_series_monthly")
    return {"pk_cpi_monthly": df[cols], "pk_cpi_series_monthly": allser}


if __name__ == "__main__":
    d = load()["pk_cpi_monthly"]
    print(d.shape, d.month.min(), d.month.max(), d.isna().sum().to_dict())
    print(d.iloc[[0, 83, 84, -1]].to_string())
