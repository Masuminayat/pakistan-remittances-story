"""Make the finished products from the outputs of the pipeline: data dictionary, Power BI project, web page and documents.

Usage (from 1_Data_Wrangling_and_Pipeline/, after run_pipeline.py):
    python -m src.build_products                  # all four
    python -m src.build_products powerbi page     # only these
"""
from __future__ import annotations

import sys
import time


def step_dictionary() -> None:
    """5_Report_and_Presentation/data_dictionary.md generated from the processed tables + DERIVED_DOCS."""
    from .data_dictionary import write_dictionary
    print(f"  {write_dictionary()} tables documented")


def step_powerbi() -> None:
    """Regenerate the TMDL model and the PBIR report (skipped while Power BI Desktop is open)."""
    import subprocess
    from .build_pbip import build_model, build_shell
    from .build_report import build as build_report
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq PBIDesktop.exe"], capture_output=True, text=True).stdout
    except FileNotFoundError:                    # not Windows (CI)
        out = ""
    if "PBIDesktop.exe" in out:
        print("  SKIPPED: Power BI Desktop is open; close it and run `python -m src.build_products powerbi`")
        return
    print("  " + ", ".join(f"{v} {k}" for k, v in build_model().items()))
    build_shell()
    print("  " + ", ".join(f"{v} {k}" for k, v in build_report().items()))


def step_page() -> None:
    """4_Interactive_Web_Story: index.html, css/palette.css and the dashboard pictures."""
    from .build_web import build
    build()


def step_docs() -> None:
    """Final report, methodology, course alignment, viva preparation, slide outline and demo script (Markdown)."""
    from .build_docs import TEMPLATES, build
    from .paths import left_out
    if left_out(TEMPLATES / "final_report.md"):
        print("  skipped: the written documents are not part of the public copy")
        return
    print("  " + ", ".join(build()))


STEPS = {"dictionary": step_dictionary, "powerbi": step_powerbi, "page": step_page, "docs": step_docs}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for name in sys.argv[1:] or list(STEPS):
        t0 = time.time()
        print(f"[{name}]")
        STEPS[name]()
        print(f"  done in {time.time() - t0:.1f}s")
