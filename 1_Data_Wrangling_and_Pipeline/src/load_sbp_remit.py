"""Loader: SBP country-wise workers' remittances (monthly, million US$, Jul 1972 – Oct 2026).

Source: SBP Economic Data archive `Homeremit_Arch.xlsx` (series continued on SBP EasyData), saved as
data/raw/sbp_remittances_by_country_monthly.xlsx. Three sheets with the same wide layout (see 1_Data_Wrangling_and_Pipeline/logs/data_audit.md).

Output tables (data/cleaned):
* remit_corridor_monthly : one row per month × corridor. Columns:
    month, fy_end_year, fy_label, corridor, corridor_raw, parent_corridor, corridor_group, level, is_top_level,
    value_usd_mn, value_raw, value_flag, is_revised, sheet
  level ∈ {total, cash, encashment, group, country, sub-region}
    total       = SBP 'Total (I+II)' / 'Total'  ← the headline series used in analysis
    cash        = SBP 'I. Cash Flow' / 'Cash'
    encashment  = 'II. Encashment … FEBCs & FCBCs' (sheets 1–2 only; from Jul 2018 inside 'Other countries')
    group       = top-level corridor with children (UAE, Other GCC, EU)
    country     = top-level single corridor, or a member of Other GCC / EU
    sub-region  = an emirate inside UAE
  is_top_level = the numbered corridors that sum to `cash` → the ONLY rows to add up (no double counting).
* remit_fy_reported : SBP's own FY total columns (for reconciliation only).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .common import add_fy, log_missing, write_table
from .paths import RAW

FILE = RAW / "sbp_remittances_by_country_monthly.xlsx"
SHEETS = ["Jul 72 to  Jun 10", "July 2010- Jun 2018", "July 2018 onwards "]
NEGLIGIBLE = {"…", "…", "�", "...", "..."}

# raw spelling → canonical corridor name (raw name kept in corridor_raw)
CANON = {
    "USA": "USA", "U.K.": "UK", "Saudi Arabia": "Saudi Arabia", "U.A.E.": "UAE",
    "Other GCC Countries": "Other GCC", "EU Countryies": "EU", "EU Countries": "EU",
    "Norway": "Norway", "Switzerland": "Switzerland", "Australia": "Australia", "Canada": "Canada", "Japan": "Japan",
    "Others Countries": "Other countries", "Other Countries#": "Other countries",
    "Malaysia*": "Malaysia", "South Africa*": "South Africa", "South Korea*": "South Korea",
    "Dubai": "Dubai", "Abu Dhabi": "Abu Dhabi", "Sharjah": "Sharjah",
    "Behrain": "Bahrain", "Bahrain": "Bahrain", "Kuwait": "Kuwait", "Qatar": "Qatar", "Oman": "Oman",
    "Germany": "Germany", "France": "France", "Netherland": "Netherlands", "Spain": "Spain", "Italy": "Italy",
    "Greece": "Greece", "Sweden": "Sweden", "Denmark": "Denmark", "Ireland": "Ireland", "Belgium": "Belgium",
}
UAE_OTHERS = "UAE other emirates"   # the 'Others' child under U.A.E.


def parse_header(v):
    """Header cell → (kind, first-of-month Timestamp or None, is_revised). kind ∈ month | fy | other."""
    if isinstance(v, str):
        s = v.strip()
        if re.fullmatch(r"FY\s?\d{2}", s):
            return "fy", None, False
        rev = s.endswith("R")
        s2 = s[:-1] if rev else s
        for fmt in ("%b-%y", "%B-%y"):
            try:
                return "month", pd.to_datetime(s2, format=fmt).to_period("M").to_timestamp(), rev
            except ValueError:
                pass
        return "other", None, False
    if pd.isna(v):
        return "other", None, False
    return "month", pd.Timestamp(v).to_period("M").to_timestamp(), False


def fy_header_to_end_year(s: str) -> int:
    """'FY 73' / 'FY14' → 1973 / 2014 (two-digit FY end year; 72–99 → 19xx)."""
    yy = int(re.sub(r"\D", "", s))
    return 1900 + yy if yy >= 50 else 2000 + yy


def _parse_value(v):
    """Return (value, flag): numbers as-is ('reported'); negligible mark → 0.0 ('negligible'); blank → NaN."""
    if isinstance(v, str):
        if v.strip() in NEGLIGIBLE:
            return 0.0, "negligible"
        try:
            return float(v), "reported"
        except ValueError:
            return np.nan, "unparsed"
    if pd.isna(v):
        return np.nan, "missing"
    return float(v), "reported"


def parse_sheet(df: pd.DataFrame, sheet: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse one sheet into long monthly rows + reported FY totals."""
    label_col = 1 if sheet.startswith("July 2018") else 0          # sheet 3: labels shifted to column B
    hdr = df.iloc[4, 3:]
    cols = [(3 + i, *parse_header(v)) for i, v in enumerate(hdr)]
    month_cols = [(j, m, rev) for j, kind, m, rev in cols if kind == "month"]
    fy_cols = [(j, str(hdr.iloc[j - 3]).strip()) for j, kind, *_ in cols if kind == "fy"]
    other = [hdr.iloc[j - 3] for j, kind, *_ in cols if kind == "other"]
    assert not other, f"unparsed headers in {sheet!r}: {other}"

    labels = df.iloc[:, label_col].map(lambda v: "" if pd.isna(v) else str(v).strip())
    numcol, names = df.iloc[:, 1], df.iloc[:, 2]
    total_row = int(labels[labels.str.startswith("Total")].index[0])
    rows = []   # (row index, corridor_raw, corridor, parent, level, is_top_level)
    rows.append((5, str(df.iloc[5, label_col + (1 if label_col == 0 else 0)]).strip(), "Cash", None, "cash", False))
    rows.append((total_row, labels.iloc[total_row], "Total", None, "total", False))
    for i in range(len(df)):
        if str(df.iloc[i, 1]).startswith("Encashment"):
            rows.append((i, "II. Encashment FEBCs & FCBCs", "Encashment FEBC/FCBC", None, "encashment", False))
    parent = None
    for i in range(6, total_row):
        nm = names.iloc[i]
        if not isinstance(nm, str):
            continue
        raw = nm.strip()
        is_top = isinstance(numcol.iloc[i], (int, float, np.integer)) and not pd.isna(numcol.iloc[i])
        if is_top:
            parent = CANON[raw]
            rows.append((i, raw, parent, None, "top", True))
        else:
            canon = UAE_OTHERS if (parent == "UAE" and raw == "Others") else CANON[raw]
            rows.append((i, raw, canon, parent, "sub-region" if parent == "UAE" else "country", False))
    # top-level rows with children are 'group', others 'country'
    parents_with_kids = {p for *_, p, lvl, _t in rows if p}
    rows = [(i, raw, c, p, ("group" if c in parents_with_kids else "country") if lvl == "top" else lvl, t)
            for i, raw, c, p, lvl, t in rows]

    recs, fyrecs = [], []
    for i, raw, canon, par, lvl, top in rows:
        for j, m, rev in month_cols:
            val, flag = _parse_value(df.iloc[i, j])
            recs.append({"month": m, "corridor": canon, "corridor_raw": raw, "parent_corridor": par,
                         "corridor_group": par or canon, "level": lvl, "is_top_level": top,
                         "value_usd_mn": val, "value_raw": df.iloc[i, j] if isinstance(df.iloc[i, j], str) else None,
                         "value_flag": flag, "is_revised": rev, "sheet": sheet})
        for j, lab in fy_cols:
            val, flag = _parse_value(df.iloc[i, j])
            fyrecs.append({"fy_end_year": fy_header_to_end_year(lab), "fy_header": lab, "corridor": canon,
                           "level": lvl, "value_usd_mn": val, "sheet": sheet})
    return pd.DataFrame(recs), pd.DataFrame(fyrecs)


