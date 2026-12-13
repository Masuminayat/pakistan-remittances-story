"""Execute the project notebooks in place: the data audit (folder 1) and the analysis notebooks (folder 2).

    python -m src.run_notebooks                    # all
    python -m src.run_notebooks 08_forecast        # one notebook
"""
from __future__ import annotations

import sys
from pathlib import Path

import nbformat

from .paths import notebook_path

NAMES = ["00_data_audit", "01_q1_trajectory", "02_q2_corridors", "03_q3_seasonality", "04_q4_sensitivity", "05_q5_peers", "06_q6_outlook",
         "07_q7_pca", "08_forecast"]


def execute(path: Path, timeout: int = 1800) -> None:
    """Execute a notebook in place (working folder = its own folder); any cell error stops the run."""
    from nbclient import NotebookClient
    nb = nbformat.read(str(path), as_version=4)
    NotebookClient(nb, timeout=timeout, kernel_name="python3",
                   resources={"metadata": {"path": str(path.parent)}}).execute()
    nbformat.write(nb, str(path))


def main(names: list[str]) -> None:
    for name in names or NAMES:
        execute(notebook_path(name))
        print("  executed", name)


if __name__ == "__main__":
    main(sys.argv[1:])
