"""Phase 8: files that GitHub and Netlify read."""
import re
import tomllib

import pytest

from src.paths import ROOT, SECONDARY, TOOLS, WEB
from tests.conftest import need


def test_workflow_copies_are_identical():
    """GitHub runs only the copy at the top of the repository."""
    master = (TOOLS / "ci.yml").read_text(encoding="utf-8")
    assert (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8") == master
    for part in ("push:", "requirements.txt", "--steps web", "git diff --exit-code", "src.validate_pbir", "pytest"):
        assert part in master


def test_netlify_publishes_the_web_folder():
    at_root = ROOT / "netlify.toml"                              # in the public copy; the full project keeps it in Secondary_Files
    cfg = tomllib.loads((at_root if at_root.exists() else SECONDARY / "netlify.toml").read_text(encoding="utf-8"))
    assert (ROOT / cfg["build"]["publish"]).resolve() == WEB.resolve()
    assert (WEB / "index.html").is_file()


@pytest.mark.parametrize("name", ["README.md", "Secondary_Files/README.md"])
def test_readme_links_exist(name):
    page = ROOT / name
    need(page)
    links = [x for x in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")) if not x.startswith("http")]
    assert links
    for link in links:
        assert (page.parent / link).resolve().exists(), link


def test_web_folder_holds_only_small_public_files():
    files = [f for f in WEB.rglob("*") if f.is_file()]
    assert {f.suffix for f in files} <= {".html", ".css", ".js", ".json", ".webp", ""}
    assert sum(f.stat().st_size for f in files) < 3_000_000
