"""Definitions of every project notebook (built from code so they stay reproducible).

    python -m src.build_notebooks            # build + execute all
    python -m src.build_notebooks 00_data_audit   # one notebook
    python -m src.build_notebooks --write-only    # no execution (run_pipeline.py does that)
"""
from __future__ import annotations

import sys

from .nb import build_notebook, code, md
from .paths import notebook_path
from .run_notebooks import execute



def nb_00_audit():
    return [
        md("""
# 00 · Data audit
**Question:** what exactly is in every raw file, and what has to be fixed before analysis?
**Method:** programmatic profiling of every file (`src/audit.py`): shape, header layout, dtypes, date range,
missingness, duplicates, units, odd tokens, hierarchy/double-counting risks, and a check of each known data issue.
**Course link:** *Data examination* and *data condition* (Lecture 3b: missing, erroneous, inconsistent, duplicate,
expired values) and *cleaning vs wrangling* (Lecture 4). Raw files are only read here.
"""),
        code("""
from src.audit import run_audit, PROFILES
findings = run_audit()
print(f"{len(findings)} findings")
findings.status.value_counts()
"""),
        md("## Findings that change the plan (CORRECTED / NEW)"),
        code("""findings[findings.status.isin(["CORRECTED", "NEW"])][["file", "check", "observed", "planned_fix"]]"""),
        md("## All findings by file"),
        code("""findings[["file", "check", "status", "planned_fix"]]"""),
        md("""
## Visual check 1 · How many of the 1,498 WB indicators are usable for PCA (Q7)?
Coverage = share of non-missing years 2000–2024 per indicator.
"""),
        code("""
w = pd.read_csv(RAW / "wb_pakistan_all_indicators/API_PAK_DS2_en_csv_v2_259999.csv", skiprows=4)
cov = w[[str(y) for y in range(2000, 2025)]].notna().mean(axis=1) * 100
n80 = int((cov >= 80).sum())
fig, ax = plt.subplots(figsize=(8, 3.8))
ax.hist(cov, bins=25, color=style.PAKISTAN, edgecolor="white", linewidth=2)
ax.axvline(80, color=style.INK["primary"], linewidth=1)
ax.text(79, ax.get_ylim()[1] * 0.85, f"80% threshold →\\n{n80} indicators to the right\\nare kept for PCA screening",
        ha="right", va="top", fontsize=9, color=style.INK["primary"])
ax.set_title(f"{n80} of Pakistan's {len(cov):,} World Bank indicators have ≥80% coverage for 2000–2024")
ax.set_xlabel("Share of years 2000–2024 with data (%)"); ax.set_ylabel("Number of indicators")
style.source_note(fig, "World Bank WDI, Pakistan all-indicators download (Nov 2026).")
fig.savefig(FIGURES / "00_wb_coverage_hist.png"); plt.show()
"""),
        md("""
## Visual check 2 · Can the two CPI bases be spliced?
Both SBP series measure national CPI inflation (YoY %); they overlap for 46 months (Jul 2016–Apr 2020).
"""),
        code("""
c16 = pd.read_csv(RAW / "sbp_cpi_monthly_base2016.csv"); c08 = pd.read_csv(RAW / "sbp_cpi_monthly_base2008.csv")
def series(d, key):
    s = d[d["Series Key"] == key].copy()
    s["month"] = pd.to_datetime(s["Observation Date"], format="%d-%b-%Y").dt.to_period("M").dt.to_timestamp()
    return s.set_index("month")["Observation Value"].sort_index()
b16 = series(c16, "TS_GP_PT_CPI_M.P00011516"); b08 = series(c08, "TS_GP_RLS_CPI0708_M.P00010708")
ov = PROFILES["cpi_splice_overlap"]
fig, ax = plt.subplots(figsize=(9, 3.8))
ax.plot(b08.index, b08, color=style.HIGHLIGHT, linewidth=1.6, label="2007-08 base")
ax.plot(b16.index, b16, color=style.PAKISTAN, linewidth=2, label="2015-16 base")
ax.axvspan(pd.Timestamp("2016-07-01"), pd.Timestamp("2020-04-01"), color=style.INK["grid"], zorder=0)
ax.text(pd.Timestamp("2016-09-01"), ax.get_ylim()[1] * 0.92, f"overlap: r = {ov['corr']}, mean gap {ov['mean_diff_b16_minus_b08_pp']:+.2f} pp",
        fontsize=9, color=style.INK["primary"])
ax.set_title("The two CPI bases move together in their 46-month overlap, so they can be spliced at Jul 2016")
ax.set_ylabel("CPI inflation, YoY (%)"); ax.legend(loc="upper left")
style.source_note(fig, "SBP EasyData, Inflation Snapshot (base 2007-08 and base 2015-16).")
fig.savefig(FIGURES / "00_cpi_splice_overlap.png"); plt.show()
"""),
        md("## Per-file profiles (machine-readable copy in `Secondary_Files/audit_logs/audit_profiles.json`)"),
        code("""
prof = json.loads((AUDIT / "audit_profiles.json").read_text(encoding="utf-8"))
pd.DataFrame([{"file / sheet": k, "shape": v.get("shape") or v.get("sheets"),
               "range": (v.get("first"), v.get("last")) if "first" in v else v.get("date_range") or v.get("years"),
               "odd tokens": v.get("odd_tokens")} for k, v in prof.items()])
"""),
        md("""
## Summary
Every raw file is profiled and every known data issue is checked; each finding carries a planned fix
(see `Secondary_Files/audit_logs/data_audit.md`). Fixes that change the plan: sheet-3 label column, the negligible token, the
WEO cover sheet and blank latest-actual labels for PPP series, OWID GDP per capita being constant-2021 PPP $,
and the empirically verified fiscal-year → WEO-year mapping.
"""),
    ]


from .nbdefs import fc, q1, q2, q3, q4, q5, q6, q7  # noqa: E402

NOTEBOOKS = {"00_data_audit": nb_00_audit, "01_q1_trajectory": q1.cells,
             "02_q2_corridors": q2.cells, "03_q3_seasonality": q3.cells,
             "04_q4_sensitivity": q4.cells, "05_q5_peers": q5.cells,
             "06_q6_outlook": q6.cells, "07_q7_pca": q7.cells,
             "08_forecast": fc.cells}


def main(names: list[str]) -> None:
    for name in [n for n in names if n != "--write-only"] or list(NOTEBOOKS):
        path = build_notebook(notebook_path(name), NOTEBOOKS[name]())
        if "--write-only" not in names:
            execute(path)
        print("  written" if "--write-only" in names else "  executed", path.name)


if __name__ == "__main__":
    main(sys.argv[1:])