def load() -> dict[str, pd.DataFrame]:
    """Parse all three sheets, validate, write cleaned tables, log missing/negligible treatments."""
    x = pd.read_excel(FILE, sheet_name=None, header=None)
    assert list(x) == SHEETS, f"unexpected sheet names {list(x)}"
    parts, fyparts = zip(*(parse_sheet(x[s], s) for s in SHEETS))
    long = pd.concat(parts, ignore_index=True)
    fy = pd.concat(fyparts, ignore_index=True)
    long["value_raw"] = long["value_raw"].astype("string")
    long = add_fy(long).sort_values(["month", "level", "corridor"]).reset_index(drop=True)
    cols = ["month", "fy_end_year", "fy_label", "corridor", "corridor_raw", "parent_corridor", "corridor_group",
            "level", "is_top_level", "value_usd_mn", "value_raw", "value_flag", "is_revised", "sheet"]
    long = long[cols]

    neg = long[long.value_flag == "negligible"]
    if len(neg):
        log_missing("remit_corridor_monthly", "value_usd_mn (negligible mark '…')",
                    f"{neg.month.min():%Y-%m}–{neg.month.max():%Y-%m}; corridors {sorted(neg.corridor.unique())}",
                    len(neg), "recoded to 0.0, value_flag='negligible', value_raw kept",
                    "SBP footnote: '…' = negligible amount (below rounding unit), not missing")
    miss = long[long.value_usd_mn.isna()]
    if len(miss):
        log_missing("remit_corridor_monthly", "value_usd_mn (blank)", "see value_flag='missing'", len(miss),
                    "left NaN (no imputation)", "blank cell in SBP table")
    for c in ["Malaysia", "South Africa", "South Korea"]:
        first = long[long.corridor == c].month.min()
        log_missing("remit_corridor_monthly", f"corridor '{c}'", f"Jul 1972 – {first - pd.offsets.MonthBegin(1):%b %Y}",
                    0, "no rows before first appearance (not zero-filled)",
                    "SBP: 'Prior to July 2018, countries were recorded in other countries'")
    write_table(long, "remit_corridor_monthly")
    write_table(fy, "remit_fy_reported")
    return {"remit_corridor_monthly": long, "remit_fy_reported": fy}


if __name__ == "__main__":
    out = load()
    d = out["remit_corridor_monthly"]
    print(d.shape, d.month.min(), d.month.max())
    print(d.groupby(["level"]).corridor.unique())
