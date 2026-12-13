"""ONE command that rebuilds everything from raw data.

Usage (from the project/ folder):
    ..\\.venv\\Scripts\\python.exe run_pipeline.py            # full rebuild
    ..\\.venv\\Scripts\\python.exe run_pipeline.py --steps manifest
    ..\\.venv\\Scripts\\python.exe run_pipeline.py --verify   # only check raw hashes

Steps are added phase by phase; each step is a function that reads only from data/raw (or the
outputs of earlier steps) and writes to data/interim, data/processed, reports/ or web/data.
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
    """Phase 1: profile every raw file → docs/data_audit.md, audit_findings.csv, audit_profiles.json."""
    from src.audit import F_APPX, run_audit
    from src.paths import RAW, left_out
    if left_out(RAW / F_APPX):
        print(f"  skipped: {F_APPX} is not part of the public copy (download link in data/raw/MANIFEST.csv)")
        return
    f = run_audit()
    print(f"  {len(f)} audit findings: " + ", ".join(f"{k}={v}" for k, v in f.status.value_counts().items()))


def step_clean() -> None:
    """Phase 2: one loader per source → data/interim (CSV + Parquet); missing-value log; row-count log."""
    import pandas as pd
    from src import common, load_macro, load_sbp_cpi, load_sbp_fx, load_sbp_remit, load_wb_pak, load_weo
    from src.paths import DOCS
    counts = []
    for mod in (load_sbp_remit, load_sbp_fx, load_sbp_cpi, load_macro, load_weo, load_wb_pak):
        for name, df in mod.load().items():
            counts.append({"table": name, "layer": "interim", "rows": len(df), "cols": df.shape[1],
                           "loader": mod.__name__.split(".")[-1]})
            print(f"  {name:<26} {df.shape}")
    common.flush_missing_log()
    pd.DataFrame(counts).to_csv(DOCS / "row_counts_interim.csv", index=False, lineterminator="\n")


def step_star() -> None:
    """Phase 3: star schema → data/processed (CSV + Parquet); SBP-vs-WB reconciliation; row-count log."""
    import pandas as pd
    from src import build_star, common
    from src.paths import DOCS
    out = build_star.build()
    counts = []
    for name, df in out.items():
        if not name.startswith("_"):
            counts.append({"table": name, "layer": "processed", "rows": len(df), "cols": df.shape[1]})
            print(f"  {name:<34} {df.shape}")
    common.flush_missing_log()
    pd.DataFrame(counts).to_csv(DOCS / "row_counts_processed.csv", index=False, lineterminator="\n")
    rec = out["_reconciliation"]
    print(f"  SBP vs WB (CY) max |gap| {rec.gap_vs_cy_pct.abs().max():.2f}% over {rec.gap_vs_cy_pct.notna().sum()} years")


def step_notebooks() -> None:
    """Phase 4: build + execute the analysis notebooks (00–08) → reports/figures, reports/results.json,
    data/processed fact_pca_scores / pca_loadings / pca_features / fact_forecast."""
    from src.build_notebooks import NOTEBOOKS, main as run_notebooks
    run_notebooks(list(NOTEBOOKS))
    print(f"  {len(NOTEBOOKS)} notebooks executed")


def step_kpi() -> None:
    """Phase 5: traffic-light KPI bounds → data/processed/dim_kpi; latest statuses → results.json['kpi']."""
    from src.kpi import build
    for r in build().to_dict("records"):
        print(f"  {r['kpi_name']:<32} {r['_period']:<10} {r['_value']:>10.2f}  {r['_status']}")


def step_dictionary() -> None:
    """Phase 3: docs/data_dictionary.md generated from the processed tables + DERIVED_DOCS."""
    from src.data_dictionary import write_dictionary
    print(f"  {write_dictionary()} tables documented")


def step_powerbi() -> None:
    """Phases 5 and 6: regenerate the TMDL model and the PBIR report (skipped while Power BI Desktop is open)."""
    import subprocess
    from src.build_pbip import build_model, build_shell
    from src.build_report import build as build_report
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq PBIDesktop.exe"], capture_output=True, text=True).stdout
    except FileNotFoundError:                    # not Windows (CI)
        out = ""
    if "PBIDesktop.exe" in out:
        print("  SKIPPED: Power BI Desktop is open; close it and run --steps powerbi")
        return
    print("  " + ", ".join(f"{v} {k}" for k, v in build_model().items()))
    build_shell()
    print("  " + ", ".join(f"{v} {k}" for k, v in build_report().items()))


def step_web() -> None:
    """Phase 3+: small aggregated JSON for the web story → web/data/*.json; Phase 7: web/index.html and pictures."""
    from src.build_web import build
    from src.export_web import export
    sizes = export()
    print(f"  {len(sizes)} JSON files, {sum(sizes.values())/1024:.0f} KB total")
    build()


def step_docs() -> None:
    """Phase 9: final report, methodology, course alignment, viva preparation, slide outline and demo script → docs/*.md."""
    from src.build_docs import TEMPLATES, build
    from src.paths import left_out
    if left_out(TEMPLATES / "final_report.md"):
        print("  skipped: the written documents are not part of the public copy")
        return
    print("  " + ", ".join(build()))


STEPS = {
    "manifest": step_manifest,
    "audit": step_audit,
    "clean": step_clean,
    "star": step_star,
    "notebooks": step_notebooks,
    "kpi": step_kpi,
    "dictionary": step_dictionary,
    "powerbi": step_powerbi,
    "web": step_web,
    "docs": step_docs,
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
