"""Phase 8: files that GitHub and Netlify read."""
import re
import tomllib

import pytest

from src.paths import PROJECT, WEB
from tests.conftest import need

REPO = PROJECT.parent


def test_workflow_copies_are_identical():
    """GitHub runs only the copy at the top of the repository."""
    master = (PROJECT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8") == master
    for part in ("push:", "requirements.txt", "--steps web", "git diff --exit-code", "src.validate_pbir", "pytest"):
        assert part in master


def test_netlify_publishes_the_web_folder():
    cfg = tomllib.loads((REPO / "netlify.toml").read_text(encoding="utf-8"))
    assert (REPO / cfg["build"]["publish"]).resolve() == WEB.resolve()
    assert (WEB / "index.html").is_file()


@pytest.mark.parametrize("name", ["README.md", "project/README.md"])
def test_readme_links_exist(name):
    page = REPO / name
    need(page)
    links = [x for x in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")) if not x.startswith("http")]
    assert links
    for link in links:
        assert (page.parent / link).resolve().exists(), link


def test_web_folder_holds_only_small_public_files():
    files = [f for f in WEB.rglob("*") if f.is_file()]
    assert {f.suffix for f in files} <= {".html", ".css", ".js", ".json", ".webp", ""}
    assert sum(f.stat().st_size for f in files) < 3_000_000


def test_public_copy_rules():
    """No helper documents, PDFs or proposal files can reach the public repository."""
    exporter = pytest.importorskip("src.export_public", reason="the export script itself stays local")
    for name in ("CLAUDE.md", "project/docs/data_audit.md", "proposal/DV_Project_Proposal.pdf", ".mcp.json",
                 "project/powerbi/DS360_Remittances_report.pdf", "project/docs/final_report.docx"):
        assert not exporter.is_public(name), name
    for name in ("project/src/kpi.py", "project/web/index.html", "project/data/raw/WEOOct2026all.xlsx", "LICENSE",
                 "README.md", "project/README.md"):
        assert exporter.is_public(name), name
    rules = exporter.IGNORE.decode().split()
    assert all(rules.index(f"!/{n}") > rules.index("*.md") for n in exporter.PUBLIC_DOCS)      # git must not skip the READMEs
    team = b"Student A, Student B"                         # same pattern as the real numbers
    assert exporter.scrub("project/src/report_pages.py", team) == b"Student A, Student B"
    assert not exporter.PRIVATE.search(exporter.scrub("x.tmdl", exporter.LOCAL_ROOT))
    assert b".pdf" not in exporter.scrub("README.md", b"12 pages ([PDF](project/powerbi/DS360_Remittances_report.pdf))")
