"""Loader: SBP bank floating exchange rates, PKR per US$ (monthly average; month-end kept for reference).

Source: SBP Economic Data archive `IBF_Arch.xls` (data/raw/sbp_pkr_usd_monthly.xls).
Layout (1_Data_Wrangling_and_Pipeline/logs/data_audit.md): title block rows 0–6, COUNTRY row 7 (names with leading spaces), CURRENCY row 8,
period-range rows 1947–1956, then month-name + year rows to Nov 2026, then footer notes. Two column blocks split
by an empty column: block 1 = PKR per currency unit, block 2 = SBP's MoM % appreciation(+)/depreciation(−) of PKR.

Output: pk_fx_monthly(month, fy_end_year, fy_label, pkr_per_usd, pkr_per_usd_eop, sbp_pkr_app_mom_pct)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import add_fy, log_missing, write_table
from .paths import RAW

FILE = RAW / "sbp_pkr_usd_monthly.xls"


def _parse_period(m, y):
    """Month name (abbreviated or full) + year → first-of-month Timestamp; None for ranges/footer rows."""
    if pd.isna(y) or not isinstance(m, str):
        return None
    for fmt in ("%b %Y", "%B %Y"):
        try:
            return pd.to_datetime(f"{m.strip()} {int(y)}", format=fmt)
        except (ValueError, TypeError):
            pass
    return None


def _usa_series(df: pd.DataFrame, block: int) -> pd.Series:
    """Return the US-dollar column of block 1 (level) or block 2 (MoM %), indexed by month."""
    # match on the CURRENCY row: the COUNTRY label is 'U.S.A.' in one sheet and 'U.S.A' in another
    names = df.iloc[8].map(lambda v: "" if pd.isna(v) else str(v).strip())
    usa_cols = [j for j, n in names.items() if n == "U.S. Dollar"]
    assert len(usa_cols) == 2, usa_cols
    col = usa_cols[block - 1]
    idx = [_parse_period(m, y) for m, y in zip(df.iloc[:, 0], df.iloc[:, 1])]
    s = pd.Series(df.iloc[:, col].values, index=idx)
    s = s[s.index.notna()]
    return pd.to_numeric(s.map(lambda v: np.nan if isinstance(v, str) and v.strip() == "..." else v), errors="coerce")


def load() -> dict[str, pd.DataFrame]:
    x = pd.read_excel(FILE, sheet_name=None, header=None)
    avg, eop = x["Monthly Avg. Ex. Rates in PKR"], x["Month-End Ex. Rates in PKR "]
    assert str(avg.iloc[5, 27]).startswith("% App"), "block 2 title moved"
    level, mom = _usa_series(avg, 1), _usa_series(avg, 2)
    end = _usa_series(eop, 1)
    first = level.first_valid_index()
    df = pd.DataFrame({"pkr_per_usd": level, "pkr_per_usd_eop": end, "sbp_pkr_app_mom_pct": mom}).loc[first:]
    df.index.name = "month"
    df = add_fy(df.reset_index())
    n_na = int(df.pkr_per_usd.isna().sum())
    log_missing("pk_fx_monthly", "pkr_per_usd ('...' = not available)", "before Jan 1957 (period-range rows)",
                0, "rows dropped (series starts at first monthly value, Jan 1957)",
                "1947–1956 published only as multi-year period averages")
    if n_na:
        log_missing("pk_fx_monthly", "pkr_per_usd", "inside series", n_na, "left NaN", "'...' in SBP table")
    log_missing("pk_fx_monthly", "sbp_pkr_app_mom_pct", "first month (Jan 1957)",
                int(df.sbp_pkr_app_mom_pct.isna().sum()), "left NaN", "MoM change undefined for the first month")
    out = df[["month", "fy_end_year", "fy_label", "pkr_per_usd", "pkr_per_usd_eop", "sbp_pkr_app_mom_pct"]]
    write_table(out, "pk_fx_monthly")
    return {"pk_fx_monthly": out}


if __name__ == "__main__":
    d = load()["pk_fx_monthly"]
    print(d.shape, d.month.min(), d.month.max(), d.isna().sum().to_dict())
    print(d.tail(3))
