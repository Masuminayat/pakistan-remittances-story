"""Phase 1 tests: the audit covers every raw file and nothing is left unexplained."""
import json

import nbformat
import pandas as pd
import pytest

from src.manifest import MANIFEST
from src.paths import DOCS, PROJECT, RAW
from tests.conftest import need

FINDINGS = DOCS / "audit_findings.csv"
PROFILES = DOCS / "audit_profiles.json"


@pytest.fixture(scope="module")
def findings():
    from src.audit import F_APPX, run_audit
    need(RAW / F_APPX)                                        # the audit reads every raw file, the PDF too
    return run_audit()


@pytest.fixture(scope="module")
def profiles(findings):
    return json.loads(PROFILES.read_text(encoding="utf-8"))


def test_audit_covers_every_raw_file(findings):
    """Every raw file in the manifest is audited (MANIFEST itself excluded)."""
    files = set(pd.read_csv(MANIFEST).filename)
    audited = set(findings.file)
    missing = {f for f in files if f not in audited}
    assert not missing, f"files without audit findings: {missing}"


def test_every_finding_explained(findings):
    """No blank observations or planned fixes; only known statuses."""
    assert set(findings.status) <= {"CONFIRMED", "CORRECTED", "NEW", "INFO"}
    for col in ("check", "observed", "planned_fix"):
        assert findings[col].fillna("").str.strip().ne("").all(), col


def test_markdown_written(findings):
    text = (DOCS / "data_audit.md").read_text(encoding="utf-8")
    assert f"Findings: {len(findings)}" in text


def test_remit_months_complete(profiles):
    """Jul 1972 – Oct 2026 with no gaps or overlaps across the three sheets (652 months)."""
    months = sum(v["months"] for k, v in profiles.items() if k.startswith("sbp_remittances"))
    assert months == 652


def test_remit_hierarchy_reconciles(profiles):
    """Top-level corridors sum to the cash row and children sum to their parent (±0.05 US$ mn)."""
    for k, v in profiles.items():
        if k.startswith("sbp_remittances"):
            assert v["max_abs_top_minus_cash"] <= 0.05, k
            assert max(v["max_abs_children_minus_parent"].values()) <= 0.05, k
            assert v["max_abs_fy_col_minus_12m_sum"] <= 0.05, k


def test_fx_block2_is_mom_appreciation(findings):
    obs = findings[findings.check == "block-2 definition check"].observed.iloc[0]
    assert "max |diff| = 0.0000" in obs


def test_cpi_overlap_stats(profiles):
    ov = profiles["cpi_splice_overlap"]
    assert ov["months"] == 46 and ov["corr"] >= 0.9


def test_sas_excludes_pakistan(findings):
    obs = findings[findings.check == "SAS aggregate composition"].observed.iloc[0]
    assert "Pakistan is NOT in SAS" in obs


def test_audit_notebook_executed_without_errors():
    nb = nbformat.read(str(PROJECT / "notebooks" / "00_audit.ipynb"), as_version=4)
    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    assert all(c.get("execution_count") for c in code_cells), "notebook not fully executed"
    errors = [o for c in code_cells for o in c.get("outputs", []) if o.get("output_type") == "error"]
    assert not errors
