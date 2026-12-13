"""Make `src` importable when pytest runs from the project/ folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def need(path: Path) -> None:
    """Skip a test only when the public copy was published without this file (listed in .public_copy)."""
    import pytest
    from src.paths import left_out
    if left_out(path):
        pytest.skip(f"{path.name} is not part of the public copy")
