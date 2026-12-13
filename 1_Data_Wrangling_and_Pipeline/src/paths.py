"""Central project paths. Everything is relative to the top folder of the project, so the code runs
from any location (the only absolute path in the project is Power BI's ProjectRoot)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "1_Data_Wrangling_and_Pipeline"
ANALYSIS = ROOT / "2_Statistical_Analysis_and_ML"
DASHBOARD = ROOT / "3_Core_Analytical_Dashboard"
WEB = ROOT / "4_Interactive_Web_Story"
DOCS = ROOT / "5_Report_and_Presentation"
SECONDARY = ROOT / "Secondary_Files"

DATA = PIPELINE / "data"
RAW = DATA / "raw"
CLEANED = DATA / "cleaned"
PROCESSED = DATA / "processed"
FIGURES = ANALYSIS / "figures"
RESULTS_JSON = ANALYSIS / "results.json"
WEB_DATA = WEB / "data"
POWERBI = DASHBOARD / "power_bi_project"
SCREENSHOTS = DASHBOARD / "screenshots"

# Secondary files: logs of the audit and the cleaning, working documents, build tools
AUDIT = SECONDARY / "audit_logs"
WORK_DOCS = SECONDARY / "docs"
TOOLS = SECONDARY / "build_tools"
PBI_CHECKS = SECONDARY / "power_bi_checks"

# The public GitHub copy is made without helper documents and PDFs (build_tools/export_public.py). It carries this list of what is
# missing, so that the pipeline and the tests can say so. The full project does not have the file: nothing is ever skipped there.
_LIST = SECONDARY / ".public_copy"
LEFT_OUT = frozenset(_LIST.read_text(encoding="utf-8").splitlines()) if _LIST.exists() else frozenset()


def notebook_path(name: str) -> Path:
    """The data audit stands with the pipeline (folder 1), the other notebooks with the analysis (folder 2)."""
    return (PIPELINE if name.startswith("00_") else ANALYSIS) / "notebooks" / f"{name}.ipynb"


def left_out(path: Path) -> bool:
    """True when this copy of the project was published without `path`."""
    return path.resolve().relative_to(ROOT).as_posix() in LEFT_OUT


for _d in (CLEANED, PROCESSED, FIGURES, WEB_DATA, AUDIT):
    _d.mkdir(parents=True, exist_ok=True)
