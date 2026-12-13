"""Central project paths. Everything is relative to the `project/` folder, so the code runs
from any clone location (the only absolute path in the project is Power BI's ProjectRoot)."""
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
REPORTS = PROJECT / "reports"
FIGURES = REPORTS / "figures"
DOCS = PROJECT / "docs"
WEB = PROJECT / "web"
WEB_DATA = WEB / "data"
POWERBI = PROJECT / "powerbi"
RESULTS_JSON = REPORTS / "results.json"

# The public GitHub copy is made without helper documents and PDFs (src/export_public.py). It carries this list of what is
# missing, so that the pipeline and the tests can say so. The full repository does not have the file: nothing is ever skipped there.
_LIST = PROJECT / ".public_copy"
LEFT_OUT = frozenset(_LIST.read_text(encoding="utf-8").splitlines()) if _LIST.exists() else frozenset()


def left_out(path: Path) -> bool:
    """True when this copy of the project was published without `path`."""
    return path.resolve().relative_to(PROJECT.parent.resolve()).as_posix() in LEFT_OUT

for _d in (INTERIM, PROCESSED, FIGURES, WEB_DATA):
    _d.mkdir(parents=True, exist_ok=True)
