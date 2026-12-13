"""Tiny helper to write and execute Jupyter notebooks from Python (keeps notebooks reproducible and diff-able).

Usage:  build_notebook(path, [md("# Title"), code("x = 1"), ...]); execute(path)
"""
from __future__ import annotations

from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

SETUP = """# --- setup: make `src` importable from notebooks/ and use the shared style ---
import sys, json, warnings
from pathlib import Path
PROJECT = Path.cwd().resolve().parent if Path.cwd().name == "notebooks" else Path.cwd().resolve()
sys.path.insert(0, str(PROJECT))
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from src import style
from src.paths import RAW, INTERIM, PROCESSED, FIGURES, RESULTS_JSON, DOCS
from src import charts as C, results as RS
from src.results import R
P = lambda name: pd.read_parquet(PROCESSED / f"{name}.parquet")   # processed star-schema table
style.apply_matplotlib_style()
pd.set_option("display.max_colwidth", 120); pd.set_option("display.width", 200)"""


def md(text: str):
    """Markdown cell."""
    return new_markdown_cell(text.strip("\n"))


def code(src: str):
    """Code cell."""
    return new_code_cell(src.strip("\n"))


def build_notebook(path: Path, cells: list, setup: bool = True) -> Path:
    """Write a notebook (setup cell first unless disabled)."""
    nb = new_notebook()
    nb.cells = ([code(SETUP)] if setup else []) + cells
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, str(path))
    return path


def execute(path: Path, timeout: int = 1800) -> None:
    """Execute a notebook in place (cwd = notebooks/), raising on any cell error."""
    from nbclient import NotebookClient
    nb = nbformat.read(str(path), as_version=4)
    NotebookClient(nb, timeout=timeout, kernel_name="python3",
                   resources={"metadata": {"path": str(path.parent)}}).execute()
    nbformat.write(nb, str(path))
