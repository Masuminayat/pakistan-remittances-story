"""Shared helpers for loaders: fiscal-year labels, table writing (CSV + Parquet) and the missing-value log."""
from __future__ import annotations

import pandas as pd

from .paths import AUDIT, CLEANED

PEERS = ["PAK", "IND", "BGD", "LKA", "NPL", "EGY"]           # Pakistan + the proposal's peer economies
SOUTH_ASIA_PEERS = ["IND", "BGD", "LKA", "NPL"]             # IMF G505 members among our peers (composite)
COUNTRY_NAMES = {"PAK": "Pakistan", "IND": "India", "BGD": "Bangladesh", "LKA": "Sri Lanka", "NPL": "Nepal",
                 "EGY": "Egypt", "SAS": "WB South Asia aggregate (excl. Pakistan)"}

MISSING_LOG = AUDIT / "missing_value_log.csv"
_missing_rows: list[dict] = []


def fy_end_year(month: pd.Series) -> pd.Series:
    """Pakistan fiscal year (Jul–Jun) end year for first-of-month dates: Jul 2025 → 2026."""
    m = pd.to_datetime(month)
    return (m.dt.year + (m.dt.month >= 7)).astype(int)


def fy_label(end_year: pd.Series) -> pd.Series:
    """FY label from end year: 2026 → 'FY2025-26'."""
    e = pd.Series(end_year).astype(int)
    return "FY" + (e - 1).astype(str) + "-" + (e % 100).astype(str).str.zfill(2)


def add_fy(df: pd.DataFrame, col: str = "month") -> pd.DataFrame:
    """Add fy_end_year and fy_label next to a first-of-month date column."""
    df = df.copy()
    df["fy_end_year"] = fy_end_year(df[col])
    df["fy_label"] = fy_label(df["fy_end_year"]).values
    return df


def log_missing(table: str, item: str, scope: str, n: int, treatment: str, reason: str) -> None:
    """Record one missing-value treatment (the proposal promises a full log)."""
    _missing_rows.append({"table": table, "item": item, "scope": scope, "n_cells": int(n),
                          "treatment": treatment, "reason": reason})


def flush_missing_log() -> pd.DataFrame:
    """Write 1_Data_Wrangling_and_Pipeline/logs/missing_value_log.csv. Rows of every table logged in this batch are replaced; rows of other
    tables (logged by other pipeline steps) are kept, so steps can be re-run independently."""
    cols = ["table", "item", "scope", "n_cells", "treatment", "reason"]
    df = pd.DataFrame(_missing_rows, columns=cols)
    if MISSING_LOG.exists():
        old = pd.read_csv(MISSING_LOG)
        df = pd.concat([old[~old.table.isin(df.table)], df], ignore_index=True)[cols]
    df.to_csv(MISSING_LOG, index=False, encoding="utf-8", lineterminator="\n")
    _missing_rows.clear()
    return df


def write_table(df: pd.DataFrame, name: str, folder=CLEANED) -> pd.DataFrame:
    """Write a table as CSV (LF, UTF-8, ISO dates) and Parquet; returns df for chaining."""
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[c]):
            out[c] = out[c].dt.strftime("%Y-%m-%d")
    out.to_csv(folder / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n")
    df.to_parquet(folder / f"{name}.parquet", index=False)
    return df
