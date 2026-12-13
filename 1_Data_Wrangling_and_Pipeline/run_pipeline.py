"""ONE command that rebuilds everything from raw data.

Usage (from this folder):
    ..\\.venv\\Scripts\\python.exe run_pipeline.py            # full rebuild: raw → cleaned → processed → analysis → web data
    ..\\.venv\\Scripts\\python.exe run_pipeline.py --steps star notebooks
    ..\\.venv\\Scripts\\python.exe run_pipeline.py --verify   # only check the raw files against their checksums

Each step reads only data/raw or the outputs of earlier steps. The dashboard, the web page and the documents are made from these
outputs by `python -m src.build_products` (Secondary_Files/build_tools).
"""
from __future__ import annotations

import argparse
import sys
import time
import warnings

from src import manifest


def step_manifest() -> None:
    """Verify raw files against MANIFEST.csv (raw data is read-only; the manifest is never rebuilt
    silently: a mismatch stops the pipeline)."""
    if not manifest.MANIFEST.exists():
        manifest.build_manifest()
        print("  MANIFEST.csv created")
    problems = manifest.verify_manifest()
    if problems:
        raise SystemExit("Raw data changed or missing:\n  " + "\n  ".join(problems))
    print("  raw files verified against MANIFEST.csv")


def step_audit() -> None:
    """Profile every raw file → Secondary_Files/audit_logs (data_audit.md, audit_findings.csv, audit_profiles.json)."""
    from src.audit import F_APPX, run_audit
    from src.paths import RAW, left_out
    if left_out(RAW / F_APPX):
        print(f"  skipped: {F_APPX} is not part of the public copy (download link in data/raw/MANIFEST.csv)")
        return
    f = run_audit()
    print(f"  {len(f)} audit findings: " + ", ".join(f"{k}={v}" for k, v in f.status.value_counts().items()))


def step_clean() -> None:
    """One loader per source → data/cleaned (CSV + Parquet); missing-value log; row-count log."""
    import pandas as pd
    from src import common, load_macro, load_sbp_cpi, load_sbp_fx, load_sbp_remit, load_wb_pak, load_weo
    from src.paths import AUDIT
    counts = []
    for mod in (load_sbp_remit, load_sbp_fx, load_sbp_cpi, load_macro, load_weo, load_wb_pak):
        for name, df in mod.load().items():
            counts.append({"table": name, "layer": "cleaned", "rows": len(df), "cols": df.shape[1],
                           "loader": mod.__name__.split(".")[-1]})
            print(f"  {name:<26} {df.shape}")
    common.flush_missing_log()
    pd.DataFrame(counts).to_csv(AUDIT / "row_counts_cleaned.csv", index=False, lineterminator="\n")


def step_star() -> None:
    """Star schema → data/processed (CSV + Parquet); SBP-vs-WB reconciliation."""
    from src import build_star, common
    out = build_star.build()
    for name, df in out.items():
        if not name.startswith("_"):
            print(f"  {name:<34} {df.shape}")
    common.flush_missing_log()
    rec = out["_reconciliation"]
    print(f"  SBP vs WB (CY) max |gap| {rec.gap_vs_cy_pct.abs().max():.2f}% over {rec.gap_vs_cy_pct.notna().sum()} years")


def step_notebooks() -> None:
    """Execute the data audit (00) and the analysis notebooks (01–08) → folder 2: figures, results.json; data/processed: PCA and forecast tables."""
    from src.run_notebooks import main as run_notebooks
    run_notebooks([])


def step_kpi() -> None:
    """Traffic-light KPI bounds → data/processed/dim_kpi; latest statuses → results.json (section kpi)."""
    from src.kpi import build
    for r in build().to_dict("records"):
        print(f"  {r['kpi_name']:<32} {r['_period']:<10} {r['_value']:>10.2f}  {r['_status']}")


def step_web() -> None:
    """Small aggregated JSON files for the web story → 4_Interactive_Web_Story/data."""
    from src.export_web import export
    sizes = export()
    print(f"  {len(sizes)} JSON files, {sum(sizes.values())/1024:.0f} KB total")


STEPS = {
    "manifest": step_manifest,
    "audit": step_audit,
    "clean": step_clean,
    "star": step_star,
    "notebooks": step_notebooks,
    "kpi": step_kpi,
    "web": step_web,
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    warnings.filterwarnings("ignore", message=".*xlrd.*")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--steps", nargs="*", default=list(STEPS), help=f"subset of {list(STEPS)}")
    ap.add_argument("--verify", action="store_true", help="only verify raw hashes")
    args = ap.parse_args()
    steps = ["manifest"] if args.verify else args.steps
    for name in steps:
        t0 = time.time()
        print(f"[{name}]")
        STEPS[name]()
        print(f"  done in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
