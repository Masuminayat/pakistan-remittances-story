"""Phase 0 tests: environment, folder tree, raw files and manifest."""
import importlib
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from src.manifest import MANIFEST, SOURCES, verify_manifest
from src.paths import LEFT_OUT, RAW, ROOT, left_out
from tests.conftest import need

REQUIRED_PACKAGES = [
    "pandas", "numpy", "openpyxl", "xlrd", "pyarrow", "scipy", "statsmodels", "sklearn", "prophet",
    "hijridate", "plotly", "kaleido", "matplotlib", "seaborn", "jupyter", "nbconvert", "pptx", "docx",
    "pypdf", "pytest",
]


@pytest.mark.parametrize("pkg", REQUIRED_PACKAGES)
def test_package_imports(pkg):
    """Every required package imports in the venv."""
    importlib.import_module(pkg)


def test_prophet_backend_works():
    """Prophet must actually fit (cmdstan backend present), not just import."""
    from prophet import Prophet
    df = pd.DataFrame({"ds": pd.date_range("2020-01-01", periods=36, freq="MS"),
                       "y": range(36)})
    m = Prophet(yearly_seasonality=False, weekly_seasonality=False, daily_seasonality=False)
    m.fit(df)
    assert len(m.predict(m.make_future_dataframe(3, freq="MS"))) == 39


EXPECTED_DIRS = [
    "1_Data_Wrangling_and_Pipeline/data/raw", "1_Data_Wrangling_and_Pipeline/data/cleaned", "1_Data_Wrangling_and_Pipeline/data/processed",
    "1_Data_Wrangling_and_Pipeline/notebooks", "1_Data_Wrangling_and_Pipeline/src",
    "2_Statistical_Analysis_and_ML/notebooks", "2_Statistical_Analysis_and_ML/src", "2_Statistical_Analysis_and_ML/figures",
    "3_Core_Analytical_Dashboard/screenshots", "3_Core_Analytical_Dashboard/power_bi_project",
    "4_Interactive_Web_Story/css", "4_Interactive_Web_Story/js", "4_Interactive_Web_Story/data", "4_Interactive_Web_Story/img",
    "5_Report_and_Presentation", "Secondary_Files/tests", "Secondary_Files/build_tools", "Secondary_Files/audit_logs",
    ".github/workflows",
]
EXPECTED_FILES = [
    "README.md", "Secondary_Files/README.md", ".gitignore", "1_Data_Wrangling_and_Pipeline/run_pipeline.py",
    "1_Data_Wrangling_and_Pipeline/requirements.txt", "1_Data_Wrangling_and_Pipeline/data/raw/MANIFEST.csv",
    "1_Data_Wrangling_and_Pipeline/data/raw/sources.txt", "1_Data_Wrangling_and_Pipeline/notebooks/00_data_audit.ipynb",
    "2_Statistical_Analysis_and_ML/results.json", "3_Core_Analytical_Dashboard/DS360_Remittances_Dashboard.pdf",
    "3_Core_Analytical_Dashboard/power_bi_project/DS360_Remittances.pbip", "4_Interactive_Web_Story/index.html",
    *(f"5_Report_and_Presentation/{f}" for f in ("DV_Project_Proposal.pdf", "final_report.pdf", "final_report.docx", "presentation_outline.md",
                                                 "demo_script.md", "viva_prep.md", "methodology.md", "data_dictionary.md")),
]


@pytest.mark.parametrize("d", EXPECTED_DIRS)
def test_tree_dirs(d):
    """The folders follow the four layers of the proposal."""
    need(ROOT / d)
    assert (ROOT / d).is_dir(), d


@pytest.mark.parametrize("f", EXPECTED_FILES)
def test_tree_files(f):
    need(ROOT / f)
    assert (ROOT / f).is_file(), f


def test_root_is_clean():
    """A visitor sees the README, the folders 1 to 5 and Secondary_Files, nothing else."""
    allowed = {"README.md", "1_Data_Wrangling_and_Pipeline", "2_Statistical_Analysis_and_ML", "3_Core_Analytical_Dashboard",
               "4_Interactive_Web_Story", "5_Report_and_Presentation", "Secondary_Files"}
    if LEFT_OUT:
        allowed |= {"LICENSE", "netlify.toml"}                              # GitHub and Netlify read these at the top of the public copy
    extra = {p.name for p in ROOT.iterdir() if not p.name.startswith(".")} - allowed
    assert not extra, f"unexpected root entries: {extra}"


def test_folders_1_to_5_hold_no_development_files():
    """Tests, generators, templates and logs belong in Secondary_Files."""
    bad = [p for d in ROOT.glob("[1-5]_*") for p in d.rglob("*")
           if p.suffix in {".log", ".ini", ".tmp", ".bak"} or p.name.startswith(("test_", "build_p", "build_w", "build_d", "build_n", "build_r"))]
    assert not bad, bad


def test_one_package_in_three_folders():
    """`src` joins the pipeline, the analysis and the build tools; no module name is used twice."""
    import src
    folders = [Path(p) for p in src.__path__]
    assert len(folders) == 3
    names = [f.stem for d in folders for f in d.glob("*.py") if f.stem != "__init__"]
    assert len(names) == len(set(names))


def test_manifest_hashes_match():
    """Every raw file is listed and byte-identical to the manifest."""
    assert verify_manifest() == []


def test_manifest_urls_from_sources_txt():
    """Manifest URLs are transcribed from sources.txt / sources_added.txt, not invented."""
    text = (RAW / "sources.txt").read_text(encoding="utf-8") + (RAW / "sources_added.txt").read_text(encoding="utf-8")
    m = pd.read_csv(MANIFEST)
    for url in m.source_url:
        if url.startswith("http"):
            assert url in text, url
    assert (m.source_url != "UNKNOWN").all()
    assert set(SOURCES) == set(m.filename)


def _open(p: Path):
    suf = p.suffix.lower()
    if suf == ".csv":
        return pd.read_csv(p, skiprows=4 if p.name.startswith("API_") else 0, encoding="utf-8-sig")
    if suf in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=None, header=None)
    if suf == ".pdf":
        from pypdf import PdfReader
        return PdfReader(p).pages
    return p.read_text(encoding="utf-8")


@pytest.mark.parametrize("rel", sorted(SOURCES))
def test_every_raw_file_opens(rel):
    need(RAW / rel)
    obj = _open(RAW / rel)
    assert len(obj) > 0


def test_git_status_clean():
    """After the phase commit the working tree must be clean (run last; skipped before git init)."""
    if not (ROOT / ".git").exists():
        pytest.skip("git not initialised yet")
    out = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    assert out.strip() == "", out


def test_git_raw_blobs_match_manifest():
    """A fresh clone must reproduce raw files byte-for-byte: committed blobs hash to MANIFEST sha256
    (guards against git line-ending conversion; see .gitattributes)."""
    import hashlib
    if not (ROOT / ".git").exists():
        pytest.skip("git not initialised yet")
    m = pd.read_csv(MANIFEST)
    for r in m.itertuples():
        if left_out(RAW / r.filename):
            continue
        blob = subprocess.run(["git", "show", f"HEAD:1_Data_Wrangling_and_Pipeline/data/raw/{r.filename}"], cwd=ROOT,
                              capture_output=True).stdout
        assert hashlib.sha256(blob).hexdigest() == r.sha256, r.filename
