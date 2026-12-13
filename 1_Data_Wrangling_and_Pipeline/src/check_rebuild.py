"""After a rebuild: are the tables (CSV) and the web data (JSON) still the same as in the last commit?

    python -m src.check_rebuild          # stops with an error when a number, a word or a row has changed

Windows and Linux round the last of about 16 digits in different ways. Such differences (below one part in a billion) are ignored;
everything else counts as a change.
"""
from __future__ import annotations

import io
import json
import math
import subprocess
import sys

import pandas as pd

from .paths import ROOT

TOLERANCE = 1e-9


def same(a, b) -> bool:
    """Equal values; numbers may differ by rounding only. Works for nested JSON values too."""
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a) == list(b) and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(same, a, b))
    if a == b:
        return True
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    try:
        return math.isclose(float(a), float(b), rel_tol=TOLERANCE, abs_tol=TOLERANCE)
    except (TypeError, ValueError):
        return False


def same_table(a: str, b: str) -> bool:
    """Two CSV texts: the same columns, rows and values."""
    x, y = (pd.read_csv(io.StringIO(t), dtype=str, keep_default_na=False) for t in (a, b))
    return list(x) == list(y) and len(x) == len(y) and all(same(x[c].tolist(), y[c].tolist()) for c in x)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, encoding="utf-8").stdout


def changed() -> list[str]:
    """Files whose content differs from the last commit by more than rounding."""
    bad = []
    for name in git("diff", "--name-only", "-z", "HEAD", "--", "*.csv", "*.json").strip("\0").split("\0"):
        if not name:
            continue
        old, new = git("show", f"HEAD:{name}"), ROOT / name
        if not new.exists():
            bad.append(name)
        elif name.endswith(".csv"):
            bad += [] if same_table(old, new.read_text(encoding="utf-8")) else [name]
        else:
            bad += [] if same(json.loads(old), json.loads(new.read_text(encoding="utf-8"))) else [name]
    return bad


if __name__ == "__main__":
    files = changed()
    print("changed after the rebuild: " + ", ".join(files) if files else "the rebuilt tables and web data are the same as in the last commit")
    sys.exit(bool(files))
