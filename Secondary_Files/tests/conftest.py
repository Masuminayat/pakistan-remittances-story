"""Make the package `src` (folder 1) and the test helpers importable, wherever pytest is started."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for folder in (ROOT / "Secondary_Files", ROOT / "1_Data_Wrangling_and_Pipeline"):
    sys.path.insert(0, str(folder))


def need(path: Path) -> None:
    """Skip a test only when the public copy was published without this file (listed in .public_copy)."""
    import pytest
    from src.paths import left_out
    if left_out(path):
        pytest.skip(f"{path.name} is not part of the public copy")
