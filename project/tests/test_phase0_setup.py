"""Phase 0 tests: environment, folder tree, raw files and manifest."""
import importlib
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from src.manifest import MANIFEST, SOURCES, verify_manifest
from src.paths import LEFT_OUT, PROJECT, RAW, left_out
from tests.conftest import need

REPO = PROJECT.parent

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
    "course_material/lectures", "course_material/notes", "course_material/assignments", "course_material/misc",
    "proposal", "sandbox",
    "project/data/raw", "project/data/interim", "project/data/processed", "project/notebooks", "project/src",
    "project/tests", "project/reports/figures", "project/powerbi", "project/web/data", "project/docs",
    "project/.github/workflows",
]
EXPECTED_FILES = ["CLAUDE.md", "PROJECT_BRAIN.md", "DS360_MASTER_PROMPT.md", ".gitignore",
                  "project/README.md", "project/requirements.txt", "project/run_pipeline.py",
                  "project/data/raw/MANIFEST.csv", "project/data/raw/sources.txt",
                  "proposal/DV_Project_Proposal.pdf"]


@pytest.mark.parametrize("d", EXPECTED_DIRS)
def test_tree_dirs(d):
    """The folder tree matches master prompt Section 2."""
    need(REPO / d)
    assert (REPO / d).is_dir(), d


@pytest.mark.parametrize("f", EXPECTED_FILES)
def test_tree_files(f):
    need(REPO / f)
    assert (REPO / f).is_file(), f


def test_root_is_clean():
    """No loose course files remain at the repo root."""
    allowed = {"CLAUDE.md", "PROJECT_BRAIN.md", "DS360_MASTER_PROMPT.md", ".gitignore", ".gitattributes", ".mcp.json",
               ".git", ".venv", ".github", "course_material", "proposal", "sandbox", "project", ".claude",
               "README.md", "LICENSE", "netlify.toml"}                      # Phase 8: GitHub and Netlify read these at the root
    extra = {p.name for p in REPO.iterdir()} - allowed
    assert not extra, f"unexpected root entries: {extra}"


def test_full_repository_skips_nothing():
    """The list of left-out files may exist only in a copy that really lacks the helper files."""
    assert not LEFT_OUT or not (REPO / "PROJECT_BRAIN.md").exists()


def test_claude_md_first_line():
    need(REPO / "CLAUDE.md")
    first = (REPO / "CLAUDE.md").read_text(encoding="utf-8").splitlines()[0]
    assert "read PROJECT_BRAIN.md" in first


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
    if not (REPO / ".git").exists():
        pytest.skip("git not initialised yet")
    out = subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True).stdout
    assert out.strip() == "", out


def test_git_raw_blobs_match_manifest():
    """A fresh clone must reproduce raw files byte-for-byte: committed blobs hash to MANIFEST sha256
    (guards against git line-ending conversion; see .gitattributes)."""
    import hashlib
    if not (REPO / ".git").exists():
        pytest.skip("git not initialised yet")
    m = pd.read_csv(MANIFEST)
    for r in m.itertuples():
        if left_out(RAW / r.filename):
            continue
        blob = subprocess.run(["git", "show", f"HEAD:project/data/raw/{r.filename}"], cwd=REPO,
                              capture_output=True).stdout
        assert hashlib.sha256(blob).hexdigest() == r.sha256, r.filename
